"""monthly_progress — monthly reports, measurable goals, analyses and four more measures

Revision ID: 0035
Revises: 0031
Create Date: 2026-12-26 16:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0035"
down_revision: str | None = "0031"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SIZES = ("neck", "shoulder", "forearm", "body_fat")


def _created() -> sa.Column:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def _person() -> sa.Column:
    return sa.Column(
        "person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"), nullable=False
    )


def upgrade() -> None:
    for name in _SIZES:
        op.add_column("body_measurements", sa.Column(name, sa.Float()))
    op.add_column("body_measurements", sa.Column(
        "by_student", sa.Boolean(), nullable=False, server_default=sa.false()
    ))
    op.create_table(
        "check_ins",
        sa.Column("id", sa.Integer(), primary_key=True),
        _person(),
        sa.Column(
            "measurement_id", sa.Integer(),
            sa.ForeignKey("body_measurements.id", ondelete="SET NULL"),
        ),
        sa.Column("day", sa.Date(), nullable=False),
        *(sa.Column(name, sa.SmallInteger())
          for name in ("training", "nutrition", "sleep", "energy", "calm")),
        *(sa.Column(name, sa.String(500)) for name in ("win", "obstacle", "pain")),
        sa.Column("question", sa.String(1000)),
        sa.Column("reply", sa.Text()),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        _created(),
    )
    op.create_table(
        "progress_goals",
        sa.Column("id", sa.Integer(), primary_key=True),
        _person(),
        sa.Column("metric", sa.String(20), nullable=False),
        sa.Column("start_value", sa.Float(), nullable=False),
        sa.Column("target_value", sa.Float(), nullable=False),
        sa.Column("start_on", sa.Date(), nullable=False),
        sa.Column("due_on", sa.Date(), nullable=False),
        _created(),
    )
    op.create_table(
        "progress_analyses",
        sa.Column("id", sa.Integer(), primary_key=True),
        _person(),
        sa.Column("coach_text", sa.Text(), nullable=False),
        sa.Column("student_text", sa.Text(), nullable=False),
        sa.Column("shared_at", sa.DateTime(timezone=True)),
        _created(),
    )
    for table in ("check_ins", "progress_goals", "progress_analyses"):
        op.create_index(f"ix_{table}_person_id", table, ["person_id"])
    op.create_index("ix_check_ins_measurement_id", "check_ins", ["measurement_id"])
    op.create_index("ix_check_ins_day", "check_ins", ["day"])


def downgrade() -> None:
    for table in ("progress_analyses", "progress_goals", "check_ins"):
        op.drop_table(table)
    for name in ("by_student", *_SIZES):
        op.drop_column("body_measurements", name)
