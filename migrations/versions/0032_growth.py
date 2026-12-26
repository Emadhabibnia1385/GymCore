"""discount codes, invites, campaigns, weekly check-ins, and what a lead is worth

Revision ID: 0032
Revises: 0031
Create Date: 2026-12-26 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0032"
down_revision: str | None = "0031"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _created() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                     server_default=sa.func.now())


def upgrade() -> None:
    op.create_table(
        "discount_codes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(40), nullable=False, unique=True),
        sa.Column("title", sa.String(150)),
        sa.Column("percent", sa.Integer()),
        sa.Column("amount", sa.BigInteger()),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="SET NULL")),
        sa.Column("expires_on", sa.Date()),
        sa.Column("max_uses", sa.Integer()),
        sa.Column("new_only", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("referrer_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE")),
        sa.Column("person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE")),
        sa.Column("reward_for", sa.String(200), unique=True),
        sa.Column("created_by", sa.String(64)),
        _created(),
    )
    op.create_index("ix_discount_codes_referrer_id", "discount_codes", ["referrer_id"])
    op.create_index("ix_discount_codes_person_id", "discount_codes", ["person_id"])
    op.create_table(
        "campaigns",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(150), nullable=False),
        sa.Column("audience", sa.String(30), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("code_id", sa.Integer(),
                  sa.ForeignKey("discount_codes.id", ondelete="SET NULL")),
        sa.Column("recipients", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_by", sa.String(64)),
        _created(),
    )
    op.create_table(
        "weekly_check_ins",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("week", sa.Date(), nullable=False),
        *(sa.Column(name, sa.Integer(), nullable=False)
          for name in ("training", "food", "sleep", "energy", "stress")),
        sa.Column("weight", sa.Float()),
        sa.Column("measurement_id", sa.Integer(),
                  sa.ForeignKey("body_measurements.id", ondelete="SET NULL")),
        sa.Column("note", sa.Text()),
        sa.Column("reply", sa.Text()),
        sa.Column("replied_at", sa.DateTime(timezone=True)),
        sa.Column("replied_by", sa.String(64)),
        _created(),
        sa.UniqueConstraint("person_id", "week", name="uq_weekly_check_in_week"),
    )
    op.create_index("ix_weekly_check_ins_person_id", "weekly_check_ins", ["person_id"])
    op.create_index("ix_weekly_check_ins_week", "weekly_check_ins", ["week"])
    with op.batch_alter_table("site_registrations") as table:
        table.add_column(sa.Column("code_id", sa.Integer()))
        table.add_column(sa.Column("discount", sa.BigInteger(), nullable=False,
                                   server_default="0"))
        table.create_foreign_key("fk_site_registrations_code", "discount_codes", ["code_id"],
                                 ["id"], ondelete="SET NULL")
        table.create_index("ix_site_registrations_code_id", ["code_id"])
    op.add_column("persons", sa.Column("no_campaigns", sa.Boolean(), nullable=False,
                                       server_default=sa.false()))
    op.add_column("leads", sa.Column("value", sa.BigInteger()))
    op.add_column("leads", sa.Column("lost_reason", sa.String(20)))


def downgrade() -> None:
    op.drop_column("persons", "no_campaigns")
    op.drop_column("leads", "lost_reason")
    op.drop_column("leads", "value")
    with op.batch_alter_table("site_registrations") as table:
        table.drop_index("ix_site_registrations_code_id")
        table.drop_constraint("fk_site_registrations_code", type_="foreignkey")
        table.drop_column("discount")
        table.drop_column("code_id")
    op.drop_table("weekly_check_ins")
    op.drop_table("campaigns")
    op.drop_table("discount_codes")
