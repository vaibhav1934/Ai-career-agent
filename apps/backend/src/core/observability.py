"""Allowlist-only JSON logging and per-request correlation IDs.

Log lines never contain request paths, query strings, headers, bodies, tracebacks or exception
messages. Call-site arguments are not rendered for application loggers.
"""

import json
import logging
import re
import sys
import time
import uuid
from collections.abc import Iterable
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_APP_PACKAGES = frozenset(
    {
        "__main__",
        "candidate_profile",
        "core",
        "identity",
        "job_catalog",
        "job_matches",
        "job_matching",
        "main",
        "resume_generation",
    }
)
_METHODS = frozenset({"DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT"})
_STATUS_ERROR_CODES = {
    401: "unauthenticated",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "body_too_large",
    422: "validation_error",
    429: "rate_limited",
    499: "client_disconnected",
    500: "internal_error",
    503: "unavailable",
}
_UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_request_logger = logging.getLogger("core.request")
# Only these Uvicorn messages are rendered: their arguments are process IDs, the server's own
# bind address and task counts. Everything else can carry request URLs, headers or tracebacks.
_UVICORN_LIFECYCLE = frozenset(
    {
        "Started server process [%d]",
        "Finished server process [%d]",
        "Waiting for application startup.",
        "Application startup complete.",
        "Application startup failed. Exiting.",
        "Waiting for application shutdown.",
        "Application shutdown complete.",
        "Application shutdown failed. Exiting.",
        "Uvicorn running on %s://%s:%d (Press CTRL+C to quit)",
        "Uvicorn running on %s://[%s]:%d (Press CTRL+C to quit)",
        "Shutting down",
        "Waiting for connections to close. (CTRL+C to force quit)",
        "Waiting for background tasks to complete. (CTRL+C to force quit)",
        "Cancel %s running task(s), timeout graceful shutdown exceeded",
    }
)


@dataclass(slots=True)
class _RequestContext:
    request_id: str
    error_code: str | None = None
    exc_class: str | None = None


_context: ContextVar[_RequestContext | None] = ContextVar("request_context", default=None)


def record_error(code: str | None = None, error: BaseException | None = None) -> None:
    """Attach a safe error code and exception class to the current request's log line."""
    context = _context.get()
    if context is None:
        return
    if code is not None:
        context.error_code = code
    if error is not None:
        context.exc_class = type(error).__name__


def _uvicorn_fields(record: logging.LogRecord) -> dict[str, object]:
    template = record.msg if isinstance(record.msg, str) else ""
    if template in _UVICORN_LIFECYCLE:
        return {"event": record.getMessage()}
    fields: dict[str, object] = {"event": "library_log"}
    if template.startswith("Error loading ASGI app"):
        fields["event"] = "Error loading ASGI app."
    # Bind failures pass the exception itself as the message.
    candidates = [record.msg, *(record.args if isinstance(record.args, tuple) else ())]
    if record.exc_info:
        candidates.append(record.exc_info[1])
    error = next((item for item in candidates if isinstance(item, BaseException)), None)
    if error is not None:
        fields["exc_class"] = type(error).__name__
        if isinstance(error, OSError) and error.errno is not None:
            fields["errno"] = error.errno
    return fields


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname,
        }
        if record.name == _request_logger.name:
            entry["event"] = "http_request"
            entry.update(getattr(record, "http", {}))
            return json.dumps(entry)

        package = record.name.partition(".")[0]
        if package in _APP_PACKAGES:
            entry["event"] = str(record.msg)
        elif record.name == "uvicorn.error":
            entry.update(_uvicorn_fields(record))
        else:
            entry["event"] = "library_log"
        entry["logger"] = record.name
        context = _context.get()
        if context is not None:
            entry["request_id"] = context.request_id
        exc_class = getattr(record, "exc_class", None)
        if exc_class is None and record.exc_info and record.exc_info[0] is not None:
            exc_class = record.exc_info[0].__name__
        if exc_class is not None:
            entry["exc_class"] = exc_class
        return json.dumps(entry)


