import os
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from core.config import get_settings
from core.database import create_database_engine, session_factory
from core.models import (
    AppUser,
    Base,
    CandidateFact,
    CandidateProfile,
    EvidenceRecord,
    ExternalIdentity,
    FactEvidence,
)
from db_safety import require_test_database_name
from sqlalchemy import Engine, insert, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.sql import Executable

_M02_F02_REVISION = "a60f2f13d7c9"


@pytest.fixture
def ownership_sessions() -> Iterator[tuple[Engine, sessionmaker[Session]]]:
    settings = get_settings()
    require_test_database_name(settings.database.name)
    engine = create_database_engine(settings)
    migrated_schema = os.environ.get("M02_F02_TEST_MIGRATED_SCHEMA") == "1"
    try:
        with engine.connect() as connection:
            database_name: str = connection.execute(text("SELECT current_database()")).scalar_one()
            require_test_database_name(database_name)
            if migrated_schema:
                tables = set(inspect(connection).get_table_names())
                assert {
                    "candidate_profile",
                    "candidate_fact",
                    "evidence_record",
                    "fact_evidence",
                } <= tables
                assert (
                    connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
                    == _M02_F02_REVISION
                )
        if not migrated_schema:
            Base.metadata.create_all(engine)
        yield engine, session_factory(engine)
    finally:
        if not migrated_schema:
            Base.metadata.drop_all(engine)
        engine.dispose()


def _assert_constraint_violation(
    session: Session,
    statement: Executable,
    *,
    sqlstate: str,
    constraint_name: str,
) -> None:
    with pytest.raises(IntegrityError) as raised, session.begin_nested():
        session.execute(statement)
    original = raised.value.orig
    assert getattr(original, "sqlstate", None) == sqlstate
    diagnostic = getattr(original, "diag", None)
    assert getattr(diagnostic, "constraint_name", None) == constraint_name


def test_postgres_rejects_duplicate_identity_and_cross_owner_relationships(
    ownership_sessions: tuple[Engine, sessionmaker[Session]],
) -> None:
    _, sessions = ownership_sessions
    now = datetime.now(UTC)
    owner_a = uuid.uuid4()
    owner_b = uuid.uuid4()
    profile_a = uuid.uuid4()
    profile_b = uuid.uuid4()
    fact_a = uuid.uuid4()
    fact_b = uuid.uuid4()
    evidence_a = uuid.uuid4()
    evidence_b = uuid.uuid4()

    with sessions.begin() as session:
        session.add_all(
            [
                AppUser(
                    id=owner_a,
                    email="owner-a@local.test",
                    email_verified=True,
                    status="active",
                    created_at=now,
                    updated_at=now,
                ),
                AppUser(
                    id=owner_b,
                    email="owner-b@local.test",
                    email_verified=True,
                    status="active",
                    created_at=now,
                    updated_at=now,
                ),
            ]
        )
        session.flush()
        session.add(
            ExternalIdentity(
                user_id=owner_a,
                issuer="https://issuer.local.test",
                subject="shared-subject",
            )
        )
        session.flush()
        _assert_constraint_violation(
            session,
            insert(ExternalIdentity).values(
                user_id=owner_b,
                issuer="https://issuer.local.test",
                subject="shared-subject",
            ),
            sqlstate="23505",
            constraint_name="uq_external_identity_issuer_subject",
        )

        session.add_all(
            [
                CandidateProfile(id=profile_a, owner_user_id=owner_a),
                CandidateProfile(id=profile_b, owner_user_id=owner_b),
            ]
        )
        session.flush()
        _assert_constraint_violation(
            session,
            insert(CandidateProfile).values(
                id=uuid.uuid4(),
                owner_user_id=owner_a,
            ),
            sqlstate="23505",
            constraint_name="uq_candidate_profile_owner_user_id",
        )

        session.add_all(
            [
                CandidateFact(id=fact_a, profile_id=profile_a, owner_user_id=owner_a),
                CandidateFact(id=fact_b, profile_id=profile_b, owner_user_id=owner_b),
                EvidenceRecord(id=evidence_a, profile_id=profile_a, owner_user_id=owner_a),
                EvidenceRecord(id=evidence_b, profile_id=profile_b, owner_user_id=owner_b),
                FactEvidence(
                    fact_id=fact_a,
                    evidence_id=evidence_a,
                    owner_user_id=owner_a,
                ),
            ]
        )
        session.flush()

        _assert_constraint_violation(
            session,
            insert(CandidateFact).values(
                id=uuid.uuid4(),
                profile_id=profile_a,
                owner_user_id=owner_b,
            ),
            sqlstate="23503",
            constraint_name="fk_candidate_fact_profile_owner",
        )
        _assert_constraint_violation(
            session,
            insert(EvidenceRecord).values(
                id=uuid.uuid4(),
                profile_id=profile_a,
                owner_user_id=owner_b,
            ),
            sqlstate="23503",
            constraint_name="fk_evidence_record_profile_owner",
        )
        _assert_constraint_violation(
            session,
            insert(FactEvidence).values(
                fact_id=fact_a,
                evidence_id=evidence_b,
                owner_user_id=owner_a,
            ),
            sqlstate="23503",
            constraint_name="fk_fact_evidence_evidence_owner",
        )
        _assert_constraint_violation(
            session,
            insert(FactEvidence).values(
                fact_id=fact_b,
                evidence_id=evidence_a,
                owner_user_id=owner_a,
            ),
            sqlstate="23503",
            constraint_name="fk_fact_evidence_fact_owner",
        )
