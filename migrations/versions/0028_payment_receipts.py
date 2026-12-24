"""payment_receipts — transfers waiting for the coach, and the price of a course's next period

Revision ID: 0028
Revises: 0027
Create Date: 2026-12-24 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0028"
down_revision: str | None = "0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("courses", sa.Column("next_tuition", sa.BigInteger()))
    op.add_column("courses", sa.Column("next_gym_fee", sa.BigInteger()))
    op.create_table(
        "payment_receipts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="SET NULL")),
        sa.Column("for_next", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("file", sa.String(80), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="WAITING"),
        sa.Column("reject_reason", sa.String(300)),
        sa.Column("payment_id", sa.Integer(), sa.ForeignKey("payments.id", ondelete="SET NULL")),
        sa.Column("reviewed_by", sa.String(64)),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    for column in ("person_id", "course_id", "status"):
        op.create_index(f"ix_payment_receipts_{column}", "payment_receipts", [column])


def downgrade() -> None:
    op.drop_table("payment_receipts")
    op.drop_column("courses", "next_gym_fee")
    op.drop_column("courses", "next_tuition")
