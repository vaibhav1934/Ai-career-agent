import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from candidate_profile.routes import router as profile_router
from core.config import get_settings
from core.database import (
    READINESS_TIMEOUT_SECONDS,
    create_database_engine,
    dispose_database_engine,
    readiness_deadline,
    session_factory,
)
from core.ownership import OwnedResourceNotFound
from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from identity.routes import IdentityRoutes
from job_catalog.routes import router as catalog_router
from job_matches.body_limit import MatchBodyLimitMiddleware
from job_matches.invalidation import MatchRunInvalidator
from job_matches.routes import router as match_router
from pydantic import BaseModel, Field
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.base import RequestResponseEndpoint

logger = logging.getLogger(__name__)
settings = get_settings()
engine = create_database_engine(settings)
sessions = session_factory(engine)
logging.getLogger("authlib").setLevel(logging.WARNING)


class AuthAccessLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        return "/api/v1/auth/oidc" not in message and "/api/v1/job-matches" not in message


logging.getLogger("uvicorn.access").addFilter(AuthAccessLogFilter())
identity_routes = IdentityRoutes(settings, sessions)


class HealthOkResponse(BaseModel):
    """Successful health response."""

    status: Literal["ok"] = Field(description="The service is healthy for this check.")


class HealthUnavailableResponse(BaseModel):
    """Generic readiness failure response."""

    status: Literal["unavailable"] = Field(
        description="The service is not ready; internal failure details are not exposed."
    )


class ReadinessCheck:
    def __init__(self, database_engine: Engine) -> None:
        self.engine = database_engine
        self.pending: asyncio.Future[None] | None = None

    def _query(self) -> None:
        with readiness_deadline(), self.engine.connect() as connection:
            connection.exec_driver_sql(
                "SELECT set_config('statement_timeout', "
                "CASE WHEN setting::integer = 0 THEN '3000' "
                "ELSE LEAST(setting::integer, 3000)::text END, true) "
                "FROM pg_settings WHERE name = 'statement_timeout'"
            )
            connection.exec_driver_sql("SELECT 1")

    @staticmethod
    def _observe_result(future: asyncio.Future[None]) -> None:
        if not future.cancelled():
            error = future.exception()
            if error is not None and not isinstance(error, SQLAlchemyError):
                logger.error("Unexpected readiness check error: %s", type(error).__name__)

    def get(self) -> asyncio.Future[None]:
        # Requests on this event loop share the same in-flight database operation.
        if self.pending is None or self.pending.done():
            self.pending = asyncio.get_running_loop().run_in_executor(None, self._query)
            self.pending.add_done_callback(self._observe_result)
        return self.pending


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.readiness_check = ReadinessCheck(engine)
    try:
        yield
    finally:
        dispose_database_engine(engine)


app = FastAPI(
    title="AI Career Agent API",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)


def is_profile_or_jobs(path: str) -> bool:
    return any(
        path == prefix or path.startswith(prefix + "/")
        for prefix in (
            "/api/v1/profile",
            "/api/v1/jobs",
            "/api/v1/job-matches",
        )
    )


@app.exception_handler(OwnedResourceNotFound)
async def owned_resource_not_found(
    _request: Request,
    _error: Exception,
) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={"detail": "Not found"},
        headers={"Cache-Control": "no-store"},
    )


@app.exception_handler(RequestValidationError)
async def profile_validation_error(request: Request, error: RequestValidationError) -> Response:
    if is_profile_or_jobs(request.url.path):
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid request"},
            headers={"Cache-Control": "no-store"},
        )
    return await request_validation_exception_handler(request, error)


@app.middleware("http")
async def profile_database_errors(request: Request, call_next: RequestResponseEndpoint) -> Response:
    is_profile = request.url.path == "/api/v1/profile" or request.url.path.startswith(
        "/api/v1/profile/"
    )
    is_jobs = request.url.path == "/api/v1/jobs" or request.url.path.startswith("/api/v1/jobs/")
    is_matches = request.url.path == "/api/v1/job-matches" or request.url.path.startswith(
        "/api/v1/job-matches/"
    )
    try:
        return await call_next(request)
    except SQLAlchemyError as error:
        if not (is_profile or is_jobs or is_matches):
            raise
        logger.warning("API database operation failed: %s", type(error).__name__)
        detail = (
            "Profile unavailable"
            if is_profile
            else "Match unavailable"
            if is_matches
            else "Catalog unavailable"
        )
        return JSONResponse(status_code=503, content={"detail": detail})


@app.middleware("http")
async def private_api_errors(request: Request, call_next: RequestResponseEndpoint) -> Response:
    try:
        return await call_next(request)
    except Exception as error:
        if not request.url.path.startswith("/api/v1/"):
            raise
        logger.error("Unhandled private API error: %s", type(error).__name__)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
            headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
        )


app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(settings.web_origin).rstrip("/")],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["content-type", "x-csrf-token"],
)


@app.middleware("http")
async def profile_privacy_headers(request: Request, call_next: RequestResponseEndpoint) -> Response:
    response = await call_next(request)
    if is_profile_or_jobs(request.url.path):
        response.headers["Cache-Control"] = "no-store"
    return response


app.add_middleware(MatchBodyLimitMiddleware)


app.state.identity_routes = identity_routes
app.state.profile_sessions = sessions
app.state.match_invalidator = MatchRunInvalidator()
app.state.catalog_sessions = sessions
app.include_router(identity_routes.router, prefix="/api/v1/auth")
app.include_router(profile_router, prefix="/api/v1/profile")
app.include_router(catalog_router, prefix="/api/v1/jobs")
app.include_router(match_router, prefix="/api/v1/job-matches")


@app.get("/health/live", response_model=HealthOkResponse)
def health_live() -> HealthOkResponse:
    return HealthOkResponse(status="ok")


@app.get(
    "/health/ready",
    response_model=HealthOkResponse,
    responses={
        503: {
            "model": HealthUnavailableResponse,
            "description": "PostgreSQL readiness check failed or exceeded its deadline.",
        }
    },
)
async def health_ready(request: Request) -> JSONResponse:
    try:
        readiness_check: ReadinessCheck = request.app.state.readiness_check
        await asyncio.wait_for(
            asyncio.shield(readiness_check.get()), timeout=READINESS_TIMEOUT_SECONDS
        )
        return JSONResponse(status_code=200, content={"status": "ok"})
    except (SQLAlchemyError, TimeoutError):
        return JSONResponse(status_code=503, content={"status": "unavailable"})
    except Exception as error:  # noqa: BLE001 - prevent exception details reaching HTTP or logs
        logger.error("Unexpected readiness request error: %s", type(error).__name__)
        return JSONResponse(status_code=503, content={"status": "unavailable"})
