import asyncio
import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta, tzinfo
from types import SimpleNamespace, TracebackType
from typing import Annotated, Self

import httpx
import pytest
from core.config import get_settings
from core.models import (
    AppSession,
    AppUser,
    AuthRateLimitWindow,
    ExternalIdentity,
    OidcLoginTransaction,
)
from fastapi import Depends, FastAPI, Response
from identity.routes import IdentityRoutes, require_verified_principal
from identity.service import (
    OIDC_BINDING_COOKIE,
    OIDC_TRANSACTION_SECONDS,
    SESSION_ABSOLUTE_SECONDS,
    SESSION_COOKIE,
    SESSION_IDLE_SECONDS,
    IdentityStore,
    InvalidOidcTransaction,
    RateLimitExceeded,
    VerifiedPrincipal,
    safe_return_path,
)
from sqlalchemy import func, select, update
from sqlalchemy.exc import SQLAlchemyError


def test_safe_return_path_rejects_external_and_control_targets() -> None:
    assert safe_return_path("/account?tab=overview") == "/account?tab=overview"
    for candidate in (
        "https://example.invalid",
        "//example.invalid",
        "/%2f%2fexample.invalid",
        r"/\example.invalid",
        "/%0d%0aLocation:",
        "account",
    ):
        with pytest.raises(ValueError):
            safe_return_path(candidate)


def test_encrypted_oidc_transaction_is_bound_and_single_use(
    identity_store: IdentityStore,
) -> None:
    state = "synthetic-oidc-state"
    binding = "synthetic-browser-binding"
    session_data = {"_state_keycloak_synthetic": {"nonce": "synthetic-nonce"}}
    encrypted = identity_store.encrypt_transaction(session_data)

    assert b"synthetic-nonce" not in encrypted
    identity_store.record_transaction(state, binding, encrypted, "/")
    with pytest.raises(InvalidOidcTransaction):
        identity_store.consume_transaction(state, "different-browser-binding")

    assert identity_store.consume_transaction(state, binding) == (session_data, "/")
    with pytest.raises(InvalidOidcTransaction):
        identity_store.consume_transaction(state, binding)
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(OidcLoginTransaction)) == 0


def test_identity_mapping_is_stable_and_session_secret_is_not_persisted(
    identity_store: IdentityStore,
) -> None:
    issuer = "http://localhost:8080/realms/ai-career-agent"
    subject = "immutable-provider-subject"
    user, first_token, first_csrf, _, idle_expiry, absolute_expiry = (
        identity_store.authenticate_identity(issuer, subject, "first@local.test", True, None)
    )
    updated_user, second_token, second_csrf, _, _, _ = identity_store.authenticate_identity(
        issuer, subject, "renamed@local.test", True, first_token
    )
    separate_user, _, _, _, _, _ = identity_store.authenticate_identity(
        issuer, "different-subject", "renamed@local.test", True, None
    )

    assert updated_user.id == user.id
    assert updated_user.email == "renamed@local.test"
    assert separate_user.id != user.id
    assert first_token != second_token
    assert first_csrf != second_csrf
    assert identity_store.load_session(first_token) is None
    assert SESSION_IDLE_SECONDS == 1800
    assert SESSION_ABSOLUTE_SECONDS == 43200
    assert idle_expiry <= absolute_expiry

    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(AppUser)) == 2
        assert session.scalar(select(func.count()).select_from(ExternalIdentity)) == 2
        saved = session.scalar(
            select(AppSession).where(
                AppSession.token_digest == hashlib.sha256(second_token.encode()).digest()
            )
        )
        assert saved is not None
        assert saved.token_digest == hashlib.sha256(second_token.encode()).digest()
        assert saved.csrf_digest == hashlib.sha256(second_csrf.encode()).digest()
        assert second_token.encode() not in saved.token_digest
        assert second_csrf.encode() not in saved.csrf_digest


