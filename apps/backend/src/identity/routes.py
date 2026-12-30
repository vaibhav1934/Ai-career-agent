import hmac
import logging
import re
import secrets
from datetime import UTC, datetime
from typing import Annotated, Literal
from urllib.parse import parse_qs, urlsplit

import httpx2
from authlib.integrations.base_client import OAuthError
from authlib.integrations.starlette_client import OAuth
from core.config import Settings
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import AnyHttpUrl, BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from starlette.responses import RedirectResponse

from identity.service import (
    OIDC_BINDING_COOKIE,
    OIDC_TRANSACTION_SECONDS,
    SESSION_COOKIE,
    DisabledAccount,
    IdentityStore,
    InvalidOidcTransaction,
    RateLimitExceeded,
    SessionContext,
    VerifiedPrincipal,
    safe_return_path,
)

logger = logging.getLogger(__name__)
_BINDING_PATTERN = re.compile(r"^[A-Za-z0-9_-]{43}$")


class AuthErrorResponse(BaseModel):
    detail: Literal[
        "Authentication required",
        "Authentication unavailable",
        "Email verification required",
        "Invalid request",
    ]


class CurrentUserResponse(BaseModel):
    id: str
    email: str
    email_verified: bool
    status: Literal["active"]
    csrf_token: str = Field(min_length=64, max_length=64)


class CsrfResponse(BaseModel):
    token: str = Field(min_length=64, max_length=64)


