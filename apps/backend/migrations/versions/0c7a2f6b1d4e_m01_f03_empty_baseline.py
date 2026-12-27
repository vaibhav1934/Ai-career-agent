"""M01-F03 empty baseline

Revision ID: 0c7a2f6b1d4e
Revises:
Create Date: 2026-12-27

"""

from collections.abc import Sequence

revision: str = "0c7a2f6b1d4e"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
