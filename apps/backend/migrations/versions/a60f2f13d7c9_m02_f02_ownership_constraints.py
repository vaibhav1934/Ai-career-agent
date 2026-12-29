"""M02-F02 structural ownership constraints.

Revision ID: a60f2f13d7c9
Revises: bc68508495e5
Create Date: 2026-12-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a60f2f13d7c9"
down_revision: str | Sequence[str] | None = "bc68508495e5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "candidate_profile",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["app_user.id"],
            name="fk_candidate_profile_owner_user_id_app_user",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner_user_id", name="uq_candidate_profile_owner_user_id"),
        sa.UniqueConstraint("id", "owner_user_id", name="uq_candidate_profile_id_owner"),
    )
    op.create_table(
        "candidate_fact",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["app_user.id"],
            name="fk_candidate_fact_owner_user_id_app_user",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["profile_id", "owner_user_id"],
            ["candidate_profile.id", "candidate_profile.owner_user_id"],
            name="fk_candidate_fact_profile_owner",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "owner_user_id", name="uq_candidate_fact_id_owner"),
    )
    op.create_index(
        "ix_candidate_fact_owner_profile",
        "candidate_fact",
        ["owner_user_id", "profile_id"],
        unique=False,
    )
    op.create_table(
        "evidence_record",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["app_user.id"],
            name="fk_evidence_record_owner_user_id_app_user",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["profile_id", "owner_user_id"],
            ["candidate_profile.id", "candidate_profile.owner_user_id"],
            name="fk_evidence_record_profile_owner",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "owner_user_id", name="uq_evidence_record_id_owner"),
    )
    op.create_index(
        "ix_evidence_record_owner_profile",
        "evidence_record",
        ["owner_user_id", "profile_id"],
        unique=False,
    )
    op.create_table(
        "fact_evidence",
        sa.Column("fact_id", sa.Uuid(), nullable=False),
        sa.Column("evidence_id", sa.Uuid(), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["evidence_id", "owner_user_id"],
            ["evidence_record.id", "evidence_record.owner_user_id"],
            name="fk_fact_evidence_evidence_owner",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["fact_id", "owner_user_id"],
            ["candidate_fact.id", "candidate_fact.owner_user_id"],
            name="fk_fact_evidence_fact_owner",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("fact_id", "evidence_id", name="pk_fact_evidence"),
    )


def downgrade() -> None:
    op.drop_table("fact_evidence")
    op.drop_index("ix_evidence_record_owner_profile", table_name="evidence_record")
    op.drop_table("evidence_record")
    op.drop_index("ix_candidate_fact_owner_profile", table_name="candidate_fact")
    op.drop_table("candidate_fact")
    op.drop_table("candidate_profile")
