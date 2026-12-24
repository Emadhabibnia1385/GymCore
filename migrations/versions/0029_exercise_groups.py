"""exercise_groups — the muscles and equipment of an exercise, and whether its picture moves

Revision ID: 0029
Revises: 0028
Create Date: 2026-12-24 20:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0029"
down_revision: str | None = "0028"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("exercises", sa.Column("muscles", sa.String(150), nullable=False,
                                         server_default=""))
    op.add_column("exercises", sa.Column("equipment", sa.String(150), nullable=False,
                                         server_default=""))
    op.add_column("exercises", sa.Column("moving", sa.Boolean(), nullable=False,
                                         server_default=sa.false()))


def downgrade() -> None:
    op.drop_column("exercises", "moving")
    op.drop_column("exercises", "equipment")
    op.drop_column("exercises", "muscles")
