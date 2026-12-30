import os
import uuid
from collections.abc import Iterator

import pytest
from core.config import get_settings
from core.database import create_database_engine, session_factory
from core.models import AppUser, Base, CandidateFact, CandidateProfile, EvidenceRecord
from db_safety import require_test_database_name
from sqlalchemy import insert, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker


@pytest.fixture
def profile_constraint_sessions() -> Iterator[sessionmaker[Session]]:
    settings = get_settings()
    require_test_database_name(settings.database.name)
    engine = create_database_engine(settings)
    migrated = os.environ.get("M02_F03A_TEST_MIGRATED_SCHEMA") == "1"
    try:
        with engine.connect() as connection:
            require_test_database_name(
                connection.execute(text("SELECT current_database()")).scalar_one()
            )
            if migrated:
                assert connection.execute(
                    text("SELECT version_num FROM alembic_version")
                ).scalar_one() == ("f03a24c1b895")
        if not migrated:
            Base.metadata.create_all(engine)
        yield session_factory(engine)
    finally:
        if not migrated:
            Base.metadata.drop_all(engine)
        engine.dispose()


def test_profile_database_rejects_invalid_vocabulary_and_confirmation(
    profile_constraint_sessions: sessionmaker[Session],
) -> None:
    owner = uuid.uuid4()
    profile = uuid.uuid4()
    with profile_constraint_sessions.begin() as session:
        session.add(AppUser(id=owner, email="synthetic@local.test", email_verified=True))
        session.flush()
        session.add(CandidateProfile(id=profile, owner_user_id=owner))
        session.flush()
        fact = {
            "owner_user_id": owner,
            "profile_id": profile,
            "fact_type": "skill",
            "label": "Synthetic",
            "provenance": "candidate_entered",
        }
        evidence = {
            "owner_user_id": owner,
            "profile_id": profile,
            "evidence_type": "project_ref",
            "title": "Synthetic",
        }
        cases = [
            insert(CandidateFact).values(**{**fact, "fact_type": "unknown"}),
            insert(CandidateFact).values(**{**fact, "label": "  "}),
            insert(CandidateFact).values(**{**fact, "provenance": "unknown"}),
            insert(CandidateFact).values(**{**fact, "confirmation_state": "candidate_confirmed"}),
            insert(EvidenceRecord).values(**{**evidence, "evidence_type": "unknown"}),
            insert(EvidenceRecord).values(**{**evidence, "title": ""}),
            insert(EvidenceRecord).values(**{**evidence, "reference_url": "file://local"}),
        ]
        for statement in cases:
            with pytest.raises(IntegrityError), session.begin_nested():
                session.execute(statement)
