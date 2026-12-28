import asyncio
import os
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import httpx
import httpx2
import pytest
from core.config import Settings, get_settings
from core.database import create_database_engine, session_factory
from core.models import AppSession, AppUser, Base
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from identity.routes import IdentityRoutes
from identity.service import IdentityStore
from joserfc import jwt
from joserfc.jwk import RSAKey
from sqlalchemy import func, select

_OUTAGE_TESTS_ENABLED = os.getenv("F01_KEYCLOAK_OUTAGE_TESTS") == "1"
_RECOVERY_TESTS_ENABLED = os.getenv("F01_KEYCLOAK_RECOVERY_TESTS") == "1"


@pytest.fixture
def identity_store() -> Iterator[IdentityStore]:
    settings = get_settings()
    engine = create_database_engine(settings)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield IdentityStore(settings, session_factory(engine))
    Base.metadata.drop_all(engine)
    engine.dispose()


def _metadata(settings: Settings) -> dict[str, object]:
    issuer = str(settings.oidc_issuer_url)
    discovery = urlsplit(str(settings.oidc_discovery_url))
    realm_path = urlsplit(issuer).path.rstrip("/")
    protocol = f"{discovery.scheme}://{discovery.netloc}{realm_path}/protocol/openid-connect"
    return {
        "issuer": issuer,
        "authorization_endpoint": f"{protocol}/auth",
        "token_endpoint": f"{protocol}/token",
        "jwks_uri": f"{protocol}/certs",
        "response_types_supported": ["code"],
        "subject_types_supported": ["public"],
        "id_token_signing_alg_values_supported": ["RS256"],
        "token_endpoint_auth_methods_supported": ["none"],
        "code_challenge_methods_supported": ["S256"],
        "_loaded_at": "test-cache",
    }


def _app_for_outage(identity_store: IdentityStore) -> tuple[IdentityRoutes, FastAPI]:
    routes = IdentityRoutes(get_settings(), identity_store.sessions)
    routes.client.server_metadata = _metadata(routes.settings)
    app = FastAPI()
    app.state.identity_routes = routes
    app.include_router(routes.router, prefix="/api/v1/auth")
    return routes, app


class TokenThenNetworkTransport(httpx2.AsyncBaseTransport):
    def __init__(self, token_response: dict[str, object]) -> None:
        self.token_response = token_response
        self.network = httpx2.AsyncHTTPTransport()
        self.jwks_attempts = 0

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("/protocol/openid-connect/token"):
            return httpx2.Response(200, json=self.token_response)
        if request.url.path.endswith("/protocol/openid-connect/certs"):
            self.jwks_attempts += 1
        return await self.network.handle_async_request(request)

    async def aclose(self) -> None:
        await self.network.aclose()


def _signed_token(issuer: str, client_id: str, nonce: str) -> str:
    now = int(datetime.now(UTC).timestamp())
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    signing_key = RSAKey.import_key(private_key)
    return jwt.encode(
        {"alg": "RS256", "kid": "synthetic-outage-key"},
        {
            "iss": issuer,
            "sub": "synthetic-outage-subject",
            "aud": client_id,
            "exp": now + 300,
            "iat": now,
            "nonce": nonce,
            "email": "outage-test@local.test",
            "email_verified": True,
        },
        signing_key,
    )


async def _start(
    client: httpx.AsyncClient,
    routes: IdentityRoutes,
) -> tuple[httpx.Response, str]:
    response = await client.get(
        "/api/v1/auth/oidc/start",
        params={"mode": "login"},
        follow_redirects=False,
    )
    authorization = parse_qs(urlsplit(response.headers["location"]).query)
    state = authorization["state"][0]
    return response, state


@pytest.mark.skipif(
    not _OUTAGE_TESTS_ENABLED,
    reason="requires the isolated local Keycloak container to be stopped",
)
def test_token_exchange_fails_generically_while_local_keycloak_is_down(
    identity_store: IdentityStore,
) -> None:
    routes, app = _app_for_outage(identity_store)

    async def run() -> tuple[httpx.Response, httpx.Response, float]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://localhost:8000",
        ) as client:
            start, state = await _start(client, routes)
            started = time.perf_counter()
            callback = await client.get(
                "/api/v1/auth/oidc/callback",
                params={"code": "synthetic-code", "state": state},
                follow_redirects=False,
            )
            elapsed = time.perf_counter() - started
        return start, callback, elapsed

    start, callback, elapsed = asyncio.run(run())
    assert start.status_code == 302
    assert callback.status_code == 503
    assert callback.json() == {"detail": "Authentication unavailable"}
    assert elapsed <= 3.5
    print(f"token-exchange-outage elapsed_ms={elapsed * 1000:.1f}")
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(AppUser)) == 0
        assert session.scalar(select(func.count()).select_from(AppSession)) == 0


@pytest.mark.skipif(
    not _OUTAGE_TESTS_ENABLED,
    reason="requires the isolated local Keycloak container to be stopped",
)
def test_jwks_fetch_fails_generically_while_local_keycloak_is_down(
    identity_store: IdentityStore,
) -> None:
    routes, app = _app_for_outage(identity_store)

    async def run() -> tuple[httpx.Response, float, TokenThenNetworkTransport]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://localhost:8000",
        ) as client:
            start, state = await _start(client, routes)
            authorization = parse_qs(urlsplit(start.headers["location"]).query)
            nonce = authorization["nonce"][0]
            token_response = {
                "access_token": "synthetic-access-token",
                "token_type": "Bearer",
                "expires_in": 300,
                "id_token": _signed_token(
                    str(routes.settings.oidc_issuer_url),
                    routes.settings.oidc_client_id,
                    nonce,
                ),
            }
            provider_transport = TokenThenNetworkTransport(token_response)
            routes.client.client_kwargs["transport"] = provider_transport
            started = time.perf_counter()
            callback = await client.get(
                "/api/v1/auth/oidc/callback",
                params={"code": "synthetic-code", "state": state},
                follow_redirects=False,
            )
            elapsed = time.perf_counter() - started
        return callback, elapsed, provider_transport

    callback, elapsed, provider_transport = asyncio.run(run())
    assert callback.status_code == 503
    assert callback.json() == {"detail": "Authentication unavailable"}
    assert provider_transport.jwks_attempts == 1
    assert elapsed <= 3.5
    print(f"jwks-fetch-outage elapsed_ms={elapsed * 1000:.1f}")
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(AppUser)) == 0
        assert session.scalar(select(func.count()).select_from(AppSession)) == 0


@pytest.mark.skipif(
    not _RECOVERY_TESTS_ENABLED,
    reason="requires the isolated local Keycloak container to be running after restart",
)
def test_keycloak_discovery_recovers_after_restart() -> None:
    settings = get_settings()

    async def run() -> tuple[int, float]:
        started = time.perf_counter()
        async with httpx2.AsyncClient(timeout=3.0) as client:
            deadline = started + 60
            while time.perf_counter() < deadline:
                try:
                    response = await client.get(str(settings.oidc_discovery_url))
                except httpx2.HTTPError:
                    await asyncio.sleep(0.5)
                    continue
                if response.status_code == 200:
                    return response.status_code, time.perf_counter() - started
                await asyncio.sleep(0.5)
        raise AssertionError("Keycloak discovery did not recover within 60 seconds")

    status_code, elapsed = asyncio.run(run())
    assert status_code == 200
    assert elapsed <= 3.5
    print(f"keycloak-discovery-recovery elapsed_ms={elapsed * 1000:.1f}")
