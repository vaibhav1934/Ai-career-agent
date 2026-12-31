"""M03-F02 source configuration and observation freshness.

Revision ID: c13d7b092efa
Revises: 4d7b8e3f012a
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c13d7b092efa"
down_revision: str | Sequence[str] | None = "4d7b8e3f012a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("job_source", sa.Column("organization", sa.String(200), nullable=True))
    op.add_column(
        "job_source", sa.Column("last_request_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.execute("UPDATE job_source SET enabled = false WHERE enabled")
    op.drop_constraint("ck_job_source_enabled_permission", "job_source", type_="check")
    op.create_check_constraint(
        "ck_job_source_enabled_permission",
        "job_source",
        "NOT enabled OR (permission_status = 'approved' AND policy_reference IS NOT NULL "
        "AND btrim(policy_reference) <> '' AND organization IS NOT NULL "
        "AND btrim(organization) <> '')",
    )
    op.create_check_constraint(
        "ck_job_source_organization_nonblank", "job_source", r"organization ~ '[^[\:space\:]]'"
    )
    op.add_column(
        "job_source_observation",
        sa.Column("consecutive_misses", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.create_check_constraint(
        "ck_observation_consecutive_misses", "job_source_observation", "consecutive_misses >= 0"
    )


def downgrade() -> None:
    op.drop_constraint("ck_observation_consecutive_misses", "job_source_observation", type_="check")
    op.drop_column("job_source_observation", "consecutive_misses")
    op.drop_constraint("ck_job_source_organization_nonblank", "job_source", type_="check")
    op.drop_constraint("ck_job_source_enabled_permission", "job_source", type_="check")
    op.create_check_constraint(
        "ck_job_source_enabled_permission",
        "job_source",
        "NOT enabled OR (permission_status = 'approved' AND policy_reference IS NOT NULL "
        "AND btrim(policy_reference) <> '')",
    )
    op.drop_column("job_source", "last_request_at")
    op.drop_column("job_source", "organization")
