"""live_training — sets as they were really lifted

Revision ID: 0040
Revises: 0036
Create Date: 2026-12-26 22:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0040"
down_revision: str | None = "0036"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "training_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("workout_id", sa.Integer(), sa.ForeignKey("workouts.id", ondelete="SET NULL")),
        sa.Column("title", sa.String(150), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("effort", sa.Integer()),
        sa.Column("note", sa.String(500)),
    )
    op.create_index("ix_training_sessions_day", "training_sessions", ["day"])
    op.create_index("ix_training_sessions_person_id", "training_sessions", ["person_id"])
    op.create_index("ix_training_sessions_workout_id", "training_sessions", ["workout_id"])
    op.create_table(
        "training_sets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("training_sessions.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("item_id", sa.Integer(), sa.ForeignKey("workout_items.id", ondelete="SET NULL")),
        sa.Column("exercise_id", sa.Integer(), sa.ForeignKey("exercises.id"), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("set_no", sa.Integer(), nullable=False),
        sa.Column("weight", sa.Float()),
        sa.Column("reps", sa.Integer(), nullable=False),
        sa.Column("is_record", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("logged_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.UniqueConstraint("session_id", "item_id", "exercise_id", "set_no", name="uq_training_set"),
    )
    op.create_index("ix_training_sets_exercise_id", "training_sets", ["exercise_id"])
    op.create_index("ix_training_sets_item_id", "training_sets", ["item_id"])
    op.create_index("ix_training_sets_session_id", "training_sets", ["session_id"])


def downgrade() -> None:
    op.drop_table("training_sets")
    op.drop_table("training_sessions")