class IdentityRoutes:
    def __init__(self, settings: Settings, sessions: sessionmaker[Session]) -> None:
        self.settings = settings
        self.store = IdentityStore(settings, sessions)
        self.oauth = OAuth()
        self.oauth.register(
            name="keycloak",
            client_id=settings.oidc_client_id,
            issuer=str(settings.oidc_issuer_url),
            server_metadata_url=str(settings.oidc_discovery_url),
            client_kwargs={
                "scope": "openid email",
                "code_challenge_method": "S256",
                "timeout": 3.0,
            },
        )
        self.client = self.oauth.create_client("keycloak")
        self.router = APIRouter()
        self._register_routes()

    @staticmethod
    def _peer(request: Request) -> str:
        return request.client.host if request.client is not None else "unknown"

    def _set_cookie(self, response: Response, name: str, value: str, max_age: int) -> None:
        response.set_cookie(
            name,
            value,
            max_age=max_age,
            httponly=True,
            secure=self.settings.secure_cookies,
            samesite="lax",
            path="/api/v1/auth/oidc" if name == OIDC_BINDING_COOKIE else "/",
        )

    def _clear_cookie(self, response: Response, name: str) -> None:
        response.delete_cookie(
            name,
            path="/api/v1/auth/oidc" if name == OIDC_BINDING_COOKIE else "/",
            httponly=True,
            secure=self.settings.secure_cookies,
            samesite="lax",
        )

    @staticmethod
    def _no_store(response: Response) -> None:
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"

    def _browser_error(
        self,
        code: Literal["invalid", "unavailable", "rate_limited"],
        *,
        clear_binding: bool = False,
        retry_after: int | None = None,
    ) -> RedirectResponse:
        result = RedirectResponse(
            f"{str(self.settings.web_origin).rstrip('/')}/?auth_error={code}",
            status_code=302,
        )
        self._no_store(result)
        if clear_binding:
            self._clear_cookie(result, OIDC_BINDING_COOKIE)
        if retry_after is not None:
            result.headers["Retry-After"] = str(retry_after)
        return result

    def _unavailable(self) -> RedirectResponse:
        return self._browser_error("unavailable")

    def _invalid(self) -> RedirectResponse:
        return self._browser_error("invalid", clear_binding=True)

    def _record_rate_limit(self, request: Request, scope: str, maximum: int) -> None:
        self.store.enforce_rate_limit(scope, self._peer(request), maximum)

    def _session_context(self, request: Request, response: Response) -> SessionContext:
        token = request.cookies.get(SESSION_COOKIE)
        if token is None:
            raise HTTPException(
                status_code=401,
                detail="Authentication required",
                headers={"Cache-Control": "no-store"},
            )
        try:
            context = self.store.load_session(token)
        except SQLAlchemyError as error:
            logger.warning("Authentication database operation failed: %s", type(error).__name__)
            raise HTTPException(
                status_code=503,
                detail="Authentication unavailable",
                headers={"Cache-Control": "no-store"},
            ) from error
        if context is None:
            self._clear_cookie(response, SESSION_COOKIE)
            raise HTTPException(
                status_code=401,
                detail="Authentication required",
                headers={
                    "Cache-Control": "no-store",
                    "Set-Cookie": response.headers["set-cookie"],
                },
            )
        now = datetime.now(UTC)
        remaining = min(
            (context.idle_expires_at - now).total_seconds(),
            (context.absolute_expires_at - now).total_seconds(),
        )
        self._set_cookie(response, SESSION_COOKIE, token, max(1, int(remaining)))
        self._no_store(response)
        return context

    def _register_routes(self) -> None:
        @self.router.get(
            "/oidc/start",
            status_code=302,
            response_class=RedirectResponse,
            responses={
                302: {
                    "description": (
                        "Redirect to the identity provider, or to the configured web origin with "
                        "auth_error=invalid, unavailable, or rate_limited."
                    ),
                    "headers": {
                        "Location": {"schema": {"type": "string"}},
                        "Retry-After": {"schema": {"type": "integer"}},
                    },
                },
            },
        )
        async def oidc_start(
            request: Request,
            mode: Annotated[str, Query(description="Use login or register.")] = "",
            next_path: Annotated[str, Query(alias="next")] = "/",
        ) -> Response:
            try:
                if mode not in ("login", "register"):
                    return self._invalid()
                return_path = safe_return_path(next_path)
                self._record_rate_limit(request, "oidc-start", 10)
            except ValueError:
                return self._invalid()
            except RateLimitExceeded as error:
                return self._browser_error("rate_limited", retry_after=error.retry_after)
            except SQLAlchemyError as error:
                logger.warning("Authentication database operation failed: %s", type(error).__name__)
                return self._unavailable()

            try:
                self.store.cleanup_expired()
            except SQLAlchemyError as error:
                logger.warning("Authentication database operation failed: %s", type(error).__name__)
                return self._unavailable()
            existing_binding = request.cookies.get(OIDC_BINDING_COOKIE, "")
            binding = (
                existing_binding
                if _BINDING_PATTERN.fullmatch(existing_binding)
                else secrets.token_urlsafe(32)
            )
            request.scope["session"] = {}
            try:
                extra: dict[str, str] = {}
                if mode == "register":
                    metadata = await self.client.load_server_metadata()
                    if "create" in metadata.get("prompt_values_supported", []):
                        extra["prompt"] = "create"
                redirect = await self.client.authorize_redirect(
                    request,
                    str(self.settings.oidc_redirect_uri),
                    **extra,
                )
                authorization = parse_qs(urlsplit(redirect.headers["location"]).query)
                state = authorization.get("state", [None])[0]
                session_data = request.scope["session"]
                if not state or len(session_data) != 1:
                    return self._invalid()
                self.store.record_transaction(
                    state,
                    binding,
                    self.store.encrypt_transaction(session_data),
                    return_path,
                )
            except RateLimitExceeded as error:
                return self._browser_error("rate_limited", retry_after=error.retry_after)
            except (httpx2.HTTPError, TimeoutError):
                return self._unavailable()
            except OAuthError:
                return self._invalid()
            except SQLAlchemyError as error:
                logger.warning("Authentication database operation failed: %s", type(error).__name__)
                return self._unavailable()

            self._set_cookie(
                redirect,
                OIDC_BINDING_COOKIE,
                binding,
                OIDC_TRANSACTION_SECONDS,
            )
            self._no_store(redirect)
            return redirect

        @self.router.get(
            "/oidc/callback",
            status_code=302,
            response_class=RedirectResponse,
            responses={
                302: {
                    "description": (
                        "Return to the application after authentication, or to the configured web "
                        "origin with auth_error=invalid, unavailable, or rate_limited."
                    ),
                    "headers": {
                        "Location": {"schema": {"type": "string"}},
                        "Retry-After": {"schema": {"type": "integer"}},
                    },
                },
            },
        )
        async def oidc_callback(request: Request) -> Response:
            try:
                self._record_rate_limit(request, "oidc-callback", 20)
            except RateLimitExceeded as error:
                return self._browser_error(
                    "rate_limited", clear_binding=True, retry_after=error.retry_after
                )
            except SQLAlchemyError as error:
                logger.warning("Authentication database operation failed: %s", type(error).__name__)
                return self._unavailable()

            state = request.query_params.get("state", "")
            binding = request.cookies.get(OIDC_BINDING_COOKIE, "")
            if (
                request.query_params.get("error")
                or not state
                or not _BINDING_PATTERN.fullmatch(binding)
            ):
                return self._invalid()
            try:
                self.store.cleanup_expired()
                authlib_session, return_path = self.store.consume_transaction(state, binding)
                request.scope["session"] = authlib_session
                token = await self.client.authorize_access_token(
                    request,
                    claims_options={
                        "iss": {
                            "essential": True,
                            "value": str(self.settings.oidc_issuer_url),
                        }
                    },
                    leeway=30,
                )
                userinfo = token.get("userinfo")
                issuer = userinfo.get("iss") if userinfo else None
                subject = userinfo.get("sub") if userinfo else None
                email = userinfo.get("email") if userinfo else None
                verified = userinfo.get("email_verified") if userinfo else None
                if (
                    issuer != str(self.settings.oidc_issuer_url)
                    or not isinstance(subject, str)
                    or not subject
                    or len(subject) > 512
                    or not isinstance(email, str)
                    or not email
                    or len(email) > 320
                    or any(ord(char) < 32 or ord(char) == 127 for char in email)
                    or not isinstance(verified, bool)
                ):
                    return self._invalid()
                return_path = safe_return_path(return_path)
                previous = request.cookies.get(SESSION_COOKIE)
                (
                    _user,
                    session_token,
                    _csrf_token,
                    _session_id,
                    idle_expiry,
                    _absolute_expiry,
                ) = self.store.authenticate_identity(
                    issuer,
                    subject,
                    email,
                    verified,
                    previous,
                )
                destination = str(self.settings.web_origin).rstrip("/") + return_path
                response = RedirectResponse(destination, status_code=302)
                self._set_cookie(
                    response,
                    SESSION_COOKIE,
                    session_token,
                    max(1, int((idle_expiry - datetime.now(UTC)).total_seconds())),
                )
                self._clear_cookie(response, OIDC_BINDING_COOKIE)
                self._no_store(response)
                return response
            except (InvalidOidcTransaction, OAuthError, ValueError):
                return self._invalid()
            except DisabledAccount:
                return self._invalid()
            except (httpx2.HTTPError, TimeoutError):
                return self._unavailable()
            except SQLAlchemyError as error:
                logger.warning("Authentication database operation failed: %s", type(error).__name__)
                return self._unavailable()

        @self.router.get(
            "/me",
            response_model=CurrentUserResponse,
            responses={
                401: {"model": AuthErrorResponse},
                503: {"model": AuthErrorResponse},
            },
        )
        def current_user(
            context: Annotated[SessionContext, Depends(require_session)],
        ) -> CurrentUserResponse:
            return CurrentUserResponse(
                id=str(context.user.id),
                email=context.user.email,
                email_verified=context.user.email_verified,
                status="active",
                csrf_token=context.csrf_token,
            )

        @self.router.get(
            "/csrf",
            response_model=CsrfResponse,
            responses={
                401: {"model": AuthErrorResponse},
                403: {"model": AuthErrorResponse},
                503: {"model": AuthErrorResponse},
            },
        )
        def csrf(
            context: Annotated[SessionContext, Depends(require_verified_session)],
        ) -> CsrfResponse:
            return CsrfResponse(token=context.csrf_token)

        @self.router.post(
            "/logout",
            status_code=204,
            responses={
                401: {"model": AuthErrorResponse},
                403: {"model": AuthErrorResponse},
                503: {"model": AuthErrorResponse},
            },
        )
        def logout(
            request: Request,
            context: Annotated[SessionContext, Depends(require_session)],
        ) -> Response:
            require_csrf_and_origin_for_session(request, context, self.settings.web_origin)
            try:
                self.store.revoke_session(context.session_token)
            except SQLAlchemyError as error:
                logger.warning("Authentication database operation failed: %s", type(error).__name__)
                raise HTTPException(
                    status_code=503,
                    detail="Authentication unavailable",
                ) from error
            result = Response(status_code=204)
            self._clear_cookie(result, SESSION_COOKIE)
            self._no_store(result)
            return result


