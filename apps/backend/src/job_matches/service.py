import hashlib
import hmac
import math
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from candidate_profile.matching import ProfileReadPort, ProfileSnapshotTooLarge
from core.models import AppUser, AuthRateLimitWindow
from job_catalog.matching import CatalogReadPort, MatchingJob, MatchingStatus
from job_matching.domain import (
    CandidateFactInput,
    ConfirmationState,
    FactType,
    JobInput,
    ProfileInput,
    profile_input_fingerprint,
)
from job_matching.scorer import rank_jobs
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from job_matches.cursor import InvalidCursor, decode_cursor, encode_cursor
from job_matches.models import JobMatchItem, JobMatchRun
from job_matches.schemas import (
    CurrentJob,
    MatchCreated,
    MatchDetail,
    MatchItem,
    MatchPage,
    MatchSummary,
)

_FACT_TYPES: dict[str, FactType] = {
    "skill": "skill",
    "experience": "experience",
    "education": "education",
    "certification": "certification",
    "project": "project",
    "work_authorization": "work_authorization",
    "language": "language",
}
_CONFIRMATIONS: dict[str, ConfirmationState] = {
    "unconfirmed": "unconfirmed",
    "candidate_confirmed": "candidate_confirmed",
}


class MatchNotFound(Exception):
    pass


class MatchScopeTooLarge(Exception):
    pass


class MatchRateLimited(Exception):
    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after


def _now(session: Session) -> datetime:
    value = session.scalar(select(func.clock_timestamp()))
    if not isinstance(value, datetime):
        raise TypeError("database clock unavailable")
    return value


def _bound_statements(session: Session) -> None:
    session.execute(
        text(
            "SELECT set_config('statement_timeout', "
            "CASE WHEN setting::integer = 0 THEN '3000' "
            "ELSE LEAST(setting::integer, 3000)::text END, true) "
            "FROM pg_settings WHERE name = 'statement_timeout'"
        )
    )


def _lock_owner(session: Session, owner_user_id: UUID) -> None:
    # FOR NO KEY UPDATE (key_share=True) still serializes match runs per owner. Unlike FOR UPDATE,
    # it does not conflict with the FOR KEY SHARE that owned-row inserts take on app_user while
    # holding the profile lock, which deadlocked against match creation.
    owner = session.scalar(
        select(AppUser.id).where(AppUser.id == owner_user_id).with_for_update(key_share=True)
    )
    if owner is None:
        raise MatchNotFound


