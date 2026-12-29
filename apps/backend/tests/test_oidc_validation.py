import asyncio
import base64
import hashlib
import json
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import httpx
import httpx2
import pytest
from core.config import get_settings
from core.models import AppSession, AppUser, OidcLoginTransaction
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from identity.routes import IdentityRoutes
from identity.service import IdentityStore, digest
from joserfc import jwt
from joserfc.jwk import OctKey, RSAKey
from sqlalchemy import func, select


class SyntheticProvider:
    def __init__(
        self,
        issuer: str,
        client_id: str,
        redirect_uri: str,
        scenario: str = "valid",
    ) -> None:
        self.issuer = issuer
        self.scenario = scenario
        self.client_id = client_id
        self.redirect_uri = redirect_uri
        self.token_endpoint = (
            "http://keycloak:8080/realms/ai-career-agent/protocol/openid-connect/token"
        )
        self.jwks_uri = "http://keycloak:8080/realms/ai-career-agent/protocol/openid-connect/certs"
        self.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.untrusted_private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )
        self.key_id = "synthetic-signing-key"
        self.public_jwk = RSAKey.import_key(
            self.private_key,
            {"kid": self.key_id, "use": "sig", "alg": "RS256"},
        ).as_dict(private=False)
        self.expected_challenge = ""
        self.nonce = ""
        self.used_codes: set[str] = set()
        self.token_requests = 0
        self.jwks_requests = 0
        self.pkce_valid: bool | None = None
        self.redirect_uri_valid: bool | None = None

    def discovery(self) -> dict[str, object]:
        base = "http://keycloak:8080/realms/ai-career-agent/protocol/openid-connect"
        return {
            "issuer": self.issuer,
            "authorization_endpoint": f"{base}/auth",
            "token_endpoint": self.token_endpoint,
            "jwks_uri": self.jwks_uri,
            "response_types_supported": ["code"],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": ["RS256"],
            "token_endpoint_auth_methods_supported": ["none"],
            "code_challenge_methods_supported": ["S256"],
        }

    def _claims(self) -> dict[str, object]:
        now = int(datetime.now(UTC).timestamp())
        claims: dict[str, object] = {
            "iss": self.issuer,
            "sub": "synthetic-user-subject",
            "aud": self.client_id,
            "exp": now + 300,
            "iat": now,
            "nonce": self.nonce,
            "email": "oidc-test@local.test",
            "email_verified": True,
        }
        if self.scenario == "wrong-issuer":
            claims["iss"] = "https://wrong-issuer.invalid"
        elif self.scenario == "wrong-audience":
            claims["aud"] = "different-client"
        elif self.scenario == "expired":
            claims["exp"] = now - 60
        elif self.scenario == "not-before":
            claims["nbf"] = now + 120
        elif self.scenario == "future-issued-at":
            claims["iat"] = now + 3600
        elif self.scenario == "nonce-mismatch":
            claims["nonce"] = "different-synthetic-nonce"
        elif self.scenario == "nonce-missing":
            claims.pop("nonce")
        return claims

    def _make_id_token(self) -> str:
        claims = self._claims()
        if self.scenario == "none-algorithm":
            return ".".join(
                (
                    _base64url(json.dumps({"alg": "none"}).encode()),
                    _base64url(json.dumps(claims, separators=(",", ":")).encode()),
                    "",
                )
            )
        if self.scenario == "hmac-public-key":
            modulus = self.private_key.public_key().public_numbers().n
            public_material = modulus.to_bytes((modulus.bit_length() + 7) // 8, "big")
            return jwt.encode(
                {"alg": "HS256", "kid": self.key_id},
                claims,
                OctKey.import_key(public_material),
            )
        if self.scenario == "invalid-signature":
            return jwt.encode(
                {"alg": "RS256", "kid": self.key_id},
                claims,
                RSAKey.import_key(self.untrusted_private_key),
            )
        if self.scenario == "unknown-key":
            return jwt.encode(
                {"alg": "RS256", "kid": "key-not-in-provider-set"},
                claims,
                RSAKey.import_key(self.untrusted_private_key),
            )
        return jwt.encode(
            {"alg": "RS256", "kid": self.key_id},
            claims,
            RSAKey.import_key(self.private_key),
        )

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        path = request.url.path
        if path.endswith("/.well-known/openid-configuration"):
            return httpx2.Response(200, json=self.discovery())
        if path.endswith("/protocol/openid-connect/token"):
            self.token_requests += 1
            form = parse_qs(request.content.decode())
            code = form.get("code", [""])[0]
            verifier = form.get("code_verifier", [""])[0]
            redirect_uri = form.get("redirect_uri", [""])[0]
            challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
            actual_challenge = challenge.rstrip(b"=").decode()
            self.pkce_valid = actual_challenge == self.expected_challenge
            self.redirect_uri_valid = redirect_uri == self.redirect_uri
            if code in self.used_codes:
                return httpx2.Response(
                    400,
                    json={"error": "invalid_grant", "error_description": "Code replay"},
                )
            if not self.pkce_valid or not self.redirect_uri_valid or not verifier:
                return httpx2.Response(
                    400,
                    json={"error": "invalid_grant", "error_description": "Invalid binding"},
                )
            self.used_codes.add(code)
            return httpx2.Response(
                200,
                json={
                    "access_token": "synthetic-access-token",
                    "token_type": "Bearer",
                    "expires_in": 300,
                    "id_token": self._make_id_token(),
                },
            )
        if path.endswith("/protocol/openid-connect/certs"):
            self.jwks_requests += 1
            return httpx2.Response(200, json={"keys": [self.public_jwk]})
        return httpx2.Response(404, json={"error": "not_found"})


def _base64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


def _assert_error_redirect(response: httpx.Response, code: str) -> None:
    assert response.status_code == 302
    assert response.headers["location"] == (
        f"{str(get_settings().web_origin).rstrip('/')}/?auth_error={code}"
    )
    assert response.headers["cache-control"] == "no-store"
    assert response.content == b""


def _make_routes(
    identity_store: IdentityStore,
    scenario: str,
) -> tuple[IdentityRoutes, SyntheticProvider, FastAPI]:
    settings = get_settings()
    routes = IdentityRoutes(settings, identity_store.sessions)
    provider = SyntheticProvider(
        str(settings.oidc_issuer_url),
        settings.oidc_client_id,
        str(settings.oidc_redirect_uri),
        scenario,
    )
    routes.client.client_kwargs["transport"] = httpx2.MockTransport(provider.handle)
    app = FastAPI()
    app.state.identity_routes = routes
    app.include_router(routes.router, prefix="/api/v1/auth")
    return routes, provider, app


def _change_transaction(
    routes: IdentityRoutes,
    state: str,
    change: str,
) -> None:
    with routes.store.sessions.begin() as session:
        transaction = session.scalar(
            select(OidcLoginTransaction).where(OidcLoginTransaction.state_digest == digest(state))
        )
        assert transaction is not None
        data = routes.store.decrypt_transaction(transaction.encrypted_session_data)
        changed = False

        def mutate(value: object) -> None:
            nonlocal changed
            if not isinstance(value, dict):
                return
            for key, child in value.items():
                if change == "pkce" and key == "code_verifier":
                    value[key] = "synthetic-wrong-pkce-verifier"
                    changed = True
                elif change == "redirect-uri" and key == "redirect_uri":
                    value[key] = "http://localhost:8000/wrong-callback"
                    changed = True
                else:
                    mutate(child)

        mutate(data)
        assert changed
        transaction.encrypted_session_data = routes.store.encrypt_transaction(data)


async def _start_and_callback(
    provider: SyntheticProvider,
    client: httpx.AsyncClient,
    routes: IdentityRoutes,
    change: str | None = None,
    code: str = "synthetic-authorization-code",
) -> httpx.Response:
    start = await client.get(
        "/api/v1/auth/oidc/start",
        params={"mode": "login"},
        follow_redirects=False,
    )
    assert start.status_code == 302
    authorization = parse_qs(urlsplit(start.headers["location"]).query)
    state = authorization["state"][0]
    provider.expected_challenge = authorization["code_challenge"][0]
    provider.nonce = authorization["nonce"][0]
    if change:
        _change_transaction(routes, state, change)
    return await client.get(
        "/api/v1/auth/oidc/callback",
        params={"code": code, "state": state},
        follow_redirects=False,
    )


@pytest.mark.parametrize(
    "scenario,change,expected_jwks",
    [
        ("wrong-issuer", None, True),
        ("wrong-audience", None, True),
        ("invalid-signature", None, True),
        ("unknown-key", None, True),
        ("expired", None, True),
        ("not-before", None, True),
        ("future-issued-at", None, True),
        ("nonce-mismatch", None, True),
        ("nonce-missing", None, True),
        ("none-algorithm", None, True),
        ("hmac-public-key", None, True),
        ("valid", "pkce", False),
        ("valid", "redirect-uri", False),
    ],
)
def test_real_callback_validation_rejects_bad_protocol_inputs_generically(
    identity_store: IdentityStore,
    scenario: str,
    change: str | None,
    expected_jwks: bool,
) -> None:
    routes, provider, app = _make_routes(identity_store, scenario)

    async def run() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://localhost:8000",
        ) as client:
            response = await _start_and_callback(provider, client, routes, change)
        return response

    response = asyncio.run(run())
    _assert_error_redirect(response, "invalid")
    assert "synthetic" not in response.text
    assert (provider.jwks_requests > 0) is expected_jwks
    if change == "pkce":
        assert provider.pkce_valid is False
    if change == "redirect-uri":
        assert provider.redirect_uri_valid is False
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(AppUser)) == 0
        assert session.scalar(select(func.count()).select_from(AppSession)) == 0


