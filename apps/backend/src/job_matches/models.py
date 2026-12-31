import uuid
from datetime import datetime

from core.models import Base
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column


class JobMatchRun(Base):
    __tablename__ = "job_match_run"
    __table_args__ = (
        UniqueConstraint("id", "owner_user_id", name="uq_job_match_run_id_owner"),
        ForeignKeyConstraint(
            ["profile_id", "owner_user_id"],
            ["candidate_profile.id", "candidate_profile.owner_user_id"],
            name="fk_job_match_run_profile_owner",
            ondelete="RESTRICT",
        ),
        CheckConstraint("rubric_version = 'v1'", name="ck_job_match_run_rubric"),
        CheckConstraint("filter_status IN ('active', 'stale')", name="ck_job_match_run_status"),
        CheckConstraint("result_count BETWEEN 0 AND 500", name="ck_job_match_run_count"),
        CheckConstraint(
            "expires_at = created_at + interval '24 hours'", name="ck_job_match_run_expiry"
        ),
        CheckConstraint(
            "profile_fingerprint ~ '^[0-9a-f]{64}$'", name="ck_job_match_run_fingerprint"
        ),
        Index("ix_job_match_run_owner_expiry_id", "owner_user_id", "expires_at", "id"),
        Index("ix_job_match_run_expiry_id", "expires_at", "id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    profile_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(16), nullable=False)
    filter_status: Mapped[str] = mapped_column(String(16), nullable=False)
    source_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    result_count: Mapped[int] = mapped_column(Integer, nullable=False)
    profile_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)


class JobMatchItem(Base):
    __tablename__ = "job_match_item"
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "owner_user_id"],
            ["job_match_run.id", "job_match_run.owner_user_id"],
            name="fk_job_match_item_run_owner",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("run_id", "rank", name="uq_job_match_item_run_rank"),
        CheckConstraint("rank BETWEEN 1 AND 500", name="ck_job_match_item_rank"),
        CheckConstraint(
            "eligibility IN ('eligible', 'ineligible', 'unknown')",
            name="ck_job_match_item_eligibility",
        ),
        CheckConstraint("snapshot_status IN ('active', 'stale')", name="ck_job_match_item_status"),
        CheckConstraint(
            "jsonb_typeof(summary) = 'object' AND octet_length(summary::text) <= 65536",
            name="ck_job_match_item_summary",
        ),
    )

    run_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    canonical_job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("canonical_job.id", ondelete="RESTRICT"), primary_key=True
    )
    owner_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    eligibility: Mapped[str] = mapped_column(String(16), nullable=False)
    snapshot_status: Mapped[str] = mapped_column(String(16), nullable=False)
    summary: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
