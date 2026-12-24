"""own_nutrition_formula — a food plan keeps the formula it was worked out with

Revision ID: 0031
Revises: 0030
Create Date: 2026-12-24 23:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0031"
down_revision: str | None = "0030"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("nutrition_plans", sa.Column("formula", sa.JSON()))


def downgrade() -> None:
    op.drop_column("nutrition_plans", "formula")
