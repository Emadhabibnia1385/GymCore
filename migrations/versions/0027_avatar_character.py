"""avatar_character — the drawn athlete a person picked instead of a photo

Revision ID: 0027
Revises: 0026
Create Date: 2026-12-24 15:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0027"
down_revision: str | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("persons", sa.Column("avatar_character", sa.String(20)))


def downgrade() -> None:
    op.drop_column("persons", "avatar_character")
