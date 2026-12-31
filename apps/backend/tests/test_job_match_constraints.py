import os
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from core.config import get_settings
from core.database import create_database_engine, session_factory
from core.models import AppUser, Base, CandidateProfile
from db_safety import require_test_database_name
from job_catalog.models import CanonicalJob
from job_matches.models import JobMatchItem, JobMatchRun
from sqlalchemy import delete, insert, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker


@pytest.fixture
def match_constraint_sessions() -> Iterator[sessionmaker[Session]]:
    settings = get_settings()
    require_test_database_name(settings.database.name)
    engine = create_database_engine(settings)
    migrated = os.environ.get("M04_F02_TEST_MIGRATED_SCHEMA") == "1"
    try:
        with engine.connect() as connection:
            require_test_database_name(
                connection.execute(text("SELECT current_database()")).scalar_one()
            )
            if migrated:
                assert (
                    connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
                    == "3a1cbe40f264"
                )
        if not migrated:
            Base.metadata.create_all(engine)
        yield session_factory(engine)
    finally:
        if not migrated:
            Base.metadata.drop_all(engine)
        engine.dispose()


def test_match_snapshot_constraints(match_constraint_sessions: sessionmaker[Session]) -> None:
    owner, other, profile, job, second_job, run = (uuid.uuid4() for _ in range(6))
    now = datetime.now(UTC)
    run_values = {
        "id": run,
        "owner_user_id": owner,
        "profile_id": profile,
        "rubric_version": "v1",
        "filter_status": "active",
        "created_at": now,
        "expires_at": now + timedelta(hours=24),
        "result_count": 1,
        "profile_fingerprint": "0" * 64,
    }
    item_values = {
        "run_id": run,
        "owner_user_id": owner,
        "canonical_job_id": job,
        "rank": 1,
        "eligibility": "unknown",
        "snapshot_status": "active",
        "summary": {},
    }
    with match_constraint_sessions() as session:
        session.execute(
            insert(AppUser),
            [
                {"id": owner, "email": "one@local.test", "email_verified": True},
                {"id": other, "email": "two@local.test", "email_verified": True},
            ],
        )
        session.execute(insert(CandidateProfile).values(id=profile, owner_user_id=owner))
        session.execute(
            insert(CanonicalJob),
            [
                {"id": job, "title": "Synthetic", "organization": "Synthetic"},
                {"id": second_job, "title": "Synthetic", "organization": "Synthetic"},
            ],
        )
        session.execute(insert(JobMatchRun).values(**run_values))
        session.execute(insert(JobMatchItem).values(**item_values))
        cases = [
            insert(JobMatchRun).values(
                **{**run_values, "id": uuid.uuid4(), "owner_user_id": other}
            ),
            insert(JobMatchRun).values(
                **{**run_values, "id": uuid.uuid4(), "rubric_version": "v2"}
            ),
            insert(JobMatchRun).values(
                **{**run_values, "id": uuid.uuid4(), "filter_status": "removed"}
            ),
            insert(JobMatchRun).values(**{**run_values, "id": uuid.uuid4(), "result_count": 501}),
            insert(JobMatchRun).values(**{**run_values, "id": uuid.uuid4(), "expires_at": now}),
            insert(JobMatchRun).values(
                **{**run_values, "id": uuid.uuid4(), "profile_fingerprint": "bad"}
            ),
            insert(JobMatchItem).values(
                **{**item_values, "owner_user_id": other, "canonical_job_id": second_job, "rank": 2}
            ),
            insert(JobMatchItem).values(
                **{**item_values, "canonical_job_id": uuid.uuid4(), "rank": 2}
            ),
            insert(JobMatchItem).values(**item_values),
            insert(JobMatchItem).values(**{**item_values, "canonical_job_id": second_job}),
            insert(JobMatchItem).values(
                **{**item_values, "canonical_job_id": second_job, "rank": 0}
            ),
            insert(JobMatchItem).values(
                **{
                    **item_values,
                    "canonical_job_id": second_job,
                    "rank": 2,
                    "eligibility": "invalid",
                }
            ),
            insert(JobMatchItem).values(
                **{
                    **item_values,
                    "canonical_job_id": second_job,
                    "rank": 2,
                    "snapshot_status": "removed",
                }
            ),
            insert(JobMatchItem).values(
                **{**item_values, "canonical_job_id": second_job, "rank": 2, "summary": []}
            ),
            insert(JobMatchItem).values(
                **{
                    **item_values,
                    "canonical_job_id": second_job,
                    "rank": 2,
                    "summary": {"x": "x" * 65536},
                }
            ),
            delete(CandidateProfile).where(CandidateProfile.id == profile),
            delete(JobMatchRun).where(JobMatchRun.id == run),
            delete(CanonicalJob).where(CanonicalJob.id == job),
        ]
        for statement in cases:
            with pytest.raises(IntegrityError), session.begin_nested():
                session.execute(statement)
        session.rollback()
