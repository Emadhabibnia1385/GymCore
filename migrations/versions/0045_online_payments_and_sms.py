"""online_payments and sms_messages — paying at the bank, and students without a bot

Revision ID: 0045
Revises: 0044
Create Date: 2026-12-26 22:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0045"
down_revision: str | None = "0044"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _person() -> sa.Column:
    return sa.Column("person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"),
                     nullable=False)


def _created() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                     server_default=sa.func.now())


def upgrade() -> None:
    op.create_table(
        "online_payments",
        sa.Column("id", sa.Integer(), primary_key=True),
        _person(),
        sa.Column("purpose", sa.String(10), nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="SET NULL")),
        sa.Column("order_id", sa.Integer(),
                  sa.ForeignKey("site_registrations.id", ondelete="SET NULL")),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("gateway", sa.String(20), nullable=False),
        sa.Column("authority", sa.String(100)),
        sa.Column("token", sa.String(64), nullable=False, unique=True),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("reference", sa.String(64)),
        sa.Column("card", sa.String(32)),
        sa.Column("warning", sa.String(300)),
        sa.Column("payment_id", sa.Integer(), sa.ForeignKey("payments.id", ondelete="SET NULL")),
        _created(),
        sa.Column("paid_at", sa.DateTime(timezone=True)),
    )
    for column in ("person_id", "authority", "status"):
        op.create_index(f"ix_online_payments_{column}", "online_payments", [column])
    op.create_table(
        "sms_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        _person(),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("parts", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("provider", sa.String(20)),
        sa.Column("provider_id", sa.String(64)),
        sa.Column("error", sa.String(300)),
        sa.Column("idempotency_key", sa.String(200), unique=True),
        _created(),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("checked_at", sa.DateTime(timezone=True)),
    )
    for column in ("person_id", "status"):
        op.create_index(f"ix_sms_messages_{column}", "sms_messages", [column])
    op.add_column("persons", sa.Column("no_sms", sa.Boolean(), nullable=False,
                                       server_default=sa.false()))


def downgrade() -> None:
    op.drop_column("persons", "no_sms")
    op.drop_table("sms_messages")
    op.drop_table("online_payments")
