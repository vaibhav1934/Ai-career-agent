import logging
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from time import monotonic
from uuid import UUID

from core.database import database_deadline
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from job_catalog import repository
from job_catalog.domain import FixtureJob, validate_batch
from job_catalog.egress import EgressFailure
from job_catalog.greenhouse import fetch_snapshot
from job_catalog.models import CanonicalJob, JobSource, JobSourceObservation

CatalogRow = tuple[CanonicalJob, JobSourceObservation, JobSource]
_GLOBAL_RUN_LOCK_NAMESPACE = 1295201075
_LOG = logging.getLogger(__name__)


def _source_lock_key(source_id: UUID) -> int:
    value = (source_id.int >> 64) ^ (source_id.int & ((1 << 64) - 1))
    return value - (1 << 64) if value >= (1 << 63) else value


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
            session.execute(
                text("SELECT pg_advisory_xact_lock(:key)"), {"key": _source_lock_key(source_id)}
            )
            repository.lock_permitted_source(session, source_id)
            now = datetime.now(UTC)
            for item in batch.jobs:
                repository.upsert_job(session, source_id, item, now)
        return IngestionResult(len(batch.jobs), batch.rejected_url_count)

    def ingest_greenhouse(self, source_id: UUID) -> IngestionResult:
        deadline = monotonic() + 20.0
        engine = self.sessions.kw.get("bind")
        if not isinstance(engine, Engine):
            raise TypeError("catalog session factory requires an engine")
        with database_deadline(deadline), engine.connect() as connection:
            try:
                global_lock = connection.scalar(
                    text("SELECT pg_try_advisory_lock(:namespace, 0)"),
                    {"namespace": _GLOBAL_RUN_LOCK_NAMESPACE},
                )
                if not global_lock:
                    raise repository.CatalogConflict
                source_lock = connection.scalar(
                    text("SELECT pg_try_advisory_lock(:key)"), {"key": _source_lock_key(source_id)}
                )
                if not source_lock:
                    raise repository.CatalogConflict
                backend_pid = connection.scalar(text("SELECT pg_backend_pid()"))
                connection.commit()
                with connection.begin(), Session(bind=connection) as session, session.begin():
                    remaining_ms = int((deadline - monotonic()) * 1000)
                    if remaining_ms <= 0:
                        raise EgressFailure("ingestion deadline exceeded")
                    session.execute(
                        text("SELECT set_config('statement_timeout', :timeout, true)"),
                        {"timeout": str(remaining_ms)},
                    )
                    source = repository.lock_permitted_source(session, source_id)
                    now = session.scalar(text("SELECT clock_timestamp()"))
                    if not isinstance(now, datetime):
                        raise TypeError("database clock unavailable")
                    if (
                        source.last_request_at is not None
                        and now < source.last_request_at + timedelta(seconds=60)
                    ):
                        raise repository.CatalogConflict
                    source.last_request_at = now
                    token = source.board_token
                    organization = source.organization
                    policy = source.policy_reference
                    session.flush()
                if organization is None:
                    raise repository.SourceNotPermitted
                batch = fetch_snapshot(token, organization, deadline)
                if monotonic() >= deadline:
                    raise EgressFailure("ingestion deadline exceeded")
                with connection.begin(), Session(bind=connection) as session, session.begin():
                    if connection.invalidated:
                        raise repository.CatalogConflict
                    remaining_ms = int((deadline - monotonic()) * 1000)
                    if remaining_ms <= 0:
                        raise EgressFailure("ingestion deadline exceeded")
                    session.execute(
                        text("SELECT set_config('statement_timeout', :timeout, true)"),
                        {"timeout": str(remaining_ms)},
                    )
                    lock_held = session.scalar(
                        text(
                            "SELECT count(*) = 2 FROM pg_locks "
                            "WHERE pid = pg_backend_pid() AND locktype = 'advisory' AND granted "
                            "AND ((objsubid = 2 AND classid::bigint = :namespace "
                            "AND objid::bigint = 0) OR "
                            "(objsubid = 1 AND classid::bigint = :high "
                            "AND objid::bigint = :low))"
                        ),
                        {
                            "namespace": _GLOBAL_RUN_LOCK_NAMESPACE,
                            "high": (_source_lock_key(source_id) >> 32) & 0xFFFFFFFF,
                            "low": _source_lock_key(source_id) & 0xFFFFFFFF,
                        },
                    )
                    if (
                        not lock_held
                        or session.scalar(text("SELECT pg_backend_pid()")) != backend_pid
                    ):
                        raise repository.CatalogConflict
                    source = repository.lock_permitted_source(session, source_id)
                    if (
                        source.board_token != token
                        or source.organization != organization
                        or source.policy_reference != policy
                    ):
                        raise repository.SourceNotPermitted
                    now = session.scalar(text("SELECT clock_timestamp()"))
                    if not isinstance(now, datetime):
                        raise TypeError("database clock unavailable")
                    for item in batch.jobs:
                        repository.upsert_job(session, source_id, item, now)
                    repository.reconcile_missing(
                        session, source_id, [item.external_id for item in batch.jobs]
                    )
                    session.flush()
                    if monotonic() >= deadline:
                        raise EgressFailure("ingestion deadline exceeded")
                return IngestionResult(len(batch.jobs), batch.rejected_url_count)
            finally:
                active_error = sys.exception()
                try:
                    if connection.in_transaction():
                        connection.rollback()
                    connection.execute(text("SELECT pg_advisory_unlock_all()"))
                    connection.commit()
                except SQLAlchemyError:
                    _LOG.warning("Advisory lock cleanup failed; invalidating connection")
                    try:
                        connection.invalidate()
                    except SQLAlchemyError:
                        _LOG.warning("Advisory lock connection invalidation failed")
                        if active_error is None:
                            raise
                    if active_error is None:
                        raise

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
