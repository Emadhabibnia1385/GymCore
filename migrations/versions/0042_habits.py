"""habits — daily habits and challenges

Revision ID: 0042
Revises: 0041
Create Date: 2026-12-26 22:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0042"
down_revision: str | None = "0041"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "habits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("title", sa.String(80), nullable=False),
        sa.Column("unit", sa.String(20)),
        sa.Column("target", sa.Integer(), nullable=False),
        sa.Column("by_coach", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("started_on", sa.Date(), nullable=False),
        sa.Column("ended_on", sa.Date()),
    )
    op.create_index("ix_habits_person_id", "habits", ["person_id"])
    op.create_table(
        "habit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("habit_id", sa.Integer(), sa.ForeignKey("habits.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.UniqueConstraint("habit_id", "day", name="uq_habit_log_day"),
    )
    op.create_index("ix_habit_logs_day", "habit_logs", ["day"])
    op.create_index("ix_habit_logs_habit_id", "habit_logs", ["habit_id"])
    op.create_table(
        "challenges",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(80), nullable=False),
        sa.Column("description", sa.String(500)),
        sa.Column("metric", sa.String(20), nullable=False),
        sa.Column("goal", sa.Integer()),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_challenges_ends_on", "challenges", ["ends_on"])
    op.create_index("ix_challenges_starts_on", "challenges", ["starts_on"])
    op.create_table(
        "challenge_members",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("challenge_id", sa.Integer(), sa.ForeignKey("challenges.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.UniqueConstraint("challenge_id", "person_id", name="uq_challenge_member"),
    )
    op.create_index("ix_challenge_members_challenge_id", "challenge_members", ["challenge_id"])
    op.create_index("ix_challenge_members_person_id", "challenge_members", ["person_id"])


def downgrade() -> None:
    op.drop_table("challenge_members")
    op.drop_table("challenges")
    op.drop_table("habit_logs")
    op.drop_table("habits")
