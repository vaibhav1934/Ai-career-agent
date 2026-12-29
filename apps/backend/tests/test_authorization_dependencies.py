import asyncio
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from datetime import UTC, datetime, timedelta
from typing import Annotated

import httpx
import pytest
from core.config import get_settings
from core.models import AppSession, AppUser
from fastapi import Depends, FastAPI
from identity.routes import (
    IdentityRoutes,
    require_csrf_and_origin,
    require_verified_principal,
)
from identity.service import (
    SESSION_COOKIE,
    IdentityStore,
    SessionContext,
    VerifiedPrincipal,
    digest,
)
from sqlalchemy import select, update


def _authorization_app(identity_store: IdentityStore) -> FastAPI:
    app = FastAPI()
    app.state.identity_routes = IdentityRoutes(get_settings(), identity_store.sessions)

    @app.get("/principal")
    def principal(
        verified: Annotated[VerifiedPrincipal, Depends(require_verified_principal)],
    ) -> dict[str, str]:
        return {"user_id": str(verified.user_id)}

    @app.post("/write")
    def write(
        verified: Annotated[VerifiedPrincipal, Depends(require_csrf_and_origin)],
    ) -> dict[str, str]:
        return {"user_id": str(verified.user_id)}

    return app


def _login(
    identity_store: IdentityStore,
    *,
    subject: str,
    verified: bool = True,
) -> tuple[str, str, tuple[uuid.UUID, uuid.UUID]]:
    user, token, csrf_token, session_id, _, _ = identity_store.authenticate_identity(
        str(get_settings().oidc_issuer_url),
        subject,
        f"{subject}@local.test",
        verified,
        None,
    )
    return token, csrf_token, (user.id, session_id)


def test_verified_principal_comes_only_from_server_session(identity_store: IdentityStore) -> None:
    token, _, identity = _login(identity_store, subject="principal-user")
    user_id, _session_id = identity
    app = _authorization_app(identity_store)

    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost",
        ) as client:
            client.cookies.set(SESSION_COOKIE, token)
            response = await client.get(
                "/principal", params={"user_id": "00000000-0000-0000-0000-000000000000"}
            )
        assert response.status_code == 200
        assert response.json() == {"user_id": str(user_id)}
        assert VerifiedPrincipal.__dataclass_fields__.keys() == {"user_id"}

    asyncio.run(run())


def test_unauthenticated_request_is_rejected(identity_store: IdentityStore) -> None:
    app = _authorization_app(identity_store)

    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost",
        ) as client:
            response = await client.get("/principal")
        assert response.status_code == 401
        assert response.json() == {"detail": "Authentication required"}

    asyncio.run(run())


@pytest.mark.parametrize("state", ["invalid", "expired", "revoked", "disabled"])
def test_invalid_session_states_return_401_and_clear_cookie(
    identity_store: IdentityStore,
    state: str,
) -> None:
    token, _, identity = _login(identity_store, subject=f"invalid-{state}")
    user_id, session_id = identity
    if state == "expired":
        with identity_store.sessions.begin() as session:
            session.execute(
                update(AppSession)
                .where(AppSession.id == session_id)
                .values(idle_expires_at=datetime.now(UTC) - timedelta(seconds=1))
            )
    elif state == "revoked":
        identity_store.revoke_session(token)
    elif state == "disabled":
        with identity_store.sessions.begin() as session:
            session.execute(update(AppUser).where(AppUser.id == user_id).values(status="disabled"))

    app = _authorization_app(identity_store)

    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost",
        ) as client:
            client.cookies.set(SESSION_COOKIE, "invalid-session" if state == "invalid" else token)
            response = await client.get("/principal")
        assert response.status_code == 401
        assert response.json() == {"detail": "Authentication required"}
        assert "Max-Age=0" in response.headers["set-cookie"]
        assert response.headers["cache-control"] == "no-store"

    asyncio.run(run())


def test_unverified_session_cannot_obtain_verified_principal(
    identity_store: IdentityStore,
) -> None:
    token, _, _ = _login(
        identity_store,
        subject="unverified-dependency-user",
        verified=False,
    )
    app = _authorization_app(identity_store)

    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost",
        ) as client:
            client.cookies.set(SESSION_COOKIE, token)
            response = await client.get("/principal")
        assert response.status_code == 403
        assert response.json() == {"detail": "Email verification required"}

    asyncio.run(run())


@pytest.mark.parametrize(
    ("origin", "csrf"),
    [
        ("http://localhost:3000", "wrong"),
        ("https://attacker.invalid", "valid"),
        (None, "valid"),
        ("http://localhost:3000", None),
    ],
)
def test_state_change_requires_exact_origin_and_session_csrf(
    identity_store: IdentityStore,
    origin: str | None,
    csrf: str | None,
) -> None:
    token, csrf_token, _ = _login(identity_store, subject="csrf-origin-user")
    app = _authorization_app(identity_store)
    headers: dict[str, str] = {}
    if origin is not None:
        headers["Origin"] = origin
    if csrf is not None:
        headers["x-csrf-token"] = csrf_token if csrf == "valid" else csrf

    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost",
        ) as client:
            client.cookies.set(SESSION_COOKIE, token)
            response = await client.post("/write", headers=headers)
        assert response.status_code == 403
        assert response.json() == {"detail": "Invalid request"}

    asyncio.run(run())


def test_state_change_accepts_valid_origin_and_csrf(identity_store: IdentityStore) -> None:
    token, csrf_token, identity = _login(identity_store, subject="csrf-valid-user")
    user_id, _session_id = identity
    app = _authorization_app(identity_store)

    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost",
        ) as client:
            client.cookies.set(SESSION_COOKIE, token)
            response = await client.post(
                "/write",
                headers={"Origin": "http://localhost:3000", "x-csrf-token": csrf_token},
            )
        assert response.status_code == 200
        assert response.json() == {"user_id": str(user_id)}

    asyncio.run(run())


def test_concurrent_revocation_blocks_session_load_after_commit(
    identity_store: IdentityStore,
) -> None:
    token, _, _ = _login(identity_store, subject="concurrent-revocation-user")
    lock_acquired = threading.Event()
    allow_commit = threading.Event()
    load_started = threading.Event()

    def revoke_while_holding_row_lock() -> None:
        with identity_store.sessions.begin() as session:
            stored = session.scalar(
                select(AppSession).where(AppSession.token_digest == digest(token)).with_for_update()
            )
            assert stored is not None
            stored.revoked_at = datetime.now(UTC)
            lock_acquired.set()
            assert allow_commit.wait(timeout=5)

    def load_revoked_session() -> SessionContext | None:
        load_started.set()
        return identity_store.load_session(token)

    with ThreadPoolExecutor(max_workers=2) as executor:
        revocation = executor.submit(revoke_while_holding_row_lock)
        assert lock_acquired.wait(timeout=5)
        session_load = executor.submit(load_revoked_session)
        assert load_started.wait(timeout=5)
        with pytest.raises(FutureTimeoutError):
            session_load.result(timeout=0.1)
        allow_commit.set()
        revocation.result(timeout=5)
        assert session_load.result(timeout=5) is None
