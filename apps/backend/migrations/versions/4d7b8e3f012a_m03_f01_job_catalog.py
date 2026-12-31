"""M03-F01 public catalog foundation.

Revision ID: 4d7b8e3f012a
Revises: f03a24c1b895
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "4d7b8e3f012a"
down_revision: str | Sequence[str] | None = "f03a24c1b895"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None
_NONBLANK = r"~ '[^[\:space\:]]'"


def upgrade() -> None:
    op.create_table(
        "job_source",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("board_token", sa.String(128), nullable=False),
        sa.Column("allowed_host", sa.String(255), nullable=False),
        sa.Column("permission_status", sa.String(16), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("policy_reference", sa.String(512)),
        sa.Column("requests_per_minute", sa.Integer()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("provider", "board_token", name="uq_job_source_provider_board"),
        sa.CheckConstraint("provider = 'greenhouse'", name="ck_job_source_provider"),
        sa.CheckConstraint("allowed_host = 'boards-api.greenhouse.io'", name="ck_job_source_host"),
        sa.CheckConstraint(
            "permission_status IN ('unreviewed', 'approved', 'revoked')",
            name="ck_job_source_permission",
        ),
        sa.CheckConstraint(
            "NOT enabled OR (permission_status = 'approved' AND policy_reference IS NOT NULL AND btrim(policy_reference) <> '')",
            name="ck_job_source_enabled_permission",
        ),
        sa.CheckConstraint(
            "requests_per_minute IS NULL OR requests_per_minute > 0", name="ck_job_source_quota"
        ),
        sa.CheckConstraint(f"board_token {_NONBLANK}", name="ck_job_source_board_nonblank"),
        sa.CheckConstraint("board_token ~ '^[A-Za-z0-9_-]+$'", name="ck_job_source_board_segment"),
        sa.CheckConstraint(f"policy_reference {_NONBLANK}", name="ck_job_source_policy_nonblank"),
    )
    op.create_table(
        "canonical_job",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("organization", sa.String(200), nullable=False),
        sa.Column("location", sa.String(200)),
        sa.Column("description", sa.Text()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(f"title {_NONBLANK}", name="ck_canonical_job_title_nonblank"),
        sa.CheckConstraint(f"organization {_NONBLANK}", name="ck_canonical_job_org_nonblank"),
        sa.CheckConstraint(f"location {_NONBLANK}", name="ck_canonical_job_location_nonblank"),
        sa.CheckConstraint(
            f"description {_NONBLANK}", name="ck_canonical_job_description_nonblank"
        ),
        sa.CheckConstraint(
            "char_length(description) <= 16000 AND octet_length(description) <= 65536",
            name="ck_canonical_job_description_size",
        ),
    )
    op.create_table(
        "job_source_observation",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "source_id",
            sa.Uuid(),
            sa.ForeignKey("job_source.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "canonical_job_id",
            sa.Uuid(),
            sa.ForeignKey("canonical_job.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("external_id", sa.String(128), nullable=False),
        sa.Column("source_url", sa.String(2048)),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_updated_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(16), server_default=sa.text("'active'"), nullable=False),
        sa.UniqueConstraint("source_id", "external_id", name="uq_observation_source_external"),
        sa.UniqueConstraint("canonical_job_id", name="uq_observation_canonical_job"),
        sa.CheckConstraint(f"external_id {_NONBLANK}", name="ck_observation_external_nonblank"),
        sa.CheckConstraint(
            "source_url IS NULL OR source_url ~ '^https://'", name="ck_observation_url_https"
        ),
        sa.CheckConstraint(
            "status IN ('active', 'stale', 'removed')", name="ck_observation_status"
        ),
        sa.CheckConstraint("first_seen_at <= last_seen_at", name="ck_observation_seen_order"),
    )
    op.create_index(
        "ix_observation_source_status_job",
        "job_source_observation",
        ["source_id", "status", "canonical_job_id"],
    )
    op.create_index(
        "ix_observation_status_last_seen", "job_source_observation", ["status", "last_seen_at"]
    )


def downgrade() -> None:
    op.drop_table("job_source_observation")
    op.drop_table("canonical_job")
    op.drop_table("job_source")
