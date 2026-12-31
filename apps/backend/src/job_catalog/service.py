from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session, sessionmaker

from job_catalog import repository
from job_catalog.domain import FixtureJob, validate_batch
from job_catalog.models import CanonicalJob, JobSource, JobSourceObservation

CatalogRow = tuple[CanonicalJob, JobSourceObservation, JobSource]


@dataclass(frozen=True)
class IngestionResult:
    processed_count: int
    rejected_url_count: int


class CatalogService:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self.sessions = sessions

    def ingest_fixture(self, source_id: UUID, jobs: list[FixtureJob]) -> IngestionResult:
        batch = validate_batch(jobs)
        with self.sessions.begin() as session:
            repository.lock_permitted_source(session, source_id)
            now = datetime.now(UTC)
            for item in batch.jobs:
                repository.upsert_job(session, source_id, item, now)
        return IngestionResult(len(batch.jobs), batch.rejected_url_count)

    def list_jobs(
        self, *, limit: int, after: UUID | None, source_id: UUID | None, status: str
    ) -> tuple[list[CatalogRow], UUID | None]:
        with self.sessions() as session:
            rows = repository.list_jobs(
                session, limit=limit + 1, after=after, source_id=source_id, status=status
            )
            next_after = rows[limit - 1][0].id if len(rows) > limit else None
            return rows[:limit], next_after

    def get_job(self, job_id: UUID) -> CatalogRow | None:
        with self.sessions() as session:
            return repository.get_job(session, job_id)