def require_session(request: Request, response: Response) -> SessionContext:
    routes: IdentityRoutes = request.app.state.identity_routes
    return routes._session_context(request, response)


def require_verified_session(
    context: Annotated[SessionContext, Depends(require_session)],
) -> SessionContext:
    if not context.user.email_verified:
        raise HTTPException(
            status_code=403,
            detail="Email verification required",
            headers={"Cache-Control": "no-store"},
        )
    return context


def require_verified_principal(
    context: Annotated[SessionContext, Depends(require_verified_session)],
) -> VerifiedPrincipal:
    return VerifiedPrincipal(user_id=context.user.id)


def require_csrf_and_origin(
    request: Request,
    context: Annotated[SessionContext, Depends(require_verified_session)],
) -> VerifiedPrincipal:
    routes: IdentityRoutes = request.app.state.identity_routes
    require_csrf_and_origin_for_session(request, context, routes.settings.web_origin)
    return VerifiedPrincipal(user_id=context.user.id)


def require_csrf_and_origin_for_session(
    request: Request,
    context: SessionContext,
    web_origin: AnyHttpUrl,
) -> None:
    origin = request.headers.get("origin")
    csrf_value = request.headers.get("x-csrf-token", "")
    expected_origin = str(web_origin).rstrip("/")
    if origin != expected_origin or not hmac.compare_digest(
        csrf_value.encode("utf-8"), context.csrf_token.encode("utf-8")
    ):
        raise HTTPException(status_code=403, detail="Invalid request")


def create_identity_router(settings: Settings, sessions: sessionmaker[Session]) -> APIRouter:
    return IdentityRoutes(settings, sessions).router