def test_provider_rejects_replayed_authorization_code_after_a_valid_callback(
    identity_store: IdentityStore,
) -> None:
    routes, provider, app = _make_routes(identity_store, "valid")
    code = "single-use-synthetic-authorization-code"

    async def run() -> tuple[httpx.Response, httpx.Response]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://localhost:8000",
        ) as client:
            accepted = await _start_and_callback(provider, client, routes, code=code)
            rejected = await _start_and_callback(provider, client, routes, code=code)
        return accepted, rejected

    accepted, rejected = asyncio.run(run())
    assert accepted.status_code == 302
    _assert_error_redirect(rejected, "invalid")
    assert provider.token_requests == 2
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(AppUser)) == 1
        assert session.scalar(select(func.count()).select_from(AppSession)) == 1


def test_replayed_callback_state_does_not_exchange_code_again(
    identity_store: IdentityStore,
) -> None:
    _routes, provider, app = _make_routes(identity_store, "valid")

    async def run() -> tuple[httpx.Response, httpx.Response]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://localhost:8000",
        ) as client:
            start = await client.get(
                "/api/v1/auth/oidc/start",
                params={"mode": "login"},
                follow_redirects=False,
            )
            authorization = parse_qs(urlsplit(start.headers["location"]).query)
            state = authorization["state"][0]
            provider.expected_challenge = authorization["code_challenge"][0]
            provider.nonce = authorization["nonce"][0]
            first = await client.get(
                "/api/v1/auth/oidc/callback",
                params={"code": "single-use-code", "state": state},
                follow_redirects=False,
            )
            second = await client.get(
                "/api/v1/auth/oidc/callback",
                params={"code": "single-use-code", "state": state},
                follow_redirects=False,
            )
        return first, second

    accepted, rejected = asyncio.run(run())
    assert accepted.status_code == 302
    _assert_error_redirect(rejected, "invalid")
    assert provider.token_requests == 1
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(AppUser)) == 1
        assert session.scalar(select(func.count()).select_from(AppSession)) == 1


