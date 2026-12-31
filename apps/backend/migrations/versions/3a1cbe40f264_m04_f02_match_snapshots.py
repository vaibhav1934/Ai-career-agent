"""M04-F02 private expiring match snapshots.

Revision ID: 3a1cbe40f264
Revises: c13d7b092efa
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "3a1cbe40f264"
down_revision: str | Sequence[str] | None = "c13d7b092efa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "job_match_run",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("rubric_version", sa.String(16), nullable=False),
        sa.Column("filter_status", sa.String(16), nullable=False),
        sa.Column("source_id", sa.Uuid()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("result_count", sa.Integer(), nullable=False),
        sa.Column("profile_fingerprint", sa.String(64), nullable=False),
        sa.UniqueConstraint("id", "owner_user_id", name="uq_job_match_run_id_owner"),
        sa.ForeignKeyConstraint(
            ["profile_id", "owner_user_id"],
            ["candidate_profile.id", "candidate_profile.owner_user_id"],
            name="fk_job_match_run_profile_owner",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("rubric_version = 'v1'", name="ck_job_match_run_rubric"),
        sa.CheckConstraint("filter_status IN ('active', 'stale')", name="ck_job_match_run_status"),
        sa.CheckConstraint("result_count BETWEEN 0 AND 500", name="ck_job_match_run_count"),
        sa.CheckConstraint(
            "expires_at = created_at + interval '24 hours'", name="ck_job_match_run_expiry"
        ),
        sa.CheckConstraint(
            "profile_fingerprint ~ '^[0-9a-f]{64}$'", name="ck_job_match_run_fingerprint"
        ),
    )
    op.create_index(
        "ix_job_match_run_owner_expiry_id",
        "job_match_run",
        ["owner_user_id", "expires_at", "id"],
    )
    op.create_index("ix_job_match_run_expiry_id", "job_match_run", ["expires_at", "id"])
    op.create_table(
        "job_match_item",
        sa.Column("run_id", sa.Uuid(), primary_key=True),
        sa.Column(
            "canonical_job_id",
            sa.Uuid(),
            sa.ForeignKey("canonical_job.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("eligibility", sa.String(16), nullable=False),
        sa.Column("snapshot_status", sa.String(16), nullable=False),
        sa.Column("summary", JSONB(), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id", "owner_user_id"],
            ["job_match_run.id", "job_match_run.owner_user_id"],
            name="fk_job_match_item_run_owner",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("run_id", "rank", name="uq_job_match_item_run_rank"),
        sa.CheckConstraint("rank BETWEEN 1 AND 500", name="ck_job_match_item_rank"),
        sa.CheckConstraint(
            "eligibility IN ('eligible', 'ineligible', 'unknown')",
            name="ck_job_match_item_eligibility",
        ),
        sa.CheckConstraint(
            "snapshot_status IN ('active', 'stale')", name="ck_job_match_item_status"
        ),
        sa.CheckConstraint(
            "jsonb_typeof(summary) = 'object' AND octet_length(summary::text) <= 65536",
            name="ck_job_match_item_summary",
        ),
    )


def downgrade() -> None:
    op.drop_table("job_match_item")
    op.drop_table("job_match_run")
