from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from job_catalog.models import CanonicalJob, JobSource, JobSourceObservation

MatchingStatus = Literal["active", "stale"]


@dataclass(frozen=True, slots=True)
class MatchingJob:
    id: UUID
    title: str
    organization: str
    location: str | None
    description: str | None
    updated_at: datetime
    source_id: UUID
    provider: str
    external_id: str
    source_url: str | None
    first_seen_at: datetime
    last_seen_at: datetime
    source_updated_at: datetime | None
    status: str


class CatalogReadPort(Protocol):
    def list_matching_jobs(
        self, *, status: MatchingStatus, source_id: UUID | None, limit: int
    ) -> tuple[MatchingJob, ...]: ...

    def get_current_job(self, *, job_id: UUID) -> MatchingJob | None: ...

    def get_current_jobs(self, *, job_ids: tuple[UUID, ...]) -> tuple[MatchingJob, ...]: ...


class CatalogMatchingReader:
    def __init__(self, session: Session) -> None:
        self.session = session

    @staticmethod
    def _row(
        job: CanonicalJob, observation: JobSourceObservation, source: JobSource
    ) -> MatchingJob:
        return MatchingJob(
            id=job.id,
            title=job.title,
            organization=job.organization,
            location=job.location,
            description=job.description,
            updated_at=job.updated_at,
            source_id=source.id,
            provider=source.provider,
            external_id=observation.external_id,
            source_url=observation.source_url,
            first_seen_at=observation.first_seen_at,
            last_seen_at=observation.last_seen_at,
            source_updated_at=observation.source_updated_at,
            status=observation.status,
        )

    def list_matching_jobs(
        self, *, status: MatchingStatus, source_id: UUID | None, limit: int
    ) -> tuple[MatchingJob, ...]:
        if not 1 <= limit <= 501:
            raise ValueError("invalid catalog snapshot limit")
        query = self._permitted().where(JobSourceObservation.status == status)
        if source_id is not None:
            query = query.where(JobSourceObservation.source_id == source_id)
        rows = self.session.execute(query.order_by(CanonicalJob.id).limit(limit)).all()
        return tuple(self._row(job, observation, source) for job, observation, source in rows)

    def get_current_job(self, *, job_id: UUID) -> MatchingJob | None:
        row = self.session.execute(self._permitted().where(CanonicalJob.id == job_id)).one_or_none()
        if row is None:
            return None
        job, observation, source = row
        return self._row(job, observation, source)

    def get_current_jobs(self, *, job_ids: tuple[UUID, ...]) -> tuple[MatchingJob, ...]:
        if len(job_ids) > 500:
            raise ValueError("invalid catalog snapshot limit")
        rows = self.session.execute(self._permitted().where(CanonicalJob.id.in_(job_ids))).all()
        return tuple(self._row(job, observation, source) for job, observation, source in rows)

    @staticmethod
    def _permitted() -> Select[CanonicalJob, JobSourceObservation, JobSource]:
        return (
            select(CanonicalJob, JobSourceObservation, JobSource)
            .join(JobSourceObservation, JobSourceObservation.canonical_job_id == CanonicalJob.id)
            .join(JobSource, JobSource.id == JobSourceObservation.source_id)
            .where(
                JobSource.enabled.is_(True),
                JobSource.permission_status == "approved",
                JobSource.policy_reference.is_not(None),
                func.btrim(JobSource.policy_reference) != "",
            )
        )
