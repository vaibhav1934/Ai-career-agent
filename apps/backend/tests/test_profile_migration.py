import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from core.config import get_settings
from core.database import create_database_engine
from db_safety import require_test_database_name
from sqlalchemy import inspect, text

pytestmark = pytest.mark.skipif(
    os.environ.get("M02_F03A_MIGRATION_CASES") != "1",
    reason="requires the dedicated disposable migration-cases database",
)

BACKEND = Path(__file__).resolve().parents[1]


def _alembic(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed executable and test-controlled Alembic arguments
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", *arguments],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("table", ["candidate_fact", "evidence_record"])
def test_nonempty_structural_rows_abort_without_modification(table: str) -> None:
    settings = get_settings()
    require_test_database_name(settings.database.name)
    if settings.database.name != "m02_f03a_migration_cases_pytest":
        pytest.fail(
            "migration cases require the dedicated m02_f03a_migration_cases_pytest database"
        )
    engine = create_database_engine(settings)
    try:
        with engine.connect() as connection:
            require_test_database_name(
                connection.execute(text("SELECT current_database()")).scalar_one()
            )
            tables = set(inspect(connection).get_table_names())
            assert not (tables - {"alembic_version"})
            if "alembic_version" in tables:
                assert (
                    connection.execute(text("SELECT count(*) FROM alembic_version")).scalar_one()
                    == 0
                )

        assert _alembic("upgrade", "a60f2f13d7c9").returncode == 0
        owner, profile, resource = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO app_user (id, email, email_verified, status) "
                    "VALUES (:id, 'synthetic@local.test', true, 'active')"
                ),
                {"id": owner},
            )
            connection.execute(
                text("INSERT INTO candidate_profile (id, owner_user_id) VALUES (:id, :owner)"),
                {"id": profile, "owner": owner},
            )
            if table == "candidate_fact":
                statement = text(
                    "INSERT INTO candidate_fact (id, profile_id, owner_user_id) "
                    "VALUES (:id, :profile, :owner)"
                )
            else:
                statement = text(
                    "INSERT INTO evidence_record (id, profile_id, owner_user_id) "
                    "VALUES (:id, :profile, :owner)"
                )
            connection.execute(statement, {"id": resource, "profile": profile, "owner": owner})

        failed = _alembic("upgrade", "head")
        assert failed.returncode != 0
        with engine.begin() as connection:
            assert connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one() == ("a60f2f13d7c9")
            assert "fact_type" not in {
                column["name"] for column in inspect(connection).get_columns("candidate_fact")
            }
            if table == "candidate_fact":
                count_statement = text("SELECT count(*) FROM candidate_fact WHERE id = :id")
                delete_statement = text("DELETE FROM candidate_fact WHERE id = :id")
            else:
                count_statement = text("SELECT count(*) FROM evidence_record WHERE id = :id")
                delete_statement = text("DELETE FROM evidence_record WHERE id = :id")
            assert connection.execute(count_statement, {"id": resource}).scalar_one() == 1
            connection.execute(delete_statement, {"id": resource})

        assert _alembic("upgrade", "head").returncode == 0
        assert _alembic("downgrade", "a60f2f13d7c9").returncode == 0
        with engine.connect() as connection:
            assert (
                connection.execute(
                    text("SELECT count(*) FROM candidate_profile WHERE id = :id"), {"id": profile}
                ).scalar_one()
                == 1
            )
        assert _alembic("downgrade", "base").returncode == 0
    finally:
        engine.dispose()
