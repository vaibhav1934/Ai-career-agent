import pytest
from core.config import DatabaseSettings, Settings
from core.database import create_database_engine, session_factory
from pydantic import ValidationError


def test_database_url_quotes_credentials() -> None:
    database = DatabaseSettings(
        host="localhost",
        port=5432,
        name="career_agent",
        user="career agent",
        password="p@ss:/word",
    )

    assert "p%40ss%3A%2Fword" in database.url
    assert database.connect_timeout_seconds == 3


def test_database_settings_reject_blank_required_values() -> None:
    with pytest.raises(ValidationError):
        DatabaseSettings(
            host=" ",
            port=5432,
            name="career_agent",
            user="career_agent",
            password="replace-me",
        )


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
