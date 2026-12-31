import uuid
from datetime import datetime

from core.models import Base
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

_NONBLANK = r"~ '[^[\:space\:]]'"


class JobSource(Base):
    __tablename__ = "job_source"
    __table_args__ = (
        UniqueConstraint("provider", "board_token", name="uq_job_source_provider_board"),
        CheckConstraint("provider = 'greenhouse'", name="ck_job_source_provider"),
        CheckConstraint("allowed_host = 'boards-api.greenhouse.io'", name="ck_job_source_host"),
        CheckConstraint(
            "permission_status IN ('unreviewed', 'approved', 'revoked')",
            name="ck_job_source_permission",
        ),
        CheckConstraint(
            "NOT enabled OR (permission_status = 'approved' AND policy_reference IS NOT NULL "
            "AND btrim(policy_reference) <> '' AND organization IS NOT NULL "
            "AND btrim(organization) <> '')",
            name="ck_job_source_enabled_permission",
        ),
        CheckConstraint(
            "requests_per_minute IS NULL OR requests_per_minute > 0", name="ck_job_source_quota"
        ),
        CheckConstraint(f"board_token {_NONBLANK}", name="ck_job_source_board_nonblank"),
        CheckConstraint("board_token ~ '^[A-Za-z0-9_-]+$'", name="ck_job_source_board_segment"),
        CheckConstraint(f"policy_reference {_NONBLANK}", name="ck_job_source_policy_nonblank"),
        CheckConstraint(f"organization {_NONBLANK}", name="ck_job_source_organization_nonblank"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    board_token: Mapped[str] = mapped_column(String(128), nullable=False)
    allowed_host: Mapped[str] = mapped_column(String(255), nullable=False)
    permission_status: Mapped[str] = mapped_column(String(16), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    policy_reference: Mapped[str | None] = mapped_column(String(512))
    organization: Mapped[str | None] = mapped_column(String(200))
    last_request_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    requests_per_minute: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CanonicalJob(Base):
    __tablename__ = "canonical_job"
    __table_args__ = (
        CheckConstraint(f"title {_NONBLANK}", name="ck_canonical_job_title_nonblank"),
        CheckConstraint(f"organization {_NONBLANK}", name="ck_canonical_job_org_nonblank"),
        CheckConstraint(f"location {_NONBLANK}", name="ck_canonical_job_location_nonblank"),
        CheckConstraint(f"description {_NONBLANK}", name="ck_canonical_job_description_nonblank"),
        CheckConstraint(
            "char_length(description) <= 16000 AND octet_length(description) <= 65536",
            name="ck_canonical_job_description_size",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    organization: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class JobSourceObservation(Base):
    __tablename__ = "job_source_observation"
    __table_args__ = (
        UniqueConstraint("source_id", "external_id", name="uq_observation_source_external"),
        UniqueConstraint("canonical_job_id", name="uq_observation_canonical_job"),
        CheckConstraint(f"external_id {_NONBLANK}", name="ck_observation_external_nonblank"),
        CheckConstraint(
            "source_url IS NULL OR source_url ~ '^https://'", name="ck_observation_url_https"
        ),
        CheckConstraint("status IN ('active', 'stale', 'removed')", name="ck_observation_status"),
        CheckConstraint("first_seen_at <= last_seen_at", name="ck_observation_seen_order"),
        CheckConstraint("consecutive_misses >= 0", name="ck_observation_consecutive_misses"),
        Index("ix_observation_source_status_job", "source_id", "status", "canonical_job_id"),
        Index("ix_observation_status_last_seen", "status", "last_seen_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("job_source.id", ondelete="RESTRICT"), nullable=False
    )
    canonical_job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("canonical_job.id", ondelete="RESTRICT"), nullable=False
    )
    external_id: Mapped[str] = mapped_column(String(128), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(2048))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default=text("'active'"))
    consecutive_misses: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
