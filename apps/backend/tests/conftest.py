import os
from collections.abc import Iterator

import pytest
from core.config import get_settings
from core.database import create_database_engine, session_factory
from core.models import Base
from db_safety import require_test_database_name
from identity.service import IdentityStore
from job_catalog import models as job_catalog_models
from job_matches import models as job_match_models
from sqlalchemy import text

assert job_catalog_models.JobSource.metadata is Base.metadata
assert job_match_models.JobMatchRun.metadata is Base.metadata

os.environ.setdefault(
    "OIDC_TRANSACTION_ENCRYPTION_KEY",
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
)
os.environ.setdefault(
    "AUTH_RATE_LIMIT_HMAC_KEY",
    "synthetic-pytest-only-rate-limit-key",
)


def pytest_sessionstart(session: pytest.Session) -> None:
    try:
        require_test_database_name()
    except ValueError as error:
        pytest.exit(str(error), returncode=4)


@pytest.fixture
def identity_store() -> Iterator[IdentityStore]:
    settings = get_settings()
    require_test_database_name(settings.database.name)
    engine = create_database_engine(settings)
    try:
        with engine.connect() as connection:
            require_test_database_name(
                connection.execute(text("SELECT current_database()")).scalar_one()
            )
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        yield IdentityStore(settings, session_factory(engine))
        Base.metadata.drop_all(engine)
    finally:
        engine.dispose()
