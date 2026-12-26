"""onboarding — the health questionnaire and contracts

Revision ID: 0043
Revises: 0042
Create Date: 2026-12-26 22:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0043"
down_revision: str | None = "0042"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "health_forms",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True)),
        sa.Column("yes", sa.String(200), nullable=False, server_default=""),
        sa.Column("details", sa.Text()),
        sa.Column("injuries", sa.Text()),
        sa.Column("medicines", sa.Text()),
        sa.Column("emergency_name", sa.String(80)),
        sa.Column("emergency_phone", sa.String(20)),
        sa.Column("review", sa.String(500)),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_health_forms_person_id", "health_forms", ["person_id"])
    op.create_table(
        "contract_templates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_table(
        "contracts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("signed_name", sa.String(150)),
        sa.Column("signed_at", sa.DateTime(timezone=True)),
        sa.Column("seal", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_contracts_person_id", "contracts", ["person_id"])


def downgrade() -> None:
    op.drop_table("contracts")
    op.drop_table("contract_templates")
    op.drop_table("health_forms")
