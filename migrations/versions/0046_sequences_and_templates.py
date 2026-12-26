"""message_sequences and program_templates — what a coach writes once and uses for many

Revision ID: 0046
Revises: 0045
Create Date: 2026-12-26 23:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0046"
down_revision: str | None = "0045"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "message_sequences",
        sa.Column("trigger", sa.String(20), primary_key=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("active_since", sa.Date()),
        sa.Column("steps", sa.JSON(), nullable=False),
    )
    op.create_table(
        "program_templates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(150), nullable=False, unique=True),
        sa.Column("note", sa.Text()),
        sa.Column("days", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("program_templates")
    op.drop_table("message_sequences")
