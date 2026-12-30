"""M02-F03A candidate profile, fact and evidence fields.

Revision ID: f03a24c1b895
Revises: a60f2f13d7c9
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f03a24c1b895"
down_revision: str | Sequence[str] | None = "a60f2f13d7c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Colons are escaped so SQLAlchemy does not read POSIX classes as bind parameters.
_NONBLANK = r"~ '[^[\:space\:]]'"

_CHECKS: tuple[tuple[str, str, str], ...] = (
    ("candidate_profile", "ck_candidate_profile_full_name_nonblank", f"full_name {_NONBLANK}"),
    ("candidate_profile", "ck_candidate_profile_headline_nonblank", f"headline {_NONBLANK}"),
    (
        "candidate_profile",
        "ck_candidate_profile_location_country_nonblank",
        f"location_country {_NONBLANK}",
    ),
    (
        "candidate_profile",
        "ck_candidate_profile_location_city_nonblank",
        f"location_city {_NONBLANK}",
    ),
    (
        "candidate_fact",
        "ck_candidate_fact_fact_type",
        (
            "fact_type IN ('skill', 'experience', 'education', 'certification', 'project', "
            "'work_authorization', 'language')"
        ),
    ),
    ("candidate_fact", "ck_candidate_fact_label_nonblank", f"label {_NONBLANK}"),
    ("candidate_fact", "ck_candidate_fact_detail_nonblank", f"detail {_NONBLANK}"),
    (
        "candidate_fact",
        "ck_candidate_fact_provenance",
        "provenance IN ('candidate_entered', 'resume_import', 'profile_import')",
    ),
    (
        "candidate_fact",
        "ck_candidate_fact_confirmation_state",
        "confirmation_state IN ('unconfirmed', 'candidate_confirmed')",
    ),
    (
        "candidate_fact",
        "ck_candidate_fact_confirmed_at_matches_state",
        "(confirmation_state = 'candidate_confirmed') = (confirmed_at IS NOT NULL)",
    ),
    (
        "evidence_record",
        "ck_evidence_record_evidence_type",
        (
            "evidence_type IN ('resume_excerpt', 'certificate_ref', 'portfolio_url', "
            "'employment_record', 'project_ref', 'education_record')"
        ),
    ),
    ("evidence_record", "ck_evidence_record_title_nonblank", f"title {_NONBLANK}"),
    ("evidence_record", "ck_evidence_record_summary_nonblank", f"summary {_NONBLANK}"),
    (
        "evidence_record",
        "ck_evidence_record_reference_url",
        r"reference_url ~ '^https://[^[\:space\:][\:cntrl\:]]+$'",
    ),
)

_NEW_COLUMNS: dict[str, tuple[str, ...]] = {
    "candidate_profile": (
        "full_name",
        "headline",
        "location_country",
        "location_city",
        "requires_visa_sponsorship",
        "updated_at",
    ),
    "candidate_fact": (
        "fact_type",
        "label",
        "detail",
        "provenance",
        "confirmation_state",
        "confirmed_at",
        "updated_at",
    ),
    "evidence_record": ("evidence_type", "title", "summary", "reference_url", "updated_at"),
}


def _updated_at() -> sa.Column:
    return sa.Column(
        "updated_at",
        sa.DateTime(timezone=True),
        server_default=sa.text("now()"),
        nullable=False,
    )


def upgrade() -> None:
    # Existing rows have no truthful values for the required columns, so refuse to guess.
    # The locks, held until Alembic's transaction ends, keep rows from appearing between the
    # check and the DDL. Order is parent, then fact, then evidence, to limit deadlocks.
    op.execute(
        "LOCK TABLE candidate_profile, candidate_fact, evidence_record IN ACCESS EXCLUSIVE MODE"
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM candidate_fact)
                OR EXISTS (SELECT 1 FROM evidence_record)
            THEN
                RAISE EXCEPTION
                    'M02-F03A migration requires empty candidate_fact and evidence_record tables';
            END IF;
        END
        $$
        """
    )

    op.add_column("candidate_profile", sa.Column("full_name", sa.String(160)))
    op.add_column("candidate_profile", sa.Column("headline", sa.String(200)))
    op.add_column("candidate_profile", sa.Column("location_country", sa.String(120)))
    op.add_column("candidate_profile", sa.Column("location_city", sa.String(120)))
    op.add_column("candidate_profile", sa.Column("requires_visa_sponsorship", sa.Boolean()))
    op.add_column("candidate_profile", _updated_at())

    op.add_column("candidate_fact", sa.Column("fact_type", sa.String(32), nullable=False))
    op.add_column("candidate_fact", sa.Column("label", sa.String(200), nullable=False))
    op.add_column("candidate_fact", sa.Column("detail", sa.String(4000)))
    op.add_column("candidate_fact", sa.Column("provenance", sa.String(32), nullable=False))
    op.add_column(
        "candidate_fact",
        sa.Column(
            "confirmation_state",
            sa.String(32),
            server_default=sa.text("'unconfirmed'"),
            nullable=False,
        ),
    )
    op.add_column("candidate_fact", sa.Column("confirmed_at", sa.DateTime(timezone=True)))
    op.add_column("candidate_fact", _updated_at())

    op.add_column("evidence_record", sa.Column("evidence_type", sa.String(32), nullable=False))
    op.add_column("evidence_record", sa.Column("title", sa.String(200), nullable=False))
    op.add_column("evidence_record", sa.Column("summary", sa.String(4000)))
    op.add_column("evidence_record", sa.Column("reference_url", sa.String(2048)))
    op.add_column("evidence_record", _updated_at())

    for table_name, constraint_name, condition in _CHECKS:
        op.create_check_constraint(constraint_name, table_name, condition)

    op.create_index(
        "ix_candidate_fact_owner_profile_type",
        "candidate_fact",
        ["owner_user_id", "profile_id", "fact_type"],
    )
    op.create_index(
        "ix_evidence_record_owner_profile_created",
        "evidence_record",
        ["owner_user_id", "profile_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_evidence_record_owner_profile_created", table_name="evidence_record")
    op.drop_index("ix_candidate_fact_owner_profile_type", table_name="candidate_fact")

    for table_name, constraint_name, _ in reversed(_CHECKS):
        op.drop_constraint(constraint_name, table_name, type_="check")

    for table_name, column_names in _NEW_COLUMNS.items():
        for column_name in column_names:
            op.drop_column(table_name, column_name)
