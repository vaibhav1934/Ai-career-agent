import pytest
from core.config import DatabaseSettings, Settings
from core.database import create_database_engine, get_session, session_factory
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
