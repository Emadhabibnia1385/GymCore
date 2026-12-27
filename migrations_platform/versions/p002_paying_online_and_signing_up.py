"""paying online and signing up

Revision ID: p002
Revises: p001
Create Date: 2026-12-26 22:21:53.978883
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "p002"
down_revision: str | None = "p001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _schema() -> str | None:
    """ALTER TABLE is not translated for SQLite, where the platform has a file and no schema."""
    return None if op.get_bind().dialect.name == "sqlite" else "platform"


def upgrade() -> None:
    op.add_column(
        "accounts",
        sa.Column("self_made", sa.Boolean(), server_default=sa.false(), nullable=False),
        schema=_schema(),
    )
    op.create_table(
        "phone_codes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("tries", sa.Integer(), nullable=False),
        sa.Column("used", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_phone_codes")),
        schema="platform",
    )
    op.create_index(op.f("ix_phone_codes_phone"), "phone_codes", ["phone"], schema="platform")
    op.create_table(
        "online_payments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("token", sa.String(length=64), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=80), nullable=False),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("days", sa.Integer(), nullable=False),
        sa.Column("athletes", sa.Integer(), nullable=True),
        sa.Column("gateway", sa.String(length=20), nullable=False),
        sa.Column("authority", sa.String(length=80), nullable=True),
        sa.Column("state", sa.String(length=20), nullable=False),
        sa.Column("payment_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"], ["platform.accounts.id"],
            name=op.f("fk_online_payments_account_id"),
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"], ["platform.payments.id"],
            name=op.f("fk_online_payments_payment_id"),
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["platform.plans.id"], name=op.f("fk_online_payments_plan_id")
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["platform.workspaces.id"],
            name=op.f("fk_online_payments_workspace_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_online_payments")),
        sa.UniqueConstraint("payment_id", name=op.f("uq_online_payments_payment_id")),
        sa.UniqueConstraint("token", name=op.f("uq_online_payments_token")),
        schema="platform",
    )
    op.create_index(
        op.f("ix_online_payments_account_id"), "online_payments", ["account_id"],
        schema="platform",
    )
    op.create_index(
        op.f("ix_online_payments_state"), "online_payments", ["state"], schema="platform"
    )


def downgrade() -> None:
    op.drop_table("online_payments", schema="platform")
    op.drop_table("phone_codes", schema="platform")
    op.drop_column("accounts", "self_made", schema=_schema())
