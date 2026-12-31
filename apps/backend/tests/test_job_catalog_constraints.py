import os
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from core.config import get_settings
from core.database import create_database_engine, session_factory
from core.models import Base
from db_safety import require_test_database_name
from job_catalog.models import CanonicalJob, JobSource, JobSourceObservation
from sqlalchemy import insert, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker


@pytest.fixture
def catalog_constraint_sessions() -> Iterator[sessionmaker[Session]]:
    settings = get_settings()
    require_test_database_name(settings.database.name)
    engine = create_database_engine(settings)
    migrated = os.environ.get("M03_F01_TEST_MIGRATED_SCHEMA") == "1"
    try:
        with engine.connect() as connection:
            require_test_database_name(
                connection.execute(text("SELECT current_database()")).scalar_one()
            )
            if migrated:
                assert (
                    connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
                    == "c13d7b092efa"
                )
        if not migrated:
            Base.metadata.create_all(engine)
        yield session_factory(engine)
    finally:
        if not migrated:
            Base.metadata.drop_all(engine)
        engine.dispose()


def test_catalog_migrated_constraints(catalog_constraint_sessions: sessionmaker[Session]) -> None:
    source_id, job_id = uuid.uuid4(), uuid.uuid4()
    now = datetime.now(UTC)
    source = {
        "id": source_id,
        "provider": "greenhouse",
        "board_token": "fixture",
        "allowed_host": "boards-api.greenhouse.io",
        "permission_status": "approved",
        "enabled": True,
        "policy_reference": "synthetic",
        "organization": "Synthetic",
    }
    job = {"id": job_id, "title": "Synthetic", "organization": "Synthetic"}
    observation = {
        "id": uuid.uuid4(),
        "source_id": source_id,
        "canonical_job_id": job_id,
        "external_id": "post",
        "first_seen_at": now,
        "last_seen_at": now,
        "status": "active",
    }
    with catalog_constraint_sessions.begin() as session:
        session.execute(insert(JobSource).values(**source))
        session.execute(insert(CanonicalJob).values(**job))
        session.execute(insert(JobSourceObservation).values(**observation))
        cases = [
            insert(JobSource).values(**{**source, "id": uuid.uuid4()}),
            insert(JobSource).values(**{**source, "id": uuid.uuid4(), "board_token": "../bad"}),
            insert(JobSource).values(
                **{**source, "id": uuid.uuid4(), "board_token": "bad2", "provider": "unknown"}
            ),
            insert(JobSource).values(
                **{
                    **source,
                    "id": uuid.uuid4(),
                    "board_token": "bad3",
                    "permission_status": "revoked",
                }
            ),
            insert(JobSource).values(
                **{**source, "id": uuid.uuid4(), "board_token": "bad4", "requests_per_minute": 0}
            ),
            insert(JobSource).values(
                **{**source, "id": uuid.uuid4(), "board_token": "bad5", "organization": None}
            ),
            insert(JobSource).values(
                **{**source, "id": uuid.uuid4(), "board_token": "bad6", "organization": " "}
            ),
            insert(CanonicalJob).values(**{**job, "id": uuid.uuid4(), "title": " "}),
            insert(CanonicalJob).values(**{**job, "id": uuid.uuid4(), "description": "x" * 16001}),
            insert(JobSourceObservation).values(**{**observation, "id": uuid.uuid4()}),
            insert(JobSourceObservation).values(
                **{**observation, "id": uuid.uuid4(), "external_id": "other"}
            ),
            insert(JobSourceObservation).values(
                **{
                    **observation,
                    "id": uuid.uuid4(),
                    "external_id": "other",
                    "canonical_job_id": uuid.uuid4(),
                }
            ),
            insert(JobSourceObservation).values(
                **{**observation, "id": uuid.uuid4(), "external_id": "other", "status": "invalid"}
            ),
            insert(JobSourceObservation).values(
                **{
                    **observation,
                    "id": uuid.uuid4(),
                    "external_id": "other",
                    "last_seen_at": now - timedelta(seconds=1),
                }
            ),
        ]
        for statement in cases:
            with pytest.raises(IntegrityError), session.begin_nested():
                session.execute(statement)
        with pytest.raises(IntegrityError), session.begin_nested():
            session.execute(
                update(JobSourceObservation)
                .where(JobSourceObservation.id == observation["id"])
                .values(consecutive_misses=-1)
            )