class MatchService:
    def __init__(
        self,
        sessions: sessionmaker[Session],
        key: bytes,
        *,
        profile_reader: Callable[[Session], ProfileReadPort],
        catalog_reader: Callable[[Session], CatalogReadPort],
    ) -> None:
        self.sessions = sessions
        self.key = key
        self.profile_reader = profile_reader
        self.catalog_reader = catalog_reader

    def _claim_rate(self, owner_user_id: UUID) -> None:
        with self.sessions.begin() as session:
            _bound_statements(session)
            _lock_owner(session, owner_user_id)
            now = _now(session)
            rate_key = hmac.new(
                self.key, b"job-match-rate-v1:" + owner_user_id.bytes, hashlib.sha256
            ).digest()
            rate = session.get(AuthRateLimitWindow, rate_key, with_for_update=True)
            if rate is not None and rate.window_started_at + timedelta(seconds=10) > now:
                seconds = (rate.window_started_at + timedelta(seconds=10) - now).total_seconds()
                raise MatchRateLimited(max(1, math.ceil(seconds)))
            if rate is None:
                session.add(
                    AuthRateLimitWindow(
                        key_digest=rate_key,
                        window_started_at=now,
                        expires_at=now + timedelta(seconds=10),
                        request_count=1,
                    )
                )
            else:
                rate.window_started_at = now
                rate.expires_at = now + timedelta(seconds=10)
                rate.request_count = 1

    def create(
        self, *, owner_user_id: UUID, status: MatchingStatus, source_id: UUID | None
    ) -> MatchCreated:
        self._claim_rate(owner_user_id)
        with self.sessions.begin() as session:
            _bound_statements(session)
            _lock_owner(session, owner_user_id)
            now = _now(session)
            active = session.scalars(
                select(JobMatchRun.expires_at)
                .where(JobMatchRun.owner_user_id == owner_user_id, JobMatchRun.expires_at > now)
                .order_by(JobMatchRun.expires_at)
                .limit(10)
            ).all()
            if len(active) >= 10:
                raise MatchRateLimited(max(1, math.ceil((active[0] - now).total_seconds())))
            try:
                profile = self.profile_reader(session).read_matching_profile(
                    owner_user_id=owner_user_id
                )
            except ProfileSnapshotTooLarge as error:
                raise MatchScopeTooLarge from error
            if profile is None:
                raise MatchNotFound
            jobs = self.catalog_reader(session).list_matching_jobs(
                status=status, source_id=source_id, limit=501
            )
            if len(jobs) > 500:
                raise MatchScopeTooLarge
            candidate = ProfileInput(
                profile_id=profile.id,
                location_country=profile.location_country,
                requires_visa_sponsorship=profile.requires_visa_sponsorship,
                facts=tuple(
                    CandidateFactInput(
                        fact_id=fact.id,
                        fact_type=_FACT_TYPES[fact.fact_type],
                        label=fact.label,
                        detail=fact.detail,
                        confirmation_state=_CONFIRMATIONS[fact.confirmation_state],
                        evidence_ids=fact.evidence_ids,
                    )
                    for fact in profile.facts
                ),
            )
            ranked = rank_jobs(
                candidate,
                tuple(JobInput(job.id, job.description, status=status) for job in jobs),
            )
            run_id = uuid4()
            expires_at = now + timedelta(hours=24)
            session.add(
                JobMatchRun(
                    id=run_id,
                    owner_user_id=owner_user_id,
                    profile_id=profile.id,
                    rubric_version="v1",
                    filter_status=status,
                    source_id=source_id,
                    created_at=now,
                    expires_at=expires_at,
                    result_count=len(ranked),
                    profile_fingerprint=profile_input_fingerprint(candidate),
                )
            )
            session.flush()
            for entry in ranked:
                evaluation = entry.evaluation
                summary = MatchSummary.model_validate(
                    {
                        "mandatory_coverage": asdict(evaluation.mandatory_coverage),
                        "preferred_coverage": asdict(evaluation.preferred_coverage),
                        "unknown_priority_count": evaluation.unknown_priority_count,
                        "findings": [asdict(item) for item in evaluation.findings],
                    }
                )
                if len(summary.model_dump_json().encode("utf-8")) > 60000:
                    raise MatchScopeTooLarge
                session.add(
                    JobMatchItem(
                        run_id=run_id,
                        owner_user_id=owner_user_id,
                        canonical_job_id=evaluation.canonical_job_id,
                        rank=entry.rank,
                        eligibility=evaluation.eligibility,
                        snapshot_status=evaluation.status,
                        summary=summary.model_dump(mode="json"),
                    )
                )
            return MatchCreated(
                run_id=run_id,
                rubric_version="v1",
                created_at=now,
                expires_at=expires_at,
                count=len(ranked),
                next_after=None,
            )

    @staticmethod
    def _run(session: Session, owner_user_id: UUID, run_id: UUID) -> JobMatchRun:
        run = session.scalar(
            select(JobMatchRun).where(
                JobMatchRun.id == run_id,
                JobMatchRun.owner_user_id == owner_user_id,
                JobMatchRun.expires_at > func.clock_timestamp(),
            )
        )
        if run is None:
            raise MatchNotFound
        return run

    @staticmethod
    def _item(item: JobMatchItem, current: MatchingJob) -> MatchItem:
        current_job = CurrentJob.model_validate(asdict(current))
        return MatchItem.model_validate(
            {
                "job_id": item.canonical_job_id,
                "rank": item.rank,
                "eligibility": item.eligibility,
                "snapshot_status": item.snapshot_status,
                "current_job": current_job,
                "analysis": MatchSummary.model_validate(item.summary),
            }
        )

    def list_items(
        self, *, owner_user_id: UUID, run_id: UUID, after: str | None, limit: int
    ) -> MatchPage:
        with self.sessions() as session:
            _bound_statements(session)
            self._run(session, owner_user_id, run_id)
            try:
                rank = decode_cursor(after, run_id, self.key) if after is not None else 0
            except InvalidCursor as error:
                raise MatchNotFound from error
            if (
                rank
                and session.scalar(
                    select(JobMatchItem.rank).where(
                        JobMatchItem.run_id == run_id,
                        JobMatchItem.owner_user_id == owner_user_id,
                        JobMatchItem.rank == rank,
                    )
                )
                is None
            ):
                raise MatchNotFound
            rows = session.scalars(
                select(JobMatchItem)
                .where(
                    JobMatchItem.run_id == run_id,
                    JobMatchItem.owner_user_id == owner_user_id,
                    JobMatchItem.rank > rank,
                )
                .order_by(JobMatchItem.rank)
                .limit(500)
            ).all()
            current_jobs = self.catalog_reader(session).get_current_jobs(
                job_ids=tuple(item.canonical_job_id for item in rows)
            )
            current_by_id = {job.id: job for job in current_jobs}
            visible = [item for item in rows if item.canonical_job_id in current_by_id]
            next_after = (
                encode_cursor(run_id, visible[limit - 1].rank, self.key)
                if len(visible) > limit
                else None
            )
            return MatchPage(
                items=[
                    self._item(item, current_by_id[item.canonical_job_id])
                    for item in visible[:limit]
                ],
                next_after=next_after,
            )

    def detail(self, *, owner_user_id: UUID, run_id: UUID, job_id: UUID) -> MatchDetail:
        with self.sessions() as session:
            _bound_statements(session)
            run = self._run(session, owner_user_id, run_id)
            item = session.scalar(
                select(JobMatchItem).where(
                    JobMatchItem.run_id == run_id,
                    JobMatchItem.owner_user_id == owner_user_id,
                    JobMatchItem.canonical_job_id == job_id,
                )
            )
            if item is None:
                raise MatchNotFound
            current = self.catalog_reader(session).get_current_job(job_id=job_id)
            if current is None:
                raise MatchNotFound
            return MatchDetail(
                run_id=run.id,
                rubric_version="v1",
                expires_at=run.expires_at,
                item=self._item(item, current),
            )


def cleanup_expired(session: Session, *, batch_size: int) -> int:
    if not 1 <= batch_size <= 500:
        raise ValueError("invalid cleanup batch size")
    _bound_statements(session)
    ids = session.scalars(
        select(JobMatchRun.id)
        .where(JobMatchRun.expires_at <= func.clock_timestamp())
        .order_by(JobMatchRun.expires_at, JobMatchRun.id)
        .limit(batch_size)
        .with_for_update(skip_locked=True)
    ).all()
    if ids:
        session.execute(delete(JobMatchItem).where(JobMatchItem.run_id.in_(ids)))
        session.execute(delete(JobMatchRun).where(JobMatchRun.id.in_(ids)))
    return len(ids)
