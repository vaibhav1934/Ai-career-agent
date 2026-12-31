from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import case, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from job_catalog.domain import FixtureJob
from job_catalog.models import CanonicalJob, JobSource, JobSourceObservation


class SourceNotPermitted(Exception):
    pass


class CatalogConflict(Exception):
    pass


def lock_permitted_source(session: Session, source_id: UUID) -> JobSource:
    source = session.scalar(select(JobSource).where(JobSource.id == source_id).with_for_update())
    if (
        source is None
        or not source.enabled
        or source.permission_status != "approved"
        or source.policy_reference is None
        or not source.policy_reference.strip()
        or source.organization is None
        or not source.organization.strip()
    ):
        raise SourceNotPermitted
    return source


def upsert_job(session: Session, source_id: UUID, item: FixtureJob, now: datetime) -> None:
    observation = session.scalar(
        select(JobSourceObservation).where(
            JobSourceObservation.source_id == source_id,
            JobSourceObservation.external_id == item.external_id,
        )
    )
    if observation is None:
        new_job = CanonicalJob(
            id=uuid4(),
            title=item.title,
            organization=item.organization,
            location=item.location,
            description=item.description,
        )
        session.add(new_job)
        session.flush()
        inserted = session.scalar(
            insert(JobSourceObservation)
            .values(
                id=uuid4(),
                source_id=source_id,
                canonical_job_id=new_job.id,
                external_id=item.external_id,
                source_url=item.source_url,
                first_seen_at=now,
                last_seen_at=now,
                source_updated_at=item.source_updated_at,
                status="active",
            )
            .on_conflict_do_nothing(index_elements=["source_id", "external_id"])
            .returning(JobSourceObservation.id)
        )
        if inserted is None:
            raise CatalogConflict
        return
    job = session.get(CanonicalJob, observation.canonical_job_id)
    if job is None:
        raise CatalogConflict
    job.title = item.title
    job.organization = item.organization
    job.location = item.location
    job.description = item.description
    job.updated_at = max(job.updated_at, now)
    observation.source_url = item.source_url
    observation.source_updated_at = item.source_updated_at
    observation.last_seen_at = max(observation.last_seen_at, now)
    observation.status = "active"
    observation.consecutive_misses = 0


def reconcile_missing(session: Session, source_id: UUID, observed_ids: list[str]) -> None:
    observation = JobSourceObservation
    session.execute(
        update(observation)
        .where(
            observation.source_id == source_id,
            observation.external_id.not_in(observed_ids),
        )
        .values(
            consecutive_misses=observation.consecutive_misses + 1,
            status=case(
                (
                    or_(
                        observation.status == "removed",
                        observation.consecutive_misses + 1 >= 3,
                    ),
                    "removed",
                ),
                else_="stale",
            ),
        )
    )


def list_jobs(
    session: Session, *, limit: int, after: UUID | None, source_id: UUID | None, status: str
) -> list[tuple[CanonicalJob, JobSourceObservation, JobSource]]:
    statement = (
        select(CanonicalJob, JobSourceObservation, JobSource)
        .join(JobSourceObservation, JobSourceObservation.canonical_job_id == CanonicalJob.id)
        .join(JobSource, JobSource.id == JobSourceObservation.source_id)
        .where(
            JobSourceObservation.status == status,
            JobSource.enabled.is_(True),
            JobSource.permission_status == "approved",
            JobSource.policy_reference.is_not(None),
            func.btrim(JobSource.policy_reference) != "",
        )
        .order_by(CanonicalJob.id)
        .limit(limit)
    )
    if after is not None:
        statement = statement.where(CanonicalJob.id > after)
    if source_id is not None:
        statement = statement.where(JobSourceObservation.source_id == source_id)
    return [(job, observation, source) for job, observation, source in session.execute(statement)]


def get_job(
    session: Session, job_id: UUID
) -> tuple[CanonicalJob, JobSourceObservation, JobSource] | None:
    row = session.execute(
        select(CanonicalJob, JobSourceObservation, JobSource)
        .join(JobSourceObservation, JobSourceObservation.canonical_job_id == CanonicalJob.id)
        .join(JobSource, JobSource.id == JobSourceObservation.source_id)
        .where(
            CanonicalJob.id == job_id,
            JobSource.enabled.is_(True),
            JobSource.permission_status == "approved",
            JobSource.policy_reference.is_not(None),
            func.btrim(JobSource.policy_reference) != "",
        )
    ).one_or_none()
    if row is None:
        return None
    job, observation, source = row
    return job, observation, source
