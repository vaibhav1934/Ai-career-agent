import time
from types import TracebackType
from typing import Self, cast

import main
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as SQLAlchemyTimeoutError
from sqlalchemy.pool import QueuePool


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

    with TestClient(main.app) as client:
        response = client.get("/health/live")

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
            assert statement == "SELECT 1"

    monkeypatch.setattr(main.engine, "connect", lambda: AvailableConnection())

    with TestClient(main.app) as client:
        response = client.get("/health/ready")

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

    with TestClient(main.app) as client:
        response = client.get("/health/ready")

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

    with TestClient(main.app) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_application_pool_exhaustion_recovery_is_repeatable() -> None:
    pool = cast(QueuePool, main.engine.pool)
    pool_size = pool.size()
    assert pool_size == 5

    with TestClient(main.app) as client:
        for cycle in range(2):
            held_connections = [main.engine.connect() for _ in range(pool_size)]

            try:
                live_response = client.get("/health/live")

                started = time.monotonic()
                ready_response = client.get("/health/ready")
                elapsed = time.monotonic() - started

                assert live_response.status_code == 200
                assert live_response.json() == {"status": "ok"}
                assert ready_response.status_code == 503
                assert ready_response.json() == {"status": "unavailable"}
                assert 2.9 <= elapsed < 3.75
            finally:
                for connection in held_connections:
                    connection.close()

            time.sleep(0.25)
            assert pool.checkedout() == 0

            recovered = client.get("/health/ready")
            assert recovered.status_code == 200
            assert recovered.json() == {"status": "ok"}
