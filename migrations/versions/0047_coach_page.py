"""page_reviews and page_samples — what athletes agree to show on the public page

Revision ID: 0047
Revises: 0046
Create Date: 2026-12-26 23:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0047"
down_revision: str | None = "0046"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _created() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                     server_default=sa.func.now())


def upgrade() -> None:
    op.create_table(
        "page_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"),
                  nullable=False, unique=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("shown", sa.Boolean(), nullable=False, server_default=sa.false()),
        _created(),
    )
    op.create_table(
        "page_samples",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("name", sa.String(80)),
        sa.Column("caption", sa.String(300), nullable=False),
        sa.Column("days", sa.Integer(), nullable=False),
        sa.Column("weight_before", sa.Float()),
        sa.Column("weight_after", sa.Float()),
        sa.Column("before_file", sa.String(80)),
        sa.Column("after_file", sa.String(80)),
        sa.Column("status", sa.String(10), nullable=False),
        _created(),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_page_samples_person_id", "page_samples", ["person_id"])


def downgrade() -> None:
    op.drop_table("page_samples")
    op.drop_table("page_reviews")