def test_concurrent_first_login_creates_one_identity(identity_store: IdentityStore) -> None:
    arguments = (
        "http://localhost:8080/realms/ai-career-agent",
        "concurrent-subject",
        "concurrent@local.test",
        True,
        None,
    )
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(lambda _: identity_store.authenticate_identity(*arguments), range(2))
        )

    assert results[0][0].id == results[1][0].id
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(AppUser)) == 1
        assert session.scalar(select(func.count()).select_from(ExternalIdentity)) == 1
        assert session.scalar(select(func.count()).select_from(AppSession)) == 2


def test_session_idle_and_absolute_expiry_and_revocation(
    identity_store: IdentityStore,
) -> None:
    user, token, _, session_id, _, absolute_expiry = identity_store.authenticate_identity(
        "http://localhost:8080/realms/ai-career-agent",
        "session-subject",
        "session@local.test",
        True,
        None,
    )
    assert identity_store.load_session(token) is not None
    active_context = identity_store.load_session(token)
    assert active_context is not None
    assert active_context.absolute_expires_at == absolute_expiry
    assert active_context.idle_expires_at <= absolute_expiry

    with identity_store.sessions.begin() as session:
        session.execute(
            update(AppSession)
            .where(AppSession.id == session_id)
            .values(idle_expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )
    assert identity_store.load_session(token) is None
    identity_store.cleanup_expired()
    with identity_store.sessions() as session:
        assert session.get(AppSession, session_id) is None

    _, second_token, _, second_id, _, _ = identity_store.authenticate_identity(
        "http://localhost:8080/realms/ai-career-agent",
        "another-session-subject",
        "another@local.test",
        True,
        None,
    )
    identity_store.revoke_session(second_token)
    assert identity_store.load_session(second_token) is None
    with identity_store.sessions.begin() as session:
        session.execute(
            update(AppSession)
            .where(AppSession.id == second_id)
            .values(
                idle_expires_at=datetime.now(UTC) - timedelta(seconds=2),
                absolute_expires_at=datetime.now(UTC) - timedelta(seconds=1),
            )
        )
    assert identity_store.load_session(second_token) is None

    _, bounded_token, _, bounded_id, _, _ = identity_store.authenticate_identity(
        "http://localhost:8080/realms/ai-career-agent",
        "bounded-session-subject",
        "bounded@local.test",
        True,
        None,
    )
    bounded_absolute_expiry = datetime.now(UTC) + timedelta(seconds=30)
    with identity_store.sessions.begin() as session:
        session.execute(
            update(AppSession)
            .where(AppSession.id == bounded_id)
            .values(
                idle_expires_at=datetime.now(UTC) + timedelta(seconds=1),
                absolute_expires_at=bounded_absolute_expiry,
            )
        )
    bounded_context = identity_store.load_session(bounded_token)
    assert bounded_context is not None
    assert bounded_context.absolute_expires_at == bounded_absolute_expiry
    assert bounded_context.idle_expires_at == bounded_absolute_expiry
    refreshed_context = identity_store.load_session(bounded_token)
    assert refreshed_context is not None
    assert refreshed_context.absolute_expires_at == bounded_absolute_expiry
    assert refreshed_context.idle_expires_at == bounded_absolute_expiry

    with identity_store.sessions.begin() as session:
        session.execute(
            update(AppSession)
            .where(AppSession.id == bounded_id)
            .values(
                idle_expires_at=datetime.now(UTC) - timedelta(seconds=2),
                absolute_expires_at=datetime.now(UTC) - timedelta(seconds=1),
            )
        )
    assert identity_store.load_session(bounded_token) is None
    identity_store.cleanup_expired()
    with identity_store.sessions() as session:
        assert session.get(AppSession, bounded_id) is None
    assert user.id


@pytest.mark.parametrize("boundary", ["idle_expires_at", "absolute_expires_at"])
def test_session_is_rejected_at_exact_expiration_boundary(
    identity_store: IdentityStore,
    monkeypatch: pytest.MonkeyPatch,
    boundary: str,
) -> None:
    import identity.service as identity_service

    fixed_now = datetime(2030, 1, 1, tzinfo=UTC)

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> "FrozenDateTime":
            return cls(2030, 1, 1, tzinfo=tz)

    class FakeSession:
        def __enter__(self) -> Self:
            return self

        def __exit__(
            self,
            _exception_type: type[BaseException] | None,
            _exception: BaseException | None,
            _traceback: TracebackType | None,
        ) -> None:
            return None

        def scalar(self, _statement: object) -> SimpleNamespace:
            return stored

    class FakeSessionFactory:
        def begin(self) -> FakeSession:
            return FakeSession()

    monkeypatch.setattr(identity_service, "datetime", FrozenDateTime)
    values = {
        "idle_expires_at": fixed_now + timedelta(minutes=5),
        "absolute_expires_at": fixed_now + timedelta(hours=12),
    }
    values[boundary] = fixed_now
    if boundary == "absolute_expires_at":
        values["idle_expires_at"] = fixed_now + timedelta(seconds=1)
    stored = SimpleNamespace(revoked_at=None, **values)
    monkeypatch.setattr(identity_store, "sessions", FakeSessionFactory())

    assert identity_store.load_session("synthetic-session") is None


def test_activity_renews_idle_expiry_but_never_past_absolute_limit(
    identity_store: IdentityStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import identity.service as identity_service

    fixed_now = datetime(2030, 1, 1, tzinfo=UTC)

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> "FrozenDateTime":
            return cls(2030, 1, 1, tzinfo=tz)

    monkeypatch.setattr(identity_service, "datetime", FrozenDateTime)
    _, token, _, session_id, _, _ = identity_store.authenticate_identity(
        "http://localhost:8080/realms/ai-career-agent",
        "renewal-boundary-subject",
        "renewal@local.test",
        True,
        None,
    )
    absolute_expiry = fixed_now + timedelta(hours=12)
    with identity_store.sessions.begin() as session:
        session.execute(
            update(AppSession)
            .where(AppSession.id == session_id)
            .values(
                idle_expires_at=fixed_now + timedelta(seconds=1),
                absolute_expires_at=absolute_expiry,
            )
        )

    renewed = identity_store.load_session(token)
    assert renewed is not None
    assert renewed.idle_expires_at == fixed_now + timedelta(minutes=30)

    absolute_expiry = fixed_now + timedelta(minutes=5)
    with identity_store.sessions.begin() as session:
        session.execute(
            update(AppSession)
            .where(AppSession.id == session_id)
            .values(
                idle_expires_at=fixed_now + timedelta(seconds=1),
                absolute_expires_at=absolute_expiry,
            )
        )
    bounded = identity_store.load_session(token)
    assert bounded is not None
    assert bounded.idle_expires_at == absolute_expiry


def test_new_login_rotates_session_identifier_and_revokes_old_session(
    identity_store: IdentityStore,
) -> None:
    issuer = "http://localhost:8080/realms/ai-career-agent"
    _, old_token, _, _, _, _ = identity_store.authenticate_identity(
        issuer,
        "rotation-subject",
        "rotation@local.test",
        True,
        None,
    )
    _, new_token, _, _, _, _ = identity_store.authenticate_identity(
        issuer,
        "rotation-subject",
        "rotation@local.test",
        True,
        old_token,
    )

    assert new_token != old_token
    assert identity_store.load_session(old_token) is None
    assert identity_store.load_session(new_token) is not None


def test_cleanup_removes_expired_transactions_and_rate_windows(
    identity_store: IdentityStore,
) -> None:
    identity_store.record_transaction(
        "expired-state",
        "synthetic-browser-binding",
        identity_store.encrypt_transaction({"synthetic": "state"}),
        "/",
    )
    identity_store.enforce_rate_limit("cleanup-test", "192.0.2.88", 2)
    with identity_store.sessions.begin() as session:
        session.execute(
            update(OidcLoginTransaction).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )
        session.execute(
            update(AuthRateLimitWindow).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )

    identity_store.cleanup_expired()

    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(OidcLoginTransaction)) == 0
        assert session.scalar(select(func.count()).select_from(AuthRateLimitWindow)) == 0


def test_auth_cookie_flags_include_http_only_lax_and_production_secure(
    identity_store: IdentityStore,
) -> None:
    settings = get_settings()
    routes = IdentityRoutes(settings, identity_store.sessions)
    development_response = Response()
    routes._set_cookie(development_response, SESSION_COOKIE, "synthetic-session", 1800)
    cookie = development_response.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Secure" not in cookie
    assert "Domain=" not in cookie

    production_routes = IdentityRoutes(
        settings.model_copy(update={"app_env": "production"}),
        identity_store.sessions,
    )
    production_response = Response()
    production_routes._set_cookie(production_response, SESSION_COOKIE, "synthetic-session", 1800)
    assert "Secure" in production_response.headers["set-cookie"]

    binding_response = Response()
    routes._set_cookie(
        binding_response,
        OIDC_BINDING_COOKIE,
        "synthetic-browser-binding",
        OIDC_TRANSACTION_SECONDS,
    )
    assert "Path=/api/v1/auth/oidc" in binding_response.headers["set-cookie"]


def test_unverified_identity_is_only_reported_as_authentication_state(
    identity_store: IdentityStore,
) -> None:
    import main

    user, token, csrf_token, _, _, _ = identity_store.authenticate_identity(
        "http://localhost:8080/realms/ai-career-agent",
        "unverified-subject",
        "unverified@local.test",
        False,
        None,
    )

    async def run() -> None:
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            client.cookies.set(SESSION_COOKIE, token)
            response = await client.get("/api/v1/auth/me")
        assert response.status_code == 200
        assert response.json() == {
            "id": str(user.id),
            "email": "unverified@local.test",
            "email_verified": False,
            "status": "active",
            "csrf_token": csrf_token,
        }

    asyncio.run(run())


def test_unverified_session_only_reaches_current_user_and_logout(
    identity_store: IdentityStore,
) -> None:
    settings = get_settings()
    routes = IdentityRoutes(settings, identity_store.sessions)
    app = FastAPI()
    app.state.identity_routes = routes
    app.include_router(routes.router, prefix="/api/v1/auth")

    @app.get("/test-only")
    def test_only(
        _principal: Annotated[VerifiedPrincipal, Depends(require_verified_principal)],
    ) -> dict[str, bool]:
        return {"allowed": True}

    _, token, csrf_token, _, _, _ = identity_store.authenticate_identity(
        str(settings.oidc_issuer_url),
        "unverified-boundary-subject",
        "unverified-boundary@local.test",
        False,
        None,
    )

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            client.cookies.set(SESSION_COOKIE, token)
            current_user = await client.get("/api/v1/auth/me")
            csrf_endpoint = await client.get("/api/v1/auth/csrf")
            protected = await client.get("/test-only")
            logout = await client.post(
                "/api/v1/auth/logout",
                headers={
                    "Origin": str(settings.web_origin).rstrip("/"),
                    "x-csrf-token": csrf_token,
                },
            )

        assert current_user.status_code == 200
        assert current_user.json()["email_verified"] is False
        assert current_user.json()["csrf_token"] == csrf_token
        assert csrf_endpoint.status_code == 403
        assert csrf_endpoint.json() == {"detail": "Email verification required"}
        assert protected.status_code == 403
        assert protected.json() == {"detail": "Email verification required"}
        assert logout.status_code == 204
        assert identity_store.load_session(token) is None

    asyncio.run(run())


def test_auth_access_log_filter_drops_authentication_urls() -> None:
    import logging

    import main

    filter_ = main.AuthAccessLogFilter()
    auth_record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        "",
        0,
        "GET /api/v1/auth/oidc/callback?code=synthetic-code HTTP/1.1",
        (),
        None,
    )
    health_record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        "",
        0,
        "GET /health/live HTTP/1.1",
        (),
        None,
    )
    assert not filter_.filter(auth_record)
    assert filter_.filter(health_record)


