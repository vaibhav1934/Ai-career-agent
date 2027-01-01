import json
import runpy
import secrets
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import alembic.context
import core.resolver
import pytest
from core.config import DatabaseSettings, Settings, get_settings
from core.database import create_database_engine, get_session, session_factory
from core.resolver import resolve_for_readiness
from identity.service import IdentityStore
from psycopg import OperationalError
from pydantic import SecretStr, ValidationError
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import SQLAlchemyError


def test_database_url_quotes_credentials() -> None:
    expected_password = secrets.token_urlsafe(16) + "p@ss:/word"
    database = DatabaseSettings(
        host="localhost",
        port=5432,
        name="career_agent",
        user="career agent",
        password=SecretStr(expected_password),
    )

    rendered = database.sqlalchemy_url.render_as_string(hide_password=False)
    assert make_url(rendered).password == expected_password
    assert "%40" in rendered and "%3A" in rendered and "%2F" in rendered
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


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("host", ""),
        ("name", " "),
        ("user", ""),
        ("password", SecretStr(" ")),
        ("port", 0),
        ("port", 65536),
        ("port", "not-a-port"),
    ],
)
def test_database_settings_reject_invalid_values(field: str, value: object) -> None:
    values: dict[str, object] = {
        "host": "localhost",
        "port": 5432,
        "name": "synthetic",
        "user": "synthetic",
        "password": SecretStr("synthetic-only"),
    }
    values[field] = value
    with pytest.raises(ValidationError):
        DatabaseSettings.model_validate(values)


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
    password = secrets.token_urlsafe(16) + ":%@/!$[]"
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
        connect_args={"connect_timeout": 3},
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

    with contextmanager(get_session)(sessions) as session:
        assert session.get_bind() is engine
        session.begin()
        assert session.in_transaction()
    assert not session.in_transaction()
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


