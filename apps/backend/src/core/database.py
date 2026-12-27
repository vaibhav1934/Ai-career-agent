from collections.abc import Iterator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from core.config import Settings


def create_database_engine(settings: Settings) -> Engine:
    database = settings.database
    return create_engine(
        database.url,
        connect_args={
            "connect_timeout": database.connect_timeout_seconds,
            "options": "-c statement_timeout=3000",
        },
        pool_pre_ping=False,
        pool_recycle=1800,
    )


def dispose_database_engine(engine: Engine) -> None:
    engine.dispose()


def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session(engine: Engine) -> Iterator[Session]:
    sessions = session_factory(engine)
    with sessions() as session:
        yield session
