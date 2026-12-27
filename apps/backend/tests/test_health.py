from types import TracebackType
from typing import Self

import main
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError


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
