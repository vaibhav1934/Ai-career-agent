import os
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from time import monotonic
from typing import Self, TypeVar

from psycopg import Connection, OperationalError
from psycopg.abc import PQGen
from psycopg.rows import TupleRow
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from core.config import Settings
from core.resolver import resolve_for_readiness

READINESS_TIMEOUT_SECONDS = 3.0
_readiness_deadline: ContextVar[float | None] = ContextVar("readiness_deadline", default=None)
_readiness_attempts: ContextVar[int] = ContextVar("readiness_attempts", default=1)
_Result = TypeVar("_Result")


@contextmanager
def readiness_deadline() -> Iterator[None]:
    with database_deadline(monotonic() + READINESS_TIMEOUT_SECONDS):
        yield


@contextmanager
def database_deadline(deadline: float) -> Iterator[None]:
    token = _readiness_deadline.set(deadline)
    try:
        yield
    finally:
        _readiness_deadline.reset(token)


class _ReadinessConnection(Connection[TupleRow]):
    # Psycopg has no public per-attempt deadline or I/O wait hook. These overrides rely on 3.3.x
    # internals (connect() calling _connect_attempt, execution waiting through wait()); the
    # dependency is pinned below 3.4 and both paths have behavioral regression tests.
    @classmethod
    def _connect_attempt(cls, conninfo: str, *, timeout: float) -> Self:
        deadline = _readiness_deadline.get()
        if deadline is not None:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise OperationalError("readiness connection deadline exceeded")
            attempts = _readiness_attempts.get()
            timeout = min(timeout, remaining / attempts)
            _readiness_attempts.set(max(1, attempts - 1))
        return super()._connect_attempt(conninfo, timeout=timeout)

    def wait(
        self, gen: PQGen[_Result], interval: float = 0.1, timeout: float | None = None
    ) -> _Result:
        deadline = _readiness_deadline.get()
        if deadline is None:
            return super().wait(gen, interval=interval, timeout=timeout)

        remaining = max(0.0, deadline - monotonic())
        effective_timeout = remaining if timeout is None else min(remaining, timeout)
        try:
            return super().wait(gen, interval=interval, timeout=effective_timeout)
        except OperationalError:
            self.close()
            raise


def create_database_engine(settings: Settings) -> Engine:
    database = settings.database

    def connect() -> Connection[TupleRow]:
        deadline = _readiness_deadline.get()
        host = database.host
        hostaddr = None
        if deadline is not None:
            host, hostaddr = resolve_for_readiness(host, database.port, deadline)
        attempts = len(host.split(","))
        if deadline is not None and os.environ.get("PGTARGETSESSIONATTRS") == "prefer-standby":
            attempts *= 2
        token = _readiness_attempts.set(attempts)
        try:
            return _ReadinessConnection.connect(
                host=host,
                hostaddr=hostaddr,
                port=database.port,
                dbname=database.name,
                user=database.user,
                password=database.password.get_secret_value(),
                connect_timeout=database.connect_timeout_seconds,
            )
        finally:
            _readiness_attempts.reset(token)

    return create_engine(
        database.sqlalchemy_url,
        creator=connect,
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_size=5,
        max_overflow=0,
        pool_timeout=3,
        # Keep bound values (candidate data) out of exception messages.
        hide_parameters=True,
    )


def dispose_database_engine(engine: Engine) -> None:
    engine.dispose()


def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session(sessions: sessionmaker[Session]) -> Iterator[Session]:
    with sessions() as session:
        yield session