def test_logout_rejects_invalid_csrf_and_origin_then_revokes_session(
    identity_store: IdentityStore,
) -> None:
    _, token, csrf_token, _, _, _ = identity_store.authenticate_identity(
        "http://localhost:8080/realms/ai-career-agent",
        "logout-subject",
        "logout@local.test",
        True,
        None,
    )

    async def run() -> None:
        import main

        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            client.cookies.set(SESSION_COOKIE, token)
            wrong_csrf = await client.post(
                "/api/v1/auth/logout",
                headers={"Origin": "http://localhost:3000", "x-csrf-token": "invalid"},
            )
            wrong_origin = await client.post(
                "/api/v1/auth/logout",
                headers={"Origin": "https://attacker.invalid", "x-csrf-token": csrf_token},
            )
            assert wrong_csrf.status_code == 403
            assert wrong_origin.status_code == 403
            assert identity_store.load_session(token) is not None

            accepted = await client.post(
                "/api/v1/auth/logout",
                headers={"Origin": "http://localhost:3000", "x-csrf-token": csrf_token},
            )
        assert accepted.status_code == 204
        assert identity_store.load_session(token) is None

    asyncio.run(run())


def test_database_failure_for_current_user_is_generic(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import main

    def fail_session(_self: IdentityStore, _token: str) -> None:
        raise SQLAlchemyError("synthetic database detail")

    monkeypatch.setattr(IdentityStore, "load_session", fail_session)

    async def run() -> None:
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            client.cookies.set(SESSION_COOKIE, "synthetic-session")
            response = await client.get("/api/v1/auth/me")
        assert response.status_code == 503
        assert response.json() == {"detail": "Authentication unavailable"}
        assert "synthetic database detail" not in response.text

    asyncio.run(run())


@pytest.mark.parametrize("endpoint", ["/me", "/csrf", "/logout"])
def test_invalid_session_401_deletes_the_cookie(
    identity_store: IdentityStore, endpoint: str
) -> None:
    settings = get_settings()
    routes = IdentityRoutes(settings, identity_store.sessions)
    app = FastAPI()
    app.state.identity_routes = routes
    app.include_router(routes.router, prefix="/api/v1/auth")

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            client.cookies.set(
                SESSION_COOKIE, "invalid-session", domain="localhost.local", path="/"
            )
            method = "POST" if endpoint == "/logout" else "GET"
            response = await client.request(method, f"/api/v1/auth{endpoint}")
            assert SESSION_COOKIE not in client.cookies
        assert response.status_code == 401
        assert response.json() == {"detail": "Authentication required"}
        cookie = response.headers["set-cookie"]
        assert f"{SESSION_COOKIE}=" in cookie
        assert "Max-Age=0" in cookie
        assert "Path=/" in cookie
        assert "HttpOnly" in cookie
        assert "SameSite=lax" in cookie
        assert response.headers["cache-control"] == "no-store"

    asyncio.run(run())


def test_rate_limit_uses_hashed_peer_and_resets_expired_window(
    identity_store: IdentityStore,
) -> None:
    peer = "192.0.2.77"
    identity_store.enforce_rate_limit("auth-start", peer, 2)
    identity_store.enforce_rate_limit("auth-start", peer, 2)
    with pytest.raises(RateLimitExceeded):
        identity_store.enforce_rate_limit("auth-start", peer, 2)

    with identity_store.sessions.begin() as session:
        row = session.scalar(select(AuthRateLimitWindow))
        assert row is not None
        assert row.key_digest != peer.encode()
        session.execute(
            update(AuthRateLimitWindow)
            .where(AuthRateLimitWindow.key_digest == row.key_digest)
            .values(window_started_at=datetime.now(UTC) - timedelta(seconds=61))
        )

    identity_store.enforce_rate_limit("auth-start", peer, 2)
    with identity_store.sessions() as session:
        assert session.scalar(select(AuthRateLimitWindow.request_count)) == 1


def test_auth_endpoints_reject_anonymous_and_open_redirect_requests(
    identity_store: IdentityStore,
) -> None:
    import main

    async def run() -> None:
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            anonymous = await client.get("/api/v1/auth/me")
            redirect = await client.get(
                "/api/v1/auth/oidc/start",
                params={"mode": "login", "next": "https://example.invalid"},
            )
            invalid_callback = await client.get(
                "/api/v1/auth/oidc/callback",
                params={"error": "synthetic-private-provider-detail", "state": "unbound-state"},
            )
            missing_mode = await client.get("/api/v1/auth/oidc/start")
            invalid_mode = await client.get(
                "/api/v1/auth/oidc/start", params={"mode": "synthetic-invalid"}
            )
        assert anonymous.status_code == 401
        assert anonymous.json() == {"detail": "Authentication required"}
        for result in (redirect, invalid_callback, missing_mode, invalid_mode):
            assert result.status_code == 302
            assert result.headers["location"] == "http://localhost:3000/?auth_error=invalid"
            assert result.content == b""
            assert "synthetic" not in str(result.headers)

    asyncio.run(run())
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(AppUser)) == 0
        assert session.scalar(select(func.count()).select_from(AppSession)) == 0


