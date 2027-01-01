import asyncio
import concurrent.futures
import gc
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from types import TracebackType
from typing import Self, cast

import httpx
import main
import pytest
from core.resolver import resolve_for_readiness
from psycopg import OperationalError as PsycopgOperationalError
from sqlalchemy import Connection, create_engine, event, text
from sqlalchemy.exc import InvalidatePoolError, OperationalError, SQLAlchemyError
from sqlalchemy.exc import TimeoutError as SQLAlchemyTimeoutError
from sqlalchemy.pool import QueuePool

_TEST_DNS_HOST = "f03-resolution.invalid"


@asynccontextmanager
async def _app_client() -> AsyncIterator[httpx.AsyncClient]:
    async with main.app.router.lifespan_context(main.app):
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client


def _get(*paths: str) -> list[httpx.Response]:
    async def exercise() -> list[httpx.Response]:
        async with _app_client() as client:
            return [await client.get(path) for path in paths]

    return asyncio.run(exercise())


def _use_test_dns_hostname(patch: pytest.MonkeyPatch) -> None:
    def resolve(host: str, port: int, deadline: float) -> tuple[str, str]:
        hosts, addresses = resolve_for_readiness(_TEST_DNS_HOST, port, deadline)
        assert hosts.split(",") == [_TEST_DNS_HOST] * len(addresses.split(","))
        return ",".join(host for _ in addresses.split(",")), addresses

    patch.delenv("PGHOSTADDR", raising=False)
    patch.setattr("core.database.resolve_for_readiness", resolve)


async def _await_pool_exhaustion_check(pending: asyncio.Future[None]) -> None:
    try:
        await pending
    except SQLAlchemyTimeoutError:
        pass
    except OperationalError as error:
        if not (
            isinstance(error.orig, PsycopgOperationalError)
            and str(error.orig) == "readiness resolution deadline exceeded"
        ):
            raise


