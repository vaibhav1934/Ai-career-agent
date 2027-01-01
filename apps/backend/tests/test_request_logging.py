import asyncio
import json
import logging
import os
import socket
import subprocess
import sys
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import main
import pytest
from core.config import Settings
from identity.routes import require_verified_principal
from identity.service import SESSION_COOKIE, VerifiedPrincipal
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError, SQLAlchemyError

_ORIGIN = "http://localhost:3000"
_CANARY = "canary-7f3a9c"
_SRC = Path(__file__).resolve().parents[1] / "src"


def _send(method: str, path: str, **kwargs: Any) -> httpx.Response:
    async def run() -> httpx.Response:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=main.app), base_url="http://localhost"
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(run())


def _events(capsys: pytest.CaptureFixture[str]) -> tuple[list[dict[str, Any]], str]:
    captured = capsys.readouterr()
    output = captured.out + captured.err
    return [json.loads(line) for line in output.splitlines() if line.startswith("{")], output


def _request_lines(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [event for event in events if event.get("event") == "http_request"]


def _is_uuid(value: str | None) -> bool:
    return value is not None and str(uuid.UUID(value)) == value


class _Ready:
    def __init__(self, error: Exception | None = None, advance: list[float] | None = None) -> None:
        self.error = error
        self.clock = advance

    def get(self) -> "asyncio.Future[None]":
        if self.clock is not None:
            self.clock[0] += 0.0125
        future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        if self.error is None:
            future.set_result(None)
        else:
            future.set_exception(self.error)
        return future


def _raise(error: Exception) -> Any:
    def fail(*_args: object, **_kwargs: object) -> None:
        raise error

    return fail


def _database_error() -> OperationalError:
    return OperationalError(
        "SELECT :value", {"value": f"{_CANARY}-sql-value"}, Exception(f"{_CANARY}-driver-message")
    )


@pytest.fixture
def verified_principal(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setitem(
        main.app.dependency_overrides,
        require_verified_principal,
        lambda: VerifiedPrincipal(user_id=uuid.uuid4()),
    )
    yield


def _scenario(name: str, monkeypatch: pytest.MonkeyPatch) -> tuple[str, str, dict[str, Any], int]:
    cookie = {"cookie": f"{SESSION_COOKIE}=synthetic"}
    store = main.app.state.identity_routes.store
    if name == "ok":
        return "GET", "/health/live", {}, 200
    if name == "anonymous":
        return "GET", "/api/v1/auth/me", {}, 401
    if name == "not-found":
        return "GET", "/api/v1/nowhere", {}, 404
    if name == "method-not-allowed":
        return "DELETE", "/health/live", {}, 405
    if name == "preflight":
        headers = {"origin": _ORIGIN, "access-control-request-method": "POST"}
        return "OPTIONS", "/api/v1/job-matches", {"headers": headers}, 200
    if name == "too-large":
        return "POST", "/api/v1/job-matches", {"content": b"x" * 5000}, 413
    if name == "validation":
        return "GET", "/api/v1/jobs/not-a-uuid", {}, 422
    if name == "readiness":
        monkeypatch.setattr(
            main.app.state, "readiness_check", _Ready(SQLAlchemyError()), raising=False
        )
        return "GET", "/health/ready", {}, 503
    if name == "database":
        monkeypatch.setattr(store, "load_session", _raise(_database_error()))
        return "GET", "/api/v1/auth/me", {"headers": cookie}, 503
    monkeypatch.setattr(store, "load_session", _raise(RuntimeError(f"{_CANARY}-internal")))
    return "GET", "/api/v1/auth/me", {"headers": cookie}, 500


_SCENARIOS = [
    "ok",
    "anonymous",
    "not-found",
    "method-not-allowed",
    "preflight",
    "too-large",
    "validation",
    "readiness",
    "database",
    "internal",
]


@pytest.mark.parametrize("name", _SCENARIOS)
def test_every_response_echoes_the_logged_request_id(
    name: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    verified_principal: None,
) -> None:
    method, path, kwargs, status = _scenario(name, monkeypatch)
    capsys.readouterr()
    response = _send(method, path, **kwargs)
    events, _ = _events(capsys)

    assert response.status_code == status
    request_id = response.headers.get("x-request-id")
    assert _is_uuid(request_id)
    (line,) = _request_lines(events)
    assert line["request_id"] == request_id
    assert line["status_code"] == status


@pytest.mark.parametrize(
    ("name", "error_code", "exc_class"),
    [
        ("anonymous", "unauthenticated", None),
        ("too-large", "body_too_large", None),
        ("validation", "validation_error", None),
        ("readiness", "db_unavailable", "SQLAlchemyError"),
        ("database", "db_unavailable", "OperationalError"),
        ("internal", "internal_error", "RuntimeError"),
    ],
)
def test_error_lines_carry_safe_codes_without_duplicate_records(
    name: str,
    error_code: str,
    exc_class: str | None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    verified_principal: None,
) -> None:
    method, path, kwargs, status = _scenario(name, monkeypatch)
    capsys.readouterr()
    _send(method, path, **kwargs)
    events, _ = _events(capsys)

    (line,) = _request_lines(events)
    assert line["error_code"] == error_code
    assert line.get("exc_class") == exc_class
    assert line["level"] == ("ERROR" if status >= 500 else "INFO")
    assert [event for event in events if event.get("request_id") == line["request_id"]] == [line]


def test_valid_client_request_id_is_kept(capsys: pytest.CaptureFixture[str]) -> None:
    supplied = str(uuid.uuid4())
    capsys.readouterr()
    lower = _send("GET", "/health/live", headers={"X-Request-Id": supplied})
    upper = _send("GET", "/health/live", headers={"x-request-id": supplied.upper()})
    events, _ = _events(capsys)

    assert lower.headers["x-request-id"] == upper.headers["x-request-id"] == supplied
    assert [line["request_id"] for line in _request_lines(events)] == [supplied, supplied]


@pytest.mark.parametrize(
    "supplied",
    [
        "not-a-uuid",
        "A" * 43,
        "person@example.test",
        "a" * 300,
        uuid.uuid4().hex,
        "{" + str(uuid.uuid4()) + "}",
        "urn:uuid:" + str(uuid.uuid4()),
    ],
)
def test_untrusted_client_request_id_is_replaced(
    supplied: str, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    response = _send("GET", "/health/live", headers={"x-request-id": supplied})
    events, output = _events(capsys)

    assert _is_uuid(response.headers.get("x-request-id"))
    assert response.headers["x-request-id"] != supplied
    assert len(_request_lines(events)) == 1
    assert supplied not in output


def test_repeated_request_id_headers_are_replaced() -> None:
    first, second = str(uuid.uuid4()), str(uuid.uuid4())
    response = _send(
        "GET", "/health/live", headers=[("x-request-id", first), ("x-request-id", second)]
    )
    assert response.headers.get("x-request-id") not in (None, first, second)


def test_request_context_is_reset_after_each_request(
    capsys: pytest.CaptureFixture[str],
) -> None:
    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=main.app), base_url="http://localhost"
        ) as client:
            await client.get("/health/live")
        logging.getLogger("job_catalog.service").warning("Synthetic event after request")

    capsys.readouterr()
    asyncio.run(run())
    events, _ = _events(capsys)

    (later,) = [event for event in events if event["event"] == "Synthetic event after request"]
    assert "request_id" not in later


def test_request_line_has_only_allowed_fields_and_duration(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    clock = [100.0]
    monkeypatch.setattr(time, "perf_counter", lambda: clock[0])
    monkeypatch.setattr(main.app.state, "readiness_check", _Ready(advance=clock), raising=False)
    capsys.readouterr()
    _send("GET", "/health/ready")
    events, _ = _events(capsys)

    (line,) = _request_lines(events)
    assert set(line) == {
        "timestamp",
        "level",
        "event",
        "request_id",
        "method",
        "route",
        "status_code",
        "duration_ms",
    }
    assert datetime.fromisoformat(line["timestamp"]).utcoffset() is not None
    assert (line["level"], line["method"], line["route"]) == ("INFO", "GET", "/health/ready")
    assert line["duration_ms"] == 12.5


@pytest.mark.parametrize(
    ("path", "route"),
    [
        ("/api/v1/profile/facts/{id}", "/api/v1/profile/facts/{fact_id}"),
        ("/api/v1/jobs/{id}", "/api/v1/jobs/{job_id}"),
        ("/api/v1/job-matches/{id}/jobs", "/api/v1/job-matches/{run_id}/jobs"),
        ("/api/v1/unknown/{id}", "unmatched"),
    ],
)
def test_route_is_the_template_never_the_path(
    path: str, route: str, capsys: pytest.CaptureFixture[str]
) -> None:
    identifier = str(uuid.uuid4())
    capsys.readouterr()
    _send("GET", path.format(id=identifier) + f"?note={_CANARY}")
    events, output = _events(capsys)

    (line,) = _request_lines(events)
    assert line["route"] == route
    assert identifier not in output and _CANARY not in output


def test_match_requests_are_logged(capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    _send("POST", "/api/v1/job-matches", json={"status": "active"})
    events, _ = _events(capsys)

    (line,) = _request_lines(events)
    assert (line["method"], line["route"]) == ("POST", "/api/v1/job-matches")


def test_planted_secrets_never_reach_logs(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    routes = main.app.state.identity_routes
    monkeypatch.setattr(routes.store, "enforce_rate_limit", lambda *_args: None)
    headers = {
        "cookie": f"{SESSION_COOKIE}={_CANARY}-cookie",
        "x-csrf-token": f"{_CANARY}-csrf",
    }
    capsys.readouterr()

    monkeypatch.setattr(routes.store, "load_session", _raise(_database_error()))
    _send("GET", f"/api/v1/auth/me?email={_CANARY}@example.test", headers=headers)
    monkeypatch.setattr(
        routes.store, "load_session", _raise(RuntimeError(f"{_CANARY}@example.test"))
    )
    _send("GET", "/api/v1/auth/me", headers=headers)
    _send("GET", f"/api/v1/auth/oidc/callback?code={_CANARY}-code&state={_CANARY}-state")
    _send(
        "POST",
        "/api/v1/profile/facts",
        headers=headers,
        json={"label": f"{_CANARY}-fact", "detail": f"{_CANARY}-job-text"},
    )
    logging.getLogger("httpx2").warning("GET https://example.test/?token=%s", _CANARY)
    logging.getLogger("uvicorn.access").info('"GET /%s HTTP/1.1" 200', _CANARY)
    logging.getLogger("uvicorn.error").error(
        "Exception %s", _CANARY, exc_info=RuntimeError(f"{_CANARY}-traceback")
    )
    logging.getLogger("identity.routes").warning("Synthetic %s", f"{_CANARY}-argument")
    events, output = _events(capsys)

    assert len(_request_lines(events)) == 4
    assert {"library_log", "Synthetic %s"} <= {event["event"] for event in events}
    assert _CANARY not in output
    assert "Traceback" not in output


def test_cors_exposes_correlation_headers() -> None:
    response = _send("GET", "/health/live", headers={"origin": _ORIGIN})
    exposed = response.headers.get("access-control-expose-headers", "").lower()
    assert {"x-request-id", "retry-after"} <= {item.strip() for item in exposed.split(",")}

    preflight = _send(
        "OPTIONS",
        "/api/v1/job-matches",
        headers={
            "origin": _ORIGIN,
            "access-control-request-method": "POST",
            "access-control-request-headers": "x-request-id,x-csrf-token",
        },
    )
    assert preflight.status_code == 200
    assert "x-request-id" in preflight.headers["access-control-allow-headers"].lower()


def test_body_limit_response_is_readable_cross_origin() -> None:
    response = _send(
        "POST", "/api/v1/job-matches", headers={"origin": _ORIGIN}, content=b"x" * 5000
    )
    assert response.status_code == 413
    assert response.headers.get("access-control-allow-origin") == _ORIGIN
    assert _is_uuid(response.headers.get("x-request-id"))


def test_python_warnings_are_logged_without_their_message() -> None:
    result = subprocess.run(  # noqa: S603 - fixed interpreter and arguments
        [sys.executable, "-c", f"import main, warnings; warnings.warn('{_CANARY}-warning')"],
        capture_output=True,
        text=True,
        timeout=60,
        env={
            **os.environ,
            "DATABASE_NAME": "logging_pytest",
            "DATABASE_USER": "synthetic",
            "DATABASE_PASSWORD": "synthetic-only",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": str(_SRC),
        },
        check=True,
    )
    output = result.stdout + result.stderr
    assert _CANARY not in output
    events = [json.loads(line) for line in output.splitlines() if line.strip()]
    assert [event["logger"] for event in events] == ["py.warnings"]


def test_configuration_errors_do_not_print_input_values() -> None:
    with pytest.raises(ValidationError) as error:
        Settings.model_validate(
            {
                "database_name": "logging_pytest",
                "database_user": "synthetic",
                "database_password": "synthetic-only",
                "oidc_transaction_encryption_key": f"{_CANARY}-not-a-fernet-key",
                "auth_rate_limit_hmac_key": f"{_CANARY}-short",
            }
        )
    assert "oidc_transaction_encryption_key" in str(error.value)
    assert _CANARY not in str(error.value)


def test_client_disconnect_mid_body_is_not_a_server_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    messages: Iterator[dict[str, Any]] = iter(
        [
            {"type": "http.request", "body": b'{"st', "more_body": True},
            {"type": "http.disconnect"},
        ]
    )

    async def receive() -> dict[str, Any]:
        return next(messages, {"type": "http.disconnect"})

    async def send(_message: object) -> None:
        return None

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/v1/job-matches",
        "raw_path": b"/api/v1/job-matches",
        "query_string": b"",
        "root_path": "",
        "headers": [(b"content-length", b"100")],
        "client": ("127.0.0.1", 1),
        "server": ("localhost", 80),
    }
    capsys.readouterr()
    asyncio.run(main.app(scope, receive, send))
    events, _ = _events(capsys)

    (line,) = _request_lines(events)
    assert (line["level"], line["status_code"]) == ("INFO", 499)
    assert line["error_code"] == "client_disconnected"
    assert [event for event in events if event["level"] == "ERROR"] == []


_SERVER_ENVIRONMENT = {
    "APP_ENV": "test",
    "DATABASE_NAME": "logging_pytest",
    "DATABASE_USER": "synthetic",
    "DATABASE_PASSWORD": "synthetic-only",
    "PYTHONUNBUFFERED": "1",
    "PYTHONDONTWRITEBYTECODE": "1",
}


def _uvicorn_command(port: int, *options: str) -> list[str]:
    return [
        sys.executable,
        "-m",
        "uvicorn",
        "main:app",
        "--app-dir",
        str(_SRC),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        *options,
    ]


def _json_lines(output: str) -> list[dict[str, Any]]:
    lines = [line for line in output.splitlines() if line.strip()]
    events = [json.loads(line) for line in lines if line.startswith("{")]
    assert len(events) == len(lines), output
    return events


@contextmanager
def _live_server(*options: str) -> Iterator[tuple[int, list[str]]]:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = subprocess.Popen(  # noqa: S603 - fixed interpreter and arguments
        _uvicorn_command(port, *options),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env={**os.environ, **_SERVER_ENVIRONMENT},
        text=True,
    )
    output: list[str] = []
    try:
        deadline = time.monotonic() + 20
        while True:
            try:
                httpx.get(f"http://127.0.0.1:{port}/health/live", timeout=1)
                break
            except httpx.TransportError:
                assert time.monotonic() < deadline, "server did not start"
                time.sleep(0.1)
        yield port, output
    finally:
        server.terminate()
        output.append(server.communicate(timeout=10)[0])


def test_uvicorn_server_emits_only_json_without_raw_paths() -> None:
    identifier = str(uuid.uuid4())
    with _live_server() as (port, captured):
        base = f"http://127.0.0.1:{port}"
        httpx.get(f"{base}/api/v1/profile/facts/{identifier}?note={_CANARY}", timeout=5)

    (output,) = captured
    events = _json_lines(output)
    assert identifier not in output and _CANARY not in output
    routes = [line["route"] for line in _request_lines(events)]
    assert routes.count("/api/v1/profile/facts/{fact_id}") == 1
    assert "Application startup complete." in [event["event"] for event in events]


@pytest.mark.parametrize("log_level", ["info", "debug"])
def test_websocket_upgrade_never_logs_the_url_or_headers(log_level: str) -> None:
    identifier = str(uuid.uuid4())
    with (
        _live_server("--log-level", log_level) as (port, captured),
        socket.create_connection(("127.0.0.1", port), timeout=5) as connection,
    ):
        connection.sendall(
            (
                f"GET /api/v1/profile/facts/{identifier}"
                f"?code={_CANARY}&email={_CANARY}@example.test HTTP/1.1\r\n"
                "Host: localhost\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Cookie: {SESSION_COOKIE}={_CANARY}-cookie\r\n"
                "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
                "Sec-WebSocket-Version: 13\r\n\r\n"
            ).encode()
        )
        assert connection.recv(4096).startswith(b"HTTP/1.1 ")

    (output,) = captured
    _json_lines(output)
    assert identifier not in output and _CANARY not in output


def test_busy_port_startup_error_keeps_safe_diagnostics() -> None:
    with socket.socket() as holder:
        holder.bind(("127.0.0.1", 0))
        holder.listen()
        port = holder.getsockname()[1]
        with socket.socket() as second, pytest.raises(OSError) as busy:
            second.bind(("127.0.0.1", port))
        result = subprocess.run(  # noqa: S603 - fixed interpreter and arguments
            _uvicorn_command(port),
            capture_output=True,
            text=True,
            timeout=60,
            env={**os.environ, **_SERVER_ENVIRONMENT},
            check=False,
        )

    assert result.returncode != 0
    output = result.stdout + result.stderr
    (error,) = [event for event in _json_lines(output) if event["level"] == "ERROR"]
    assert error["logger"] == "uvicorn.error"
    assert (error["exc_class"], error["errno"]) == ("OSError", busy.value.errno)
    assert "Traceback" not in output and "bind" not in output


@pytest.mark.parametrize(
    ("message", "event"),
    [
        ("Application startup failed. Exiting.", "Application startup failed. Exiting."),
        ("Application shutdown failed. Exiting.", "Application shutdown failed. Exiting."),
        (f'Error loading ASGI app. Could not import "{_CANARY}".', "Error loading ASGI app."),
        (f"Traceback (most recent call last):\nRuntimeError: {_CANARY}", "library_log"),
        (f'127.0.0.1:1 - "WebSocket /{_CANARY}" 403', "library_log"),
    ],
)
def test_uvicorn_errors_keep_only_fixed_text(
    message: str, event: str, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    logging.getLogger("uvicorn.error").error(message)
    events, output = _events(capsys)

    assert [line["event"] for line in events] == [event]
    assert _CANARY not in output
