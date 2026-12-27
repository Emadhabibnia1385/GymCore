"""leads: who ordered a panel, and what the owner did about it

Revision ID: p003
Revises: p002
Create Date: 2026-12-27 12:09:35.398581
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "p003"
down_revision: str | None = "p002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _schema() -> str | None:
    """Written into plain statements, which are not translated for SQLite."""
    return None if op.get_bind().dialect.name == "sqlite" else "platform"


def upgrade() -> None:
    op.create_table(
        "leads",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("business", sa.String(length=120), nullable=True),
        sa.Column("city", sa.String(length=60), nullable=True),
        sa.Column("kind", sa.String(length=20), nullable=True),
        sa.Column("size", sa.String(length=20), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("wants", sa.Text(), nullable=True),
        sa.Column("stage", sa.String(length=20), nullable=False),
        sa.Column("lost_reason", sa.String(length=300), nullable=True),
        sa.Column("follow_up_on", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"], ["platform.accounts.id"], name=op.f("fk_leads_account_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_leads")),
        sa.UniqueConstraint("account_id", name=op.f("uq_leads_account_id")),
        schema="platform",
    )
    op.create_index(op.f("ix_leads_follow_up_on"), "leads", ["follow_up_on"], schema="platform")
    op.create_index(op.f("ix_leads_phone"), "leads", ["phone"], schema="platform")
    op.create_table(
        "lead_notes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("actor", sa.String(length=80), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["lead_id"], ["platform.leads.id"], name=op.f("fk_lead_notes_lead_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lead_notes")),
        schema="platform",
    )
    op.create_index(op.f("ix_lead_notes_lead_id"), "lead_notes", ["lead_id"], schema="platform")

    # The coaches there are already belong in the list.
    accounts = sa.table(
        "accounts", sa.column("id"), sa.column("name"), sa.column("phone"),
        sa.column("self_made"), sa.column("created_at"), schema=_schema(),
    )
    leads = sa.table(
        "leads", *(sa.column(name) for name in (
            "account_id", "name", "phone", "source", "stage", "created_at")), schema=_schema(),
    )
    op.execute(leads.insert().from_select(
        ["account_id", "name", "phone", "source", "stage", "created_at"],
        sa.select(
            accounts.c.id, accounts.c.name, accounts.c.phone,
            sa.case((accounts.c.self_made, "OTHER"), else_="OWNER"), sa.literal("NEW"),
            accounts.c.created_at,
        ),
    ))


def downgrade() -> None:
    op.drop_table("lead_notes", schema="platform")
    op.drop_table("leads", schema="platform")
