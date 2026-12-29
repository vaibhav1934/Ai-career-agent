import hashlib
import hmac
import json
import math
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from core.config import Settings
from core.models import (
    AppSession,
    AppUser,
    AuthRateLimitWindow,
    ExternalIdentity,
    OidcLoginTransaction,
)
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import and_, case, delete, func, or_, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

SESSION_COOKIE = "career_agent_session"
OIDC_BINDING_COOKIE = "career_agent_oidc"
OIDC_TRANSACTION_SECONDS = 600
SESSION_IDLE_SECONDS = 30 * 60
SESSION_ABSOLUTE_SECONDS = 12 * 60 * 60
RATE_WINDOW_SECONDS = 60
RATE_RECORD_SECONDS = 600


class InvalidOidcTransaction(Exception):
    pass


class RateLimitExceeded(Exception):
    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after


class DisabledAccount(Exception):
    pass


@dataclass(frozen=True)
class IdentitySummary:
    id: uuid.UUID
    email: str
    email_verified: bool
    status: str


@dataclass(frozen=True)
class SessionContext:
    user: IdentitySummary
    session_id: uuid.UUID
    session_token: str
    csrf_token: str
    idle_expires_at: datetime
    absolute_expires_at: datetime


@dataclass(frozen=True)
class VerifiedPrincipal:
    user_id: uuid.UUID


def digest(value: str) -> bytes:
    return hashlib.sha256(value.encode("utf-8")).digest()


def csrf_token_for(session_token: str, secret: bytes) -> str:
    return hmac.new(secret, b"csrf-v1:" + session_token.encode(), hashlib.sha256).hexdigest()


