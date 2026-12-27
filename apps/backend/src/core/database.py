from collections.abc import Iterator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from core.config import Settings


def create_database_engine(settings: Settings) -> Engine:
    database = settings.database
    return create_engine(
        database.sqlalchemy_url,
        connect_args={
            "connect_timeout": database.connect_timeout_seconds,
            "options": "-c statement_timeout=3000",
        },
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_size=5,
        max_overflow=0,
        pool_timeout=3,
    )


def dispose_database_engine(engine: Engine) -> None:
    engine.dispose()


def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session(sessions: sessionmaker[Session]) -> Iterator[Session]:
    with sessions() as session:
        yield session