def test_readiness_resolver_preserves_numeric_ipv6(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PGHOSTADDR", raising=False)
    hosts, addresses = resolve_for_readiness("::1", 5432, time.monotonic() + 3)
    assert hosts == "::1"
    assert addresses == "::1"


@pytest.mark.parametrize(
    ("host", "hostaddr"),
    [
        ("localhost", None),
        ("localhost,127.0.0.1", None),
        ("127.0.0.1", None),
        ("nonexistent.invalid,localhost", None),
        ("/var/run/postgresql", None),
        ("a.invalid,b.invalid", "192.0.2.1,192.0.2.2"),
    ],
)
def test_readiness_resolver_matches_psycopg_attempt_planning(
    monkeypatch: pytest.MonkeyPatch, host: str, hostaddr: str | None
) -> None:
    # Upgrade canary: the parent-side plan must match the attempts Psycopg itself would build.
    from psycopg._conninfo_attempts import conninfo_attempts

    for name in ("PGHOSTADDR", "PGTARGETSESSIONATTRS", "PGLOADBALANCEHOSTS"):
        monkeypatch.delenv(name, raising=False)
    if "nonexistent.invalid" in host:
        original_lookup = socket.getaddrinfo
        original_popen = subprocess.Popen

        def offline_lookup(name: str, *args: object, **kwargs: object) -> object:
            if name == "nonexistent.invalid":
                raise socket.gaierror(socket.EAI_NONAME, "synthetic missing host")
            return original_lookup(name, *args, **kwargs)  # type: ignore[arg-type]

        def offline_popen(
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
            script = (
                "import runpy,socket,sys; original=socket.getaddrinfo; "
                'exec("def lookup(host,*a,**k):\\n'
                " if host == 'nonexistent.invalid': raise socket.gaierror(socket.EAI_NONAME)\\n"
                ' return original(host,*a,**k)"); '
                "socket.getaddrinfo=lookup; runpy.run_path(sys.argv[1],run_name='__main__')"
            )
            assert text
            return original_popen(
                [sys.executable, "-I", "-c", script, args[-1]],
                stdin=stdin,
                stdout=stdout,
                stderr=stderr,
                text=True,
                encoding=encoding,
                env=env,
                close_fds=close_fds,
            )

        monkeypatch.setattr(socket, "getaddrinfo", offline_lookup)
        monkeypatch.setattr("core.subprocess_deadline.subprocess.Popen", offline_popen)
    if hostaddr:
        monkeypatch.setenv("PGHOSTADDR", hostaddr)
    expected = [
        (str(attempt["host"]), str(attempt.get("hostaddr") or hostaddr or ""))
        for attempt in conninfo_attempts({"host": host, "port": "5432"})
    ]
    hosts, addresses = resolve_for_readiness(host, 5432, time.monotonic() + 3)
    assert list(zip(hosts.split(","), addresses.split(","), strict=True)) == expected


def test_readiness_resolver_rejects_mismatched_inherited_hostaddr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PGHOSTADDR", "192.0.2.1,192.0.2.2")
    with pytest.raises(OperationalError, match="readiness resolution failed"):
        resolve_for_readiness("synthetic.invalid", 5432, time.monotonic() + 3)


@pytest.mark.parametrize(
    ("host", "hostaddr"),
    [
        ("127.0.0.1", None),
        ("::1", None),
        ("synthetic.invalid", "192.0.2.1"),
        ("/var/run/postgresql", None),
    ],
)
def test_readiness_resolver_starts_no_child_without_hostname_lookup(
    monkeypatch: pytest.MonkeyPatch, host: str, hostaddr: str | None
) -> None:
    def unexpected_child(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("no resolver child is needed")

    monkeypatch.delenv("PGHOSTADDR", raising=False)
    if hostaddr:
        monkeypatch.setenv("PGHOSTADDR", hostaddr)
    monkeypatch.setattr("core.subprocess_deadline.subprocess.Popen", unexpected_child)
    hosts, addresses = resolve_for_readiness(host, 5432, time.monotonic() + 3)
    assert (hosts, addresses) == (host, hostaddr or ("" if host.startswith("/") else host))


def test_readiness_resolver_child_imports_no_database_driver() -> None:
    child = Path(core.resolver.__file__).with_name("_resolver_child.py")
    probe = (
        "import runpy, sys; runpy.run_path(sys.argv[1], run_name='__main__'); "
        "print(); print(sorted(m for m in sys.modules if m.split('.')[0] in "
        "('psycopg', 'psycopg_binary', 'sqlalchemy')))"
    )
    result = subprocess.run(  # noqa: S603 - fixed Python probe verifies child isolation
        [sys.executable, "-I", "-c", probe, str(child)],
        input='{"queries": [["localhost", "5432"]]}',
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    output, imported = result.stdout.splitlines()
    assert json.loads(output)["results"][0]
    assert imported == "[]"


@pytest.mark.parametrize("failure_stage", ["connect", "migration"])
def test_migration_engine_disposes_after_failure(
    monkeypatch: pytest.MonkeyPatch, failure_stage: str
) -> None:
    engine = MagicMock()
    if failure_stage == "connect":
        engine.connect.side_effect = RuntimeError("synthetic migration failure")
    else:
        monkeypatch.setattr(alembic.context, "configure", MagicMock())
        monkeypatch.setattr(alembic.context, "begin_transaction", MagicMock())
        monkeypatch.setattr(
            alembic.context,
            "run_migrations",
            MagicMock(side_effect=RuntimeError("synthetic migration failure")),
        )
    factory = MagicMock(return_value=engine)
    monkeypatch.setattr("sqlalchemy.create_engine", factory)
    monkeypatch.setattr(
        alembic.context, "config", SimpleNamespace(config_file_name=None), raising=False
    )
    monkeypatch.setattr(alembic.context, "is_offline_mode", lambda: False)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    migration_env = Path(__file__).resolve().parents[1] / "migrations" / "env.py"
    with pytest.raises(RuntimeError, match="synthetic migration failure"):
        runpy.run_path(str(migration_env))
    assert factory.call_args.kwargs["connect_args"] == {"connect_timeout": 3}
    engine.dispose.assert_called_once_with()


def test_database_engine_preserves_inherited_timeout_policy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PGOPTIONS", "-c statement_timeout=1700")
    engine = create_database_engine(Settings.model_validate({}))
    try:
        with engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT setting::integer FROM pg_settings WHERE name = 'statement_timeout'"
                ).scalar_one()
                == 1700
            )
    finally:
        engine.dispose()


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

    monkeypatch.setattr("core.subprocess_deadline.subprocess.Popen", stalled_popen)
    started = time.monotonic()
    with pytest.raises(OperationalError, match="deadline exceeded"):
        resolve_for_readiness("localhost", 5432, started + 0.5)
    assert time.monotonic() - started < 2
    assert len(processes) == 1
    processes[0].wait(timeout=2)


def test_database_errors_do_not_include_bound_values(identity_store: IdentityStore) -> None:
    canary = "canary-bound-value"
    engine = create_database_engine(get_settings())
    try:
        with engine.connect() as connection, pytest.raises(SQLAlchemyError) as error:
            connection.execute(
                text("SELECT * FROM missing_table WHERE label = :label"), {"label": canary}
            )
    finally:
        engine.dispose()
    assert canary not in str(error.value)