def _accepts(record: logging.LogRecord) -> bool:
    package = record.name.partition(".")[0]
    return package in _APP_PACKAGES or package == "uvicorn" or record.levelno >= logging.WARNING


class _StderrJsonHandler(logging.Handler):
    # Resolves sys.stderr per record so redirected or captured streams are honoured.
    def __init__(self) -> None:
        super().__init__()
        self.setFormatter(JsonFormatter())
        self.addFilter(_accepts)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            sys.stderr.write(self.format(record) + "\n")
            sys.stderr.flush()
        except Exception:  # noqa: BLE001 - logging must never break the caller
            self.handleError(record)

    def handleError(self, record: logging.LogRecord) -> None:
        # The default handler prints the message and arguments, which may be sensitive.
        sys.stderr.write('{"level": "ERROR", "event": "log_formatting_failed"}\n')


def configure_logging() -> None:
    root = logging.getLogger()
    if not any(isinstance(handler, _StderrJsonHandler) for handler in root.handlers):
        for handler in [h for h in root.handlers if type(h) is logging.StreamHandler]:
            root.removeHandler(handler)
        root.addHandler(_StderrJsonHandler())
    root.setLevel(logging.INFO)
    # Route warnings through the formatter, which drops their message text.
    logging.captureWarnings(True)
    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True
    # Uvicorn access lines contain raw paths and query strings.
    access = logging.getLogger("uvicorn.access")
    access.handlers.clear()
    access.disabled = True


def _request_id(headers: Iterable[tuple[bytes, bytes]]) -> str:
    values = [value for name, value in headers if name.lower() == b"x-request-id"]
    if len(values) == 1:
        candidate = values[0].decode("latin-1")
        if _UUID.fullmatch(candidate):
            return candidate.lower()
    return str(uuid.uuid4())


def _route_template(scope: Scope) -> str:
    # FastAPI keeps the full prefixed template here; scope["route"].path omits router prefixes.
    effective = scope.get("fastapi", {}).get("effective_route_context")
    path = getattr(effective, "path", None) or getattr(scope.get("route"), "path", None)
    return path if isinstance(path, str) else "unmatched"


def _log_request(
    scope: Scope, context: _RequestContext, status: int | None, elapsed: float
) -> None:
    status_code = 499 if status is None else status
    fields: dict[str, object] = {
        "request_id": context.request_id,
        "method": scope["method"] if scope["method"] in _METHODS else "OTHER",
        "route": _route_template(scope),
        "status_code": status_code,
        "duration_ms": round(elapsed * 1000, 2),
    }
    if context.error_code is not None or status_code >= 400:
        fields["error_code"] = context.error_code or _STATUS_ERROR_CODES.get(
            status_code, "client_error" if status_code < 500 else "server_error"
        )
    if context.exc_class is not None:
        fields["exc_class"] = context.exc_class
    level = logging.ERROR if status_code >= 500 else logging.INFO
    _request_logger.log(level, "http_request", extra={"http": fields})


class RequestContextMiddleware:
    """Outermost middleware: assign a request ID, echo it and log one line per request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        context = _RequestContext(request_id=_request_id(scope["headers"]))
        token = _context.set(context)
        started = time.perf_counter()
        status: int | None = None

        async def send_with_request_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["x-request-id"] = context.request_id
            await send(message)

        try:
            try:
                await self.app(scope, receive, send_with_request_id)
            except Exception as error:
                record_error("internal_error", error)
                if status is not None:
                    raise
                response = JSONResponse(
                    status_code=500,
                    content={"detail": "Internal server error"},
                    headers={"Cache-Control": "no-store"},
                )
                await response(scope, receive, send_with_request_id)
        finally:
            try:
                _log_request(scope, context, status, time.perf_counter() - started)
            finally:
                _context.reset(token)