def test_live_is_available_without_database(monkeypatch: pytest.MonkeyPatch) -> None:
    class UnavailableConnection:
        def __enter__(self) -> Self:
            raise OperationalError("SELECT 1", {}, Exception("not exposed"))

        def __exit__(
            self,
            exc_type: type[BaseException] | None,
            exc: BaseException | None,
            tb: TracebackType | None,
        ) -> None:
            return None

    monkeypatch.setattr(main.engine, "connect", lambda: UnavailableConnection())

    (response,) = _get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_is_ok_when_database_is_available(monkeypatch: pytest.MonkeyPatch) -> None:
    class AvailableConnection:
        def __enter__(self) -> Self:
            return self

        def __exit__(
            self,
            exc_type: type[BaseException] | None,
            exc: BaseException | None,
            tb: TracebackType | None,
        ) -> None:
            return None

        def exec_driver_sql(self, statement: str) -> None:
            assert statement == "SELECT 1" or "set_config('statement_timeout'" in statement

    monkeypatch.setattr(main.engine, "connect", lambda: AvailableConnection())

    (response,) = _get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_is_generic_503_when_database_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class UnavailableConnection:
        def __enter__(self) -> Self:
            raise OperationalError("SELECT 1", {}, Exception("secret database details"))

        def __exit__(
            self,
            exc_type: type[BaseException] | None,
            exc: BaseException | None,
            tb: TracebackType | None,
        ) -> None:
            return None

    monkeypatch.setattr(main.engine, "connect", lambda: UnavailableConnection())

    (response,) = _get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_ready_maps_pool_timeout_to_generic_503(monkeypatch: pytest.MonkeyPatch) -> None:
    class ExhaustedPool:
        def __enter__(self) -> Self:
            raise SQLAlchemyTimeoutError("QueuePool limit reached")

        def __exit__(
            self,
            exc_type: type[BaseException] | None,
            exc: BaseException | None,
            tb: TracebackType | None,
        ) -> None:
            return None

    monkeypatch.setattr(main.engine, "connect", lambda: ExhaustedPool())

    (response,) = _get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_concurrent_timeouts_share_one_check_and_recover(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    release = threading.Event()
    entered = threading.Event()
    counts = {"opened": 0, "closed": 0, "submitted": 0}
    available = False

    class Connection:
        def __enter__(self) -> Self:
            counts["opened"] += 1
            return self

        def __exit__(
            self,
            exc_type: type[BaseException] | None,
            exc: BaseException | None,
            tb: TracebackType | None,
        ) -> None:
            counts["closed"] += 1

        def exec_driver_sql(self, statement: str) -> None:
            if "set_config('statement_timeout'" in statement:
                return
            assert statement == "SELECT 1"
            if not available:
                entered.set()
                assert release.wait(10)
                raise RuntimeError("synthetic private detail")

    monkeypatch.setattr(main.engine, "connect", Connection)

    async def exercise() -> None:
        nonlocal available
        loop = asyncio.get_running_loop()
        original_executor = loop.run_in_executor
        errors: list[dict[str, object]] = []
        loop.set_exception_handler(lambda _loop, context: errors.append(context))

        def counted_executor(
            executor: concurrent.futures.Executor | None, function: Callable[[], None]
        ) -> asyncio.Future[None]:
            counts["submitted"] += 1
            result: asyncio.Future[None] = original_executor(executor, function)
            return result

        monkeypatch.setattr(loop, "run_in_executor", counted_executor)
        async with main.app.router.lifespan_context(main.app):
            transport = httpx.ASGITransport(app=main.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                for cycle in range(2):
                    release.clear()
                    entered.clear()
                    started = time.monotonic()
                    responses = await asyncio.gather(
                        *(client.get("/health/ready") for _ in range(80))
                    )
                    elapsed = time.monotonic() - started
                    assert entered.is_set()
                    assert all(response.status_code == 503 for response in responses)
                    assert all(
                        response.json() == {"status": "unavailable"} for response in responses
                    )
                    assert 2.9 <= elapsed < 3.75
                    assert counts["submitted"] == cycle + 1
                    assert counts["opened"] == cycle + 1
                    assert counts["closed"] == cycle
                    live = await client.get("/health/live")
                    assert live.status_code == 200

                    extra = [asyncio.create_task(client.get("/health/ready")) for _ in range(80)]
                    await asyncio.sleep(0.05)
                    assert counts["submitted"] == cycle + 1
                    for task in extra:
                        task.cancel()
                    await asyncio.gather(*extra, return_exceptions=True)

                    release.set()
                    pending: main.ReadinessCheck = main.app.state.readiness_check
                    assert pending.pending is not None
                    while not pending.pending.done():
                        await asyncio.sleep(0.01)
                    await asyncio.sleep(0)
                    assert counts["closed"] == cycle + 1
                    print(
                        f"synthetic cycle={cycle + 1} responses=80 elapsed_ms={elapsed * 1000:.1f}"
                        f" submitted={counts['submitted']} opened={counts['opened']}"
                        f" closed={counts['closed']}"
                    )

                available = True
                recovered = await client.get("/health/ready")
                assert recovered.status_code == 200
                assert counts == {"opened": 3, "closed": 3, "submitted": 3}
                gc.collect()
                await asyncio.sleep(0)
                assert not errors

    try:
        asyncio.run(exercise())
    finally:
        release.set()
    assert "synthetic private detail" not in caplog.text
    assert any(
        record.getMessage() == "Unexpected readiness check error"
        and getattr(record, "exc_class", None) == "RuntimeError"
        for record in caplog.records
    )


def test_application_pool_exhaustion_recovery_is_repeatable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pool = cast(QueuePool, main.engine.pool)
    pool_size = pool.size()
    assert pool_size == 5
    original_connect = main.engine.connect
    checks = 0

    def counted_connect() -> object:
        nonlocal checks
        checks += 1
        return original_connect()

    monkeypatch.setattr(main.engine, "connect", counted_connect)

    async def exercise() -> None:
        async with main.app.router.lifespan_context(main.app):
            transport = httpx.ASGITransport(app=main.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                for cycle in range(2):
                    held_connections = [original_connect() for _ in range(pool_size)]
                    try:
                        live = await client.get("/health/live")
                        started = time.monotonic()
                        responses = await asyncio.gather(
                            *(client.get("/health/ready") for _ in range(80))
                        )
                        elapsed = time.monotonic() - started
                        assert live.status_code == 200
                        assert all(response.status_code == 503 for response in responses)
                        assert all(
                            response.json() == {"status": "unavailable"} for response in responses
                        )
                        assert 2.9 <= elapsed < 3.75
                        assert checks == cycle * 2 + 1
                        assert pool.checkedout() == pool_size
                    finally:
                        for connection in held_connections:
                            connection.close()
                    pending: main.ReadinessCheck = main.app.state.readiness_check
                    assert pending.pending is not None
                    await _await_pool_exhaustion_check(pending.pending)
                    assert pool.checkedout() == 0
                    recovered = await client.get("/health/ready")
                    assert recovered.status_code == 200
                    assert pool.checkedout() == 0
                    print(
                        f"postgres cycle={cycle + 1} responses=80 elapsed_ms={elapsed * 1000:.1f}"
                        f" checks={checks} checked_out={pool.checkedout()}"
                    )

    asyncio.run(exercise())


def test_ready_handles_invalidated_pool_reconnect_deadline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fail_reconnect = False
    attempts = 0
    invalidations: list[BaseException | None] = []

    def connect() -> sqlite3.Connection:
        nonlocal attempts
        attempts += 1
        if fail_reconnect:
            raise OperationalError(
                None, None, PsycopgOperationalError("readiness resolution deadline exceeded")
            )
        return sqlite3.connect(":memory:", check_same_thread=False)

    engine = create_engine("sqlite://", creator=connect, poolclass=QueuePool, pool_pre_ping=True)
    with engine.connect():
        pass

    @event.listens_for(engine, "invalidate")
    def record_invalidation(
        _connection: object, _record: object, error: BaseException | None
    ) -> None:
        invalidations.append(error)

    monkeypatch.setattr(engine.dialect, "do_ping", lambda _connection: False)
    monkeypatch.setattr(main, "engine", engine)
    fail_reconnect = True

    (response,) = _get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    assert attempts == 2
    assert any(isinstance(error, InvalidatePoolError) for error in invalidations)
    pending: main.ReadinessCheck = main.app.state.readiness_check
    assert pending.pending is not None
    error = pending.pending.exception()
    assert isinstance(error, OperationalError)
    assert isinstance(error.orig, PsycopgOperationalError)
    assert str(error.orig) == "readiness resolution deadline exceeded"

    async def verify_expected_error() -> None:
        future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        future.set_exception(error)
        await _await_pool_exhaustion_check(future)

    asyncio.run(verify_expected_error())


def test_pool_exhaustion_check_does_not_hide_unexpected_operational_errors() -> None:
    async def exercise() -> None:
        future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        future.set_exception(OperationalError(None, None, PsycopgOperationalError("unexpected")))
        with pytest.raises(OperationalError, match="unexpected"):
            await _await_pool_exhaustion_check(future)

    asyncio.run(exercise())


def test_stalled_postgres_query_is_bounded_and_recovers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pool = cast(QueuePool, main.engine.pool)
    original_connect = main.engine.connect
    checks = 0

    def counted_connect() -> object:
        nonlocal checks
        checks += 1
        return original_connect()

    def stall_query(
        _connection: object,
        _cursor: object,
        statement: str,
        parameters: object,
        _context: object,
        _executemany: bool,
    ) -> tuple[str, object]:
        if statement == "SELECT 1":
            return "SET LOCAL statement_timeout = 0; SELECT pg_sleep(5)", parameters
        return statement, parameters

    async def exercise() -> None:
        async with main.app.router.lifespan_context(main.app):
            transport = httpx.ASGITransport(app=main.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                assert (await client.get("/health/ready")).status_code == 200
                monkeypatch.setattr(main.engine, "connect", counted_connect)
                event.listen(main.engine, "before_cursor_execute", stall_query, retval=True)
                try:
                    started = time.monotonic()
                    responses = await asyncio.gather(
                        *(client.get("/health/ready") for _ in range(80))
                    )
                    elapsed = time.monotonic() - started
                    assert all(response.status_code == 503 for response in responses)
                    assert all(
                        response.json() == {"status": "unavailable"} for response in responses
                    )
                    assert 2.9 <= elapsed < 3.75
                    assert checks == 1
                    assert (await client.get("/health/live")).status_code == 200
                    check: main.ReadinessCheck = main.app.state.readiness_check
                    assert check.pending is not None
                    try:
                        await asyncio.wait_for(asyncio.shield(check.pending), timeout=1.5)
                    except SQLAlchemyError:
                        pass
                    assert check.pending.done()
                    assert pool.checkedout() == 0
                    print(
                        f"stalled_query requests=80 elapsed_ms={elapsed * 1000:.1f}"
                        f" checks={checks} checked_out={pool.checkedout()}"
                    )
                finally:
                    event.remove(main.engine, "before_cursor_execute", stall_query)
                assert (await client.get("/health/ready")).status_code == 200
                assert pool.checkedout() == 0

    asyncio.run(exercise())


def test_normal_database_operation_does_not_inherit_readiness_deadline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected_resolution(_host: str, _port: int, _deadline: float) -> tuple[str, str]:
        raise AssertionError("ordinary connections must not use the readiness resolver")

    def fail_readiness(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        if statement == "SELECT 1":
            raise OperationalError("SELECT 1", {}, Exception("synthetic readiness failure"))

    def ordinary_query(expected_pid: int | None = None) -> int:
        with main.engine.connect() as connection:
            pid: int = connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
            if expected_pid is not None:
                assert pid == expected_pid
            started = time.monotonic()
            connection.exec_driver_sql("SELECT pg_sleep(3.2)")
            assert 3.1 <= time.monotonic() - started < 5
            return pid

    main.engine.dispose()
    monkeypatch.setattr("core.database.resolve_for_readiness", unexpected_resolution)

    async def exercise() -> None:
        async with _app_client() as client:
            pid = ordinary_query()
            assert (await client.get("/health/ready")).status_code == 200
            ordinary_query(pid)
            event.listen(main.engine, "before_cursor_execute", fail_readiness)
            try:
                response = await client.get("/health/ready")
                assert response.status_code == 503
                assert response.json() == {"status": "unavailable"}
            finally:
                event.remove(main.engine, "before_cursor_execute", fail_readiness)
            ordinary_query(pid)

    asyncio.run(exercise())


@pytest.mark.parametrize(("configured", "expected"), [(0, 3000), (2000, 2000), (5000, 3000)])
def test_readiness_statement_timeout_is_local_and_preserves_stricter_settings(
    configured: int, expected: int
) -> None:
    observed: list[int] = []

    def observe_readiness(
        connection: Connection,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        if statement == "SELECT 1":
            value: int = connection.exec_driver_sql(
                "SELECT setting::integer FROM pg_settings WHERE name = 'statement_timeout'"
            ).scalar_one()
            observed.append(value)

    main.engine.dispose()

    async def exercise() -> None:
        async with _app_client() as client:
            with main.engine.connect() as connection:
                connection.exec_driver_sql(f"SET statement_timeout = {configured}")
                connection.commit()
            event.listen(main.engine, "before_cursor_execute", observe_readiness)
            try:
                assert (await client.get("/health/ready")).status_code == 200
            finally:
                event.remove(main.engine, "before_cursor_execute", observe_readiness)
            assert observed == [expected]
            with main.engine.connect() as connection:
                assert (
                    connection.exec_driver_sql(
                        "SELECT setting::integer FROM pg_settings WHERE name = 'statement_timeout'"
                    ).scalar_one()
                    == configured
                )

    asyncio.run(exercise())


def test_slow_readiness_resolver_uses_shared_pool_and_recovers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    original_popen = subprocess.Popen
    marker = tmp_path / "slow-dns-reached"
    main.engine.dispose()

    def slow_popen(
        args: list[str],
        *,
        stdin: int,
        stdout: int,
        stderr: int,
        text: bool,
        encoding: str,
        env: dict[str, str],
        close_fds: bool,
    ) -> subprocess.Popen[str]:
        assert text
        return original_popen(
            [
                sys.executable,
                "-I",
                "-c",
                (
                    "import os,pathlib,runpy,socket,sys,time; original=socket.getaddrinfo; "
                    "socket.getaddrinfo=lambda host,*a,**k:("
                    "pathlib.Path(os.environ['F03_MARKER']).write_text(host),"
                    "time.sleep(0.6),original(os.environ['F03_DB_HOST'],*a,**k))[2]; "
                    "runpy.run_path(sys.argv[1],run_name='__main__')"
                ),
                args[-1],
            ],
            stdin=stdin,
            stdout=stdout,
            stderr=stderr,
            text=True,
            encoding=encoding,
            env={**env, "F03_MARKER": str(marker), "F03_DB_HOST": main.settings.database.host},
            close_fds=close_fds,
        )

    with monkeypatch.context() as patch:
        _use_test_dns_hostname(patch)
        patch.setattr("core.subprocess_deadline.subprocess.Popen", slow_popen)
        started = time.monotonic()
        (response,) = _get("/health/ready")
        elapsed = time.monotonic() - started
        assert response.status_code == 200
        assert marker.read_text() == _TEST_DNS_HOST
        assert 0.6 <= elapsed < 3.75
        assert cast(QueuePool, main.engine.pool).checkedout() == 0


def test_failed_readiness_resolution_is_generic_and_recovers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    main.engine.dispose()

    def missing_host(_host: str, port: int, deadline: float) -> tuple[str, str]:
        return resolve_for_readiness("nonexistent.invalid", port, deadline)

    async def exercise() -> None:
        async with _app_client() as client:
            with monkeypatch.context() as patch:
                patch.setattr("core.resolver._resolve_in_child", lambda *args: [None])
                patch.setattr("core.database.resolve_for_readiness", missing_host)
                assert (await client.get("/health/live")).status_code == 200
                response = await client.get("/health/ready")
                assert response.status_code == 503
                assert response.json() == {"status": "unavailable"}
                check: main.ReadinessCheck = main.app.state.readiness_check
                assert check.pending is not None
                for _ in range(100):
                    if check.pending.done():
                        break
                    await asyncio.sleep(0.02)
                assert check.pending.done()
                assert cast(QueuePool, main.engine.pool).checkedout() == 0
            assert (await client.get("/health/ready")).status_code == 200
            assert cast(QueuePool, main.engine.pool).checkedout() == 0

    asyncio.run(exercise())


def test_stalled_readiness_resolver_releases_pool_and_recovers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    original_popen = subprocess.Popen
    processes: list[subprocess.Popen[str]] = []
    marker = tmp_path / "stalled-dns-reached"
    main.engine.dispose()

    def stalled_popen(
        args: list[str],
        *,
        stdin: int,
        stdout: int,
        stderr: int,
        text: bool,
        encoding: str,
        env: dict[str, str],
        close_fds: bool,
    ) -> subprocess.Popen[str]:
        assert text
        process = original_popen(
            [
                sys.executable,
                "-I",
                "-c",
                (
                    "import os,pathlib,runpy,socket,sys,time; "
                    "socket.getaddrinfo=lambda host,*a,**k:("
                    "pathlib.Path(os.environ['F03_MARKER']).write_text(host),time.sleep(60)); "
                    "runpy.run_path(sys.argv[1],run_name='__main__')"
                ),
                args[-1],
            ],
            stdin=stdin,
            stdout=stdout,
            stderr=stderr,
            text=True,
            encoding=encoding,
            env={**env, "F03_MARKER": str(marker)},
            close_fds=close_fds,
        )
        processes.append(process)
        return process

    async def exercise() -> None:
        loop = asyncio.get_running_loop()
        errors: list[dict[str, object]] = []
        loop.set_exception_handler(lambda _loop, context: errors.append(context))
        async with main.app.router.lifespan_context(main.app):
            transport = httpx.ASGITransport(app=main.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                for cycle in range(2):
                    marker.unlink(missing_ok=True)
                    with monkeypatch.context() as patch:
                        _use_test_dns_hostname(patch)
                        patch.setattr("core.subprocess_deadline.subprocess.Popen", stalled_popen)
                        started = time.monotonic()
                        requests = [
                            asyncio.create_task(client.get("/health/ready")) for _ in range(80)
                        ]
                        await asyncio.sleep(0.2)
                        assert (await client.get("/health/live")).status_code == 200
                        responses = await asyncio.gather(*requests)
                        elapsed = time.monotonic() - started
                        assert all(response.status_code == 503 for response in responses)
                        assert all(
                            response.json() == {"status": "unavailable"} for response in responses
                        )
                        assert elapsed < 3.75
                        check: main.ReadinessCheck = main.app.state.readiness_check
                        assert check.pending is not None
                        try:
                            await asyncio.wait_for(asyncio.shield(check.pending), 2)
                        except SQLAlchemyError:
                            pass
                        assert check.pending.done()
                        assert marker.read_text() == _TEST_DNS_HOST
                        assert len(processes) == cycle + 1
                        processes[-1].wait(timeout=2)
                        assert cast(QueuePool, main.engine.pool).checkedout() == 0
                        print(
                            f"stalled_dns cycle={cycle + 1} responses=80 "
                            f"elapsed_ms={elapsed * 1000:.1f} checked_out=0"
                        )
                    recovered = await client.get("/health/ready")
                    assert recovered.status_code == 200
                    assert cast(QueuePool, main.engine.pool).checkedout() == 0
                    main.engine.dispose()
                gc.collect()
                await asyncio.sleep(0)
                assert not errors

    asyncio.run(exercise())


def test_connect_attempt_deadline_is_apportioned_and_stalled_socket_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Regression for the _connect_attempt override: an unanswered first address must not consume
    # Psycopg's whole 3 s connect_timeout, and its socket must be closed when the attempt expires.
    port = main.settings.database.port
    stall_address = "127.0.0.2"
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind((stall_address, port))
    listener.listen(4)
    listener.settimeout(5)
    timings: dict[str, float] = {}

    def hold_unanswered() -> None:
        connection, _ = listener.accept()
        timings["accepted"] = time.monotonic()
        with connection:
            connection.settimeout(5)
            try:
                while connection.recv(1024):
                    pass
            except OSError:
                return
            timings["closed"] = time.monotonic()

    def stalled_first(host: str, port: int, deadline: float) -> tuple[str, str]:
        hosts, addresses = resolve_for_readiness(host, port, deadline)
        return f"{host},{hosts}", f"{stall_address},{addresses}"

    holder = threading.Thread(target=hold_unanswered, daemon=True)
    holder.start()
    main.engine.dispose()
    monkeypatch.setattr("core.database.resolve_for_readiness", stalled_first)
    try:
        started = time.monotonic()
        (response,) = _get("/health/ready")
        elapsed = time.monotonic() - started
        holder.join(5)
    finally:
        listener.close()
        main.engine.dispose()
    assert response.status_code == 200
    assert elapsed < 3.0
    assert "closed" in timings
    assert timings["closed"] - timings["accepted"] < 2.0
    assert cast(QueuePool, main.engine.pool).checkedout() == 0


def test_readiness_wait_timeout_releases_server_work_and_pool_reuses_healthy_connection() -> None:
    # Regression for the wait override: a stalled readiness query is abandoned within the
    # deadline, the server statement is cancelled, and the pool never reuses the broken connection.
    stalled: list[int] = []

    def stall_readiness(
        connection: Connection,
        _cursor: object,
        statement: str,
        parameters: object,
        _context: object,
        _executemany: bool,
    ) -> tuple[str, object]:
        if statement == "SELECT 1":
            stalled.append(connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one())
            return "SELECT pg_sleep(5)", parameters
        return statement, parameters

    def stalled_backend_active(pid: int) -> bool:
        with main.engine.connect() as connection:
            count: int = connection.execute(
                text(
                    "SELECT count(*) FROM pg_stat_activity WHERE state = 'active' "
                    "AND query = :query AND pid = :pid"
                ),
                {"query": "SELECT pg_sleep(5)", "pid": pid},
            ).scalar_one()
            return count > 0

    async def exercise() -> None:
        async with _app_client() as client:
            event.listen(main.engine, "before_cursor_execute", stall_readiness, retval=True)
            try:
                started = time.monotonic()
                response = await client.get("/health/ready")
                elapsed = time.monotonic() - started
            finally:
                event.remove(main.engine, "before_cursor_execute", stall_readiness)
            assert response.status_code == 503
            assert response.json() == {"status": "unavailable"}
            assert elapsed < 3.75
            check: main.ReadinessCheck = main.app.state.readiness_check
            assert check.pending is not None
            for _ in range(100):
                if check.pending.done():
                    break
                await asyncio.sleep(0.02)
            assert check.pending.done()
            assert cast(QueuePool, main.engine.pool).checkedout() == 0
            for _ in range(40):
                if not stalled_backend_active(stalled[0]):
                    break
                await asyncio.sleep(0.05)
            assert not stalled_backend_active(stalled[0])
            with main.engine.connect() as connection:
                pid: int = connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
            assert pid != stalled[0]
            assert (await client.get("/health/ready")).status_code == 200
            assert cast(QueuePool, main.engine.pool).checkedout() == 0

    main.engine.dispose()
    asyncio.run(exercise())
