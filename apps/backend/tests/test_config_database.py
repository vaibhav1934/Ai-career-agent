import socket
import subprocess
import sys
import time

import pytest
from core.config import DatabaseSettings, Settings
from core.database import create_database_engine, get_session, session_factory
from core.resolver import resolve_for_readiness
from psycopg import OperationalError
from pydantic import SecretStr, ValidationError
from sqlalchemy import create_engine
from sqlalchemy.engine import URL


def test_database_url_quotes_credentials() -> None:
    database = DatabaseSettings(
        host="localhost",
        port=5432,
        name="career_agent",
        user="career agent",
        password=SecretStr("p@ss:/word"),
    )

    assert database.sqlalchemy_url.password == "p@ss:/word"
    assert database.connect_timeout_seconds == 3
    assert isinstance(database.password, SecretStr)
    assert "p@ss:/word" not in repr(database)
    assert "password" in repr(database).lower()


def test_database_settings_reject_blank_required_values() -> None:
    with pytest.raises(ValidationError):
        DatabaseSettings(
            host=" ",
            port=5432,
            name="career_agent",
            user="career_agent",
            password=SecretStr("replace-me"),
        )


def test_database_password_is_secret_in_settings_validation_error() -> None:
    with pytest.raises(ValidationError) as exc:
        Settings.model_validate(
            {
                "database_name": "career_agent",
                "database_user": "career_agent",
                "database_password": "",
            }
        )

    text = str(exc.value)
    assert "database_password" in text
    assert "replace-me" not in text


def test_percent_and_special_character_password_url_is_safe() -> None:
    password = "synthetic:%@/!$[]"
    database = DatabaseSettings(
        host="localhost",
        port=5432,
        name="career_agent",
        user="career_agent",
        password=SecretStr(password),
    )

    url = database.sqlalchemy_url
    assert isinstance(url, URL)
    assert url.password == password

    engine = create_engine(
        url,
        connect_args={"connect_timeout": 3, "options": "-c statement_timeout=3000"},
    )
    assert engine.url.password == password
    assert password not in repr(engine.url)
    engine.dispose()


def test_database_engine_and_session_factory() -> None:
    settings = Settings.model_validate(
        {
            "database_name": "career_agent",
            "database_user": "career_agent",
            "database_password": "replace-me",
        }
    )
    engine = create_database_engine(settings)
    sessions = session_factory(engine)

    assert engine.url.database == "career_agent"
    assert engine.pool
    assert sessions.kw["autoflush"] is False
    assert sessions.kw["expire_on_commit"] is False

    engine.dispose()


def test_get_session_reuses_supplied_factory() -> None:
    settings = Settings.model_validate(
        {
            "database_name": "career_agent",
            "database_user": "career_agent",
            "database_password": "replace-me",
        }
    )
    engine = create_database_engine(settings)
    sessions = session_factory(engine)

    session = next(iter(get_session(sessions)))
    assert session.is_active

    session.close()
    engine.dispose()


def test_readiness_resolver_preserves_hostname_and_system_addresses() -> None:
    hosts, addresses = resolve_for_readiness("localhost", 5432, time.monotonic() + 3)
    expected = [
        item[4][0]
        for item in socket.getaddrinfo(
            "localhost", 5432, proto=socket.IPPROTO_TCP, type=socket.SOCK_STREAM
        )
    ]
    assert addresses.split(",") == expected
    assert hosts.split(",") == ["localhost"] * len(expected)


def test_readiness_resolver_preserves_numeric_address(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PGHOSTADDR", raising=False)
    address = socket.getaddrinfo("localhost", 5432, family=socket.AF_INET, type=socket.SOCK_STREAM)[
        0
    ][4][0]
    assert isinstance(address, str)
    hosts, addresses = resolve_for_readiness(address, 5432, time.monotonic() + 3)
    assert hosts == address
    assert addresses == address


def test_readiness_resolver_preserves_inherited_hostaddr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PGHOSTADDR", "192.0.2.1")
    hosts, addresses = resolve_for_readiness("synthetic.invalid", 5432, time.monotonic() + 3)
    assert hosts == "synthetic.invalid"
    assert addresses == "192.0.2.1"


def test_readiness_resolver_kills_timed_out_child(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_popen = subprocess.Popen
    processes: list[subprocess.Popen[str]] = []
    monkeypatch.setenv("DATABASE_PASSWORD", "synthetic-private-value")
    monkeypatch.setenv("SYNTHETIC_API_KEY", "synthetic-private-value")

    def stalled_popen(*_args: object, **kwargs: object) -> subprocess.Popen[str]:
        environment = kwargs["env"]
        assert isinstance(environment, dict)
        assert "DATABASE_PASSWORD" not in environment
        assert "SYNTHETIC_API_KEY" not in environment
        process = original_popen(
            [sys.executable, "-I", "-c", "import time; time.sleep(60)"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            env=environment,
            close_fds=True,
        )
        processes.append(process)
        return process

    monkeypatch.setattr("core.resolver.subprocess.Popen", stalled_popen)
    started = time.monotonic()
    with pytest.raises(OperationalError, match="deadline exceeded"):
        resolve_for_readiness("localhost", 5432, started + 0.5)
    assert time.monotonic() - started < 2
    assert len(processes) == 1
    assert processes[0].poll() is not None
