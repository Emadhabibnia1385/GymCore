"""start_peak_share — the coach's own start and peak pictures, and a program's private link

Revision ID: 0030
Revises: 0029
Create Date: 2026-12-24 22:00:00
"""

import secrets
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0030"
down_revision: str | None = "0029"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for name in ("own_start", "own_peak"):
        op.add_column("exercises", sa.Column(name, sa.Integer(), nullable=False,
                                             server_default="0"))
    op.add_column("workouts", sa.Column("share_code", sa.String(32)))
    workouts = sa.table("workouts", sa.column("id", sa.Integer), sa.column("share_code", sa.String))
    db = op.get_bind()
    for (workout_id,) in db.execute(sa.select(workouts.c.id)).all():
        db.execute(workouts.update().where(workouts.c.id == workout_id)
                   .values(share_code=secrets.token_urlsafe(12)))
    op.create_index("ix_workouts_share_code", "workouts", ["share_code"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_workouts_share_code", table_name="workouts")
    op.drop_column("workouts", "share_code")
    op.drop_column("exercises", "own_peak")
    op.drop_column("exercises", "own_start")