def test_valid_synthetic_callback_control_provisions_one_session(
    identity_store: IdentityStore,
) -> None:
    routes, provider, app = _make_routes(identity_store, "valid")

    async def run() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://localhost:8000",
        ) as client:
            return await _start_and_callback(provider, client, routes)

    response = asyncio.run(run())
    assert response.status_code == 302
    assert response.headers["location"] == "http://localhost:3000/"
    assert provider.jwks_requests > 0
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(AppUser)) == 1
        assert session.scalar(select(func.count()).select_from(AppSession)) == 1


def test_oidc_start_rate_limit_allows_ten_and_rejects_the_eleventh(
    identity_store: IdentityStore,
) -> None:
    _routes, _provider, app = _make_routes(identity_store, "valid")

    async def run() -> list[httpx.Response]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://localhost:8000",
        ) as client:
            responses = []
            for _ in range(11):
                client.cookies.clear()
                responses.append(
                    await client.get(
                        "/api/v1/auth/oidc/start",
                        params={"mode": "login"},
                        follow_redirects=False,
                    )
                )
        return responses

    responses = asyncio.run(run())
    assert [response.status_code for response in responses[:10]] == [302] * 10
    _assert_error_redirect(responses[10], "rate_limited")
    assert "Retry-After" in responses[10].headers
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(AppUser)) == 0
        assert session.scalar(select(func.count()).select_from(AppSession)) == 0


def test_oidc_callback_rate_limit_allows_twenty_and_rejects_the_twenty_first(
    identity_store: IdentityStore,
) -> None:
    _routes, _provider, app = _make_routes(identity_store, "valid")

    async def run() -> list[httpx.Response]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://localhost:8000",
        ) as client:
            return [
                await client.get(
                    "/api/v1/auth/oidc/callback",
                    params={"code": "synthetic-code", "state": "unbound-state"},
                    follow_redirects=False,
                )
                for _ in range(21)
            ]

    responses = asyncio.run(run())
    for response in responses[:20]:
        _assert_error_redirect(response, "invalid")
    _assert_error_redirect(responses[20], "rate_limited")
    assert "Retry-After" in responses[20].headers
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(AppUser)) == 0
        assert session.scalar(select(func.count()).select_from(AppSession)) == 0


@pytest.mark.parametrize("stage", ["start", "callback"])
def test_provider_failure_redirects_without_disclosing_details(
    identity_store: IdentityStore, monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    routes, provider, app = _make_routes(identity_store, "valid")
    original = provider.handle

    def fail(request: httpx2.Request) -> httpx2.Response:
        if stage == "start" or request.url.path.endswith("/protocol/openid-connect/token"):
            raise httpx2.ConnectError("synthetic-provider-private-detail", request=request)
        return original(request)

    monkeypatch.setattr(provider, "handle", fail)
    routes.client.client_kwargs["transport"] = httpx2.MockTransport(provider.handle)

    async def run() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://localhost:8000"
        ) as client:
            if stage == "start":
                return await client.get("/api/v1/auth/oidc/start?mode=login")
            return await _start_and_callback(provider, client, routes)

    response = asyncio.run(run())
    _assert_error_redirect(response, "unavailable")
    assert "synthetic-provider-private-detail" not in str(response.headers)
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(AppUser)) == 0
        assert session.scalar(select(func.count()).select_from(AppSession)) == 0