class IdentityStore:
    def __init__(self, settings: Settings, sessions: sessionmaker[Session]) -> None:
        self.sessions = sessions
        self.rate_limit_key = settings.auth_rate_limit_hmac_key.get_secret_value().encode()
        self.fernet = Fernet(settings.oidc_transaction_encryption_key.get_secret_value().encode())

    def encrypt_transaction(self, state: dict[str, Any]) -> bytes:
        return self.fernet.encrypt(json.dumps(state, separators=(",", ":")).encode())

    def decrypt_transaction(self, encrypted_state: bytes) -> dict[str, Any]:
        try:
            data = json.loads(self.fernet.decrypt(encrypted_state))
        except (InvalidToken, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise InvalidOidcTransaction from error
        if not isinstance(data, dict):
            raise InvalidOidcTransaction
        return data

    def record_transaction(
        self,
        state: str,
        browser_binding: str,
        encrypted_state: bytes,
        return_path: str,
    ) -> None:
        now = datetime.now(UTC)
        binding_digest = digest(browser_binding)
        advisory_key = int.from_bytes(binding_digest[:8], "big", signed=True)
        with self.sessions.begin() as session:
            session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": advisory_key})
            active_count = session.scalar(
                select(func.count())
                .select_from(OidcLoginTransaction)
                .where(
                    OidcLoginTransaction.browser_binding_digest == binding_digest,
                    OidcLoginTransaction.expires_at > now,
                )
            )
            if active_count is not None and active_count >= 3:
                raise RateLimitExceeded(60)
            session.add(
                OidcLoginTransaction(
                    state_digest=digest(state),
                    browser_binding_digest=binding_digest,
                    encrypted_session_data=encrypted_state,
                    return_path=return_path,
                    expires_at=now + timedelta(seconds=OIDC_TRANSACTION_SECONDS),
                )
            )

    def consume_transaction(self, state: str, browser_binding: str) -> tuple[dict[str, Any], str]:
        now = datetime.now(UTC)
        statement = (
            delete(OidcLoginTransaction)
            .where(
                OidcLoginTransaction.state_digest == digest(state),
                OidcLoginTransaction.browser_binding_digest == digest(browser_binding),
                OidcLoginTransaction.expires_at > now,
            )
            .returning(
                OidcLoginTransaction.encrypted_session_data,
                OidcLoginTransaction.return_path,
            )
        )
        with self.sessions.begin() as session:
            row = session.execute(statement).one_or_none()
        if row is None:
            raise InvalidOidcTransaction
        return self.decrypt_transaction(row.encrypted_session_data), row.return_path

    def enforce_rate_limit(self, scope: str, peer: str, maximum: int) -> None:
        now = datetime.now(UTC)
        window_start = now - timedelta(seconds=RATE_WINDOW_SECONDS)
        expiry = now + timedelta(seconds=RATE_RECORD_SECONDS)
        key = hmac.new(
            self.rate_limit_key,
            f"rate-v1:{scope}:{peer}".encode(),
            hashlib.sha256,
        ).digest()
        statement = (
            insert(AuthRateLimitWindow)
            .values(
                key_digest=key,
                window_started_at=now,
                request_count=1,
                expires_at=expiry,
            )
            .on_conflict_do_update(
                index_elements=[AuthRateLimitWindow.key_digest],
                set_={
                    "window_started_at": case(
                        (AuthRateLimitWindow.window_started_at <= window_start, now),
                        else_=AuthRateLimitWindow.window_started_at,
                    ),
                    "request_count": case(
                        (AuthRateLimitWindow.window_started_at <= window_start, 1),
                        else_=AuthRateLimitWindow.request_count + 1,
                    ),
                    "expires_at": expiry,
                },
            )
            .returning(
                AuthRateLimitWindow.window_started_at,
                AuthRateLimitWindow.request_count,
            )
        )
        with self.sessions.begin() as session:
            result = session.execute(statement).one()
            started_at, request_count = result
        if request_count > maximum:
            retry_after = max(
                1,
                math.ceil(
                    (started_at + timedelta(seconds=RATE_WINDOW_SECONDS) - now).total_seconds()
                ),
            )
            raise RateLimitExceeded(retry_after)

    def authenticate_identity(
        self,
        issuer: str,
        subject: str,
        email: str,
        email_verified: bool,
        previous_session_token: str | None,
    ) -> tuple[IdentitySummary, str, str, uuid.UUID, datetime, datetime]:
        now = datetime.now(UTC)
        session_token = secrets.token_urlsafe(32)
        csrf_token = csrf_token_for(session_token, self.rate_limit_key)
        session_id = uuid.uuid4()
        absolute_expiry = now + timedelta(seconds=SESSION_ABSOLUTE_SECONDS)
        idle_expiry = min(now + timedelta(seconds=SESSION_IDLE_SECONDS), absolute_expiry)

        with self.sessions.begin() as session:
            existing = session.scalar(
                select(ExternalIdentity).where(
                    ExternalIdentity.issuer == issuer,
                    ExternalIdentity.subject == subject,
                )
            )
            if existing is None:
                user = AppUser(
                    email=email,
                    email_verified=email_verified,
                    status="active",
                    created_at=now,
                    updated_at=now,
                )
                session.add(user)
                session.flush()
                identity_id = session.scalar(
                    insert(ExternalIdentity)
                    .values(user_id=user.id, issuer=issuer, subject=subject)
                    .on_conflict_do_nothing(
                        index_elements=[
                            ExternalIdentity.issuer,
                            ExternalIdentity.subject,
                        ]
                    )
                    .returning(ExternalIdentity.id)
                )
                if identity_id is None:
                    session.delete(user)
                    session.flush()
                    existing = session.scalar(
                        select(ExternalIdentity).where(
                            ExternalIdentity.issuer == issuer,
                            ExternalIdentity.subject == subject,
                        )
                    )
                    if existing is None:
                        raise RuntimeError("identity conflict could not be resolved")
                    resolved_user = session.get(AppUser, existing.user_id)
                    if resolved_user is None:
                        raise RuntimeError("identity references a missing user")
                    if resolved_user.status != "active":
                        raise DisabledAccount
                    resolved_user.email = email
                    resolved_user.email_verified = email_verified
                    resolved_user.updated_at = now
                    user = resolved_user
            else:
                resolved_user = session.get(AppUser, existing.user_id)
                if resolved_user is None:
                    raise RuntimeError("identity references a missing user")
                if resolved_user.status != "active":
                    raise DisabledAccount
                resolved_user.email = email
                resolved_user.email_verified = email_verified
                resolved_user.updated_at = now
                user = resolved_user

            if previous_session_token:
                session.execute(
                    update(AppSession)
                    .where(
                        AppSession.token_digest == digest(previous_session_token),
                        AppSession.revoked_at.is_(None),
                    )
                    .values(revoked_at=now)
                )
            session.add(
                AppSession(
                    id=session_id,
                    user_id=user.id,
                    token_digest=digest(session_token),
                    csrf_digest=digest(csrf_token),
                    created_at=now,
                    last_seen_at=now,
                    idle_expires_at=idle_expiry,
                    absolute_expires_at=absolute_expiry,
                )
            )
            summary = IdentitySummary(user.id, user.email, user.email_verified, user.status)

        return summary, session_token, csrf_token, session_id, idle_expiry, absolute_expiry

    def load_session(self, session_token: str) -> SessionContext | None:
        now = datetime.now(UTC)
        with self.sessions.begin() as session:
            stored = session.scalar(
                select(AppSession)
                .where(AppSession.token_digest == digest(session_token))
                .with_for_update()
            )
            if (
                stored is None
                or stored.revoked_at is not None
                or stored.idle_expires_at <= now
                or stored.absolute_expires_at <= now
            ):
                return None
            user = session.get(AppUser, stored.user_id)
            if user is None or user.status != "active":
                stored.revoked_at = now
                return None
            csrf_token = csrf_token_for(session_token, self.rate_limit_key)
            if not hmac.compare_digest(stored.csrf_digest, digest(csrf_token)):
                stored.revoked_at = now
                return None
            stored.last_seen_at = now
            stored.idle_expires_at = min(
                now + timedelta(seconds=SESSION_IDLE_SECONDS),
                stored.absolute_expires_at,
            )
            summary = IdentitySummary(user.id, user.email, user.email_verified, user.status)
            context = SessionContext(
                user=summary,
                session_id=stored.id,
                session_token=session_token,
                csrf_token=csrf_token,
                idle_expires_at=stored.idle_expires_at,
                absolute_expires_at=stored.absolute_expires_at,
            )
        return context

    def revoke_session(self, session_token: str) -> None:
        with self.sessions.begin() as session:
            session.execute(
                update(AppSession)
                .where(
                    AppSession.token_digest == digest(session_token),
                    AppSession.revoked_at.is_(None),
                )
                .values(revoked_at=datetime.now(UTC))
            )

    def cleanup_expired(self) -> None:
        now = datetime.now(UTC)
        session_ids = (
            select(AppSession.id)
            .where(
                or_(
                    AppSession.idle_expires_at <= now,
                    AppSession.absolute_expires_at <= now,
                    and_(
                        AppSession.revoked_at.is_not(None),
                        AppSession.revoked_at <= now - timedelta(seconds=RATE_RECORD_SECONDS),
                    ),
                )
            )
            .order_by(AppSession.idle_expires_at)
            .limit(100)
        )
        transaction_ids = (
            select(OidcLoginTransaction.id)
            .where(OidcLoginTransaction.expires_at <= now)
            .order_by(OidcLoginTransaction.expires_at)
            .limit(100)
        )
        rate_keys = (
            select(AuthRateLimitWindow.key_digest)
            .where(AuthRateLimitWindow.expires_at <= now)
            .order_by(AuthRateLimitWindow.expires_at)
            .limit(100)
        )
        with self.sessions.begin() as session:
            session.execute(delete(AppSession).where(AppSession.id.in_(session_ids)))
            session.execute(
                delete(OidcLoginTransaction).where(OidcLoginTransaction.id.in_(transaction_ids))
            )
            session.execute(
                delete(AuthRateLimitWindow).where(AuthRateLimitWindow.key_digest.in_(rate_keys))
            )


def safe_return_path(value: str) -> str:
    from urllib.parse import unquote, urlsplit

    decoded = unquote(value)
    parsed = urlsplit(decoded)
    if (
        len(value) > 2048
        or not decoded.startswith("/")
        or decoded.startswith("//")
        or "\\" in decoded
        or parsed.scheme
        or parsed.netloc
        or any(ord(char) < 32 or ord(char) == 127 for char in decoded)
    ):
        raise ValueError("invalid return path")
    return value