@pytest.mark.parametrize(
    "userinfo",
    [
        {
            "iss": "https://attacker.invalid",
            "sub": "synthetic-subject",
            "email": "synthetic@local.test",
            "email_verified": True,
        },
        {
            "iss": "http://localhost:8080/realms/ai-career-agent",
            "sub": "",
            "email": "synthetic@local.test",
            "email_verified": True,
        },
        {
            "iss": "http://localhost:8080/realms/ai-career-agent",
            "sub": "synthetic-subject",
            "email": "synthetic\n@local.test",
            "email_verified": True,
        },
        {
            "iss": "http://localhost:8080/realms/ai-career-agent",
            "sub": "synthetic-subject",
            "email": "synthetic@local.test",
            "email_verified": None,
        },
    ],
)
def test_callback_rejects_invalid_provider_claims(
    identity_store: IdentityStore,
    monkeypatch: pytest.MonkeyPatch,
    userinfo: dict[str, object],
) -> None:
    settings = get_settings()
    routes = IdentityRoutes(settings, identity_store.sessions)
    state = "synthetic-callback-state"
    binding = "b" * 43
    routes.store.record_transaction(
        state,
        binding,
        routes.store.encrypt_transaction(
            {"_state_keycloak_synthetic": {"nonce": "synthetic-nonce"}}
        ),
        "/",
    )

    async def fake_authorize_access_token(*_args: object, **_kwargs: object) -> dict[str, object]:
        return {"userinfo": userinfo}

    monkeypatch.setattr(routes.client, "authorize_access_token", fake_authorize_access_token)
    app = FastAPI()
    app.include_router(routes.router, prefix="/api/v1/auth")

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            client.cookies.set(OIDC_BINDING_COOKIE, binding)
            response = await client.get(
                "/api/v1/auth/oidc/callback",
                params={"code": "synthetic-code", "state": state},
            )
        assert response.status_code == 302
        assert response.headers["location"] == "http://localhost:3000/?auth_error=invalid"
        assert response.content == b""

    asyncio.run(run())
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(AppUser)) == 0
        assert session.scalar(select(func.count()).select_from(AppSession)) == 0


def test_cors_is_restricted_to_configured_web_origin() -> None:
    import main

    async def run() -> None:
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            allowed = await client.options(
                "/api/v1/auth/logout",
                headers={
                    "Origin": "http://localhost:3000",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "x-csrf-token",
                },
            )
            denied = await client.options(
                "/api/v1/auth/logout",
                headers={
                    "Origin": "https://attacker.invalid",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "x-csrf-token",
                },
            )
        assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
        assert allowed.headers["access-control-allow-credentials"] == "true"
        assert "access-control-allow-origin" not in denied.headers

    asyncio.run(run())
