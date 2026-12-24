"""banners — the coach's advertising slides

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-24 13:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0026"
down_revision: str | None = "0025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "banners",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "place",
            sa.Enum("HOME", "LOGIN", name="bannerplace", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("title", sa.String(80), nullable=False),
        sa.Column("text", sa.String(200)),
        sa.Column("button", sa.String(30)),
        sa.Column("link", sa.String(500)),
        sa.Column("image_version", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("banners")
