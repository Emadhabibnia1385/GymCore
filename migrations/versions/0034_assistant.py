"""assistant — conversations, notes, usage, and meals counted from a photo

Revision ID: 0034
Revises: 0031
Create Date: 2026-12-26 16:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0034"
down_revision: str | None = "0031"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _person() -> sa.Column:
    return sa.Column(
        "person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"), nullable=False
    )


def _now(name: str) -> sa.Column:
    return sa.Column(
        name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def upgrade() -> None:
    op.create_table(
        "assistant_chats",
        sa.Column("id", sa.Integer(), primary_key=True),
        _person(),
        sa.Column("side", sa.String(10), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("pending", sa.JSON(), nullable=False),
        _now("created_at"),
        _now("updated_at"),
    )
    op.create_index("ix_assistant_chats_person_id", "assistant_chats", ["person_id"])
    op.create_table(
        "assistant_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "chat_id", sa.Integer(), sa.ForeignKey("assistant_chats.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("asked", sa.Boolean(), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("rating", sa.String(20)),
        sa.Column("shown", sa.JSON(), nullable=False),
        _now("created_at"),
    )
    op.create_index("ix_assistant_messages_chat_id", "assistant_messages", ["chat_id"])
    op.create_table(
        "assistant_notes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("text", sa.String(400), nullable=False),
        _now("created_at"),
    )
    op.create_table(
        "assistant_usage",
        sa.Column("id", sa.Integer(), primary_key=True),
        _person(),
        sa.Column("side", sa.String(10), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("tokens_in", sa.Integer(), nullable=False),
        sa.Column("tokens_cached", sa.Integer(), nullable=False),
        sa.Column("tokens_out", sa.Integer(), nullable=False),
    )
    op.create_index("ix_assistant_usage_person_id", "assistant_usage", ["person_id"])
    op.create_index("ix_assistant_usage_day", "assistant_usage", ["day"])
    op.create_table(
        "assistant_kept",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("offer", sa.Integer()),
        _now("created_at"),
    )
    op.create_table(
        "meal_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        _person(),
        sa.Column("eaten_on", sa.Date(), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("items", sa.JSON(), nullable=False),
        *(sa.Column(name, sa.Float(), nullable=False)
          for name in ("kcal", "protein", "carbs", "fat")),
        _now("created_at"),
    )
    op.create_index("ix_meal_entries_person_id", "meal_entries", ["person_id"])
    op.create_index("ix_meal_entries_eaten_on", "meal_entries", ["eaten_on"])


def downgrade() -> None:
    for table in (
        "meal_entries", "assistant_kept", "assistant_usage", "assistant_notes",
        "assistant_messages", "assistant_chats",
    ):
        op.drop_table(table)
