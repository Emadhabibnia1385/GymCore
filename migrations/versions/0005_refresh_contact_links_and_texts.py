"""refresh contact links (new order/labels + bale) and the registration message

Content refresh for existing deployments: clears contact_links, which the app
seeds again at start-up, and updates the registration message.

Revision ID: 0005
Revises: 0004
Create Date: 2026-07-20 00:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = '0005'
down_revision: str | None = '0004'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_REGISTER_TEXT = (
    "🏋️‍♂️ ثبت‌نام در کلاس‌ها\n\n"
    "برای هماهنگی و ثبت‌نام، درباره‌ی این موارد با هم صحبت می‌کنیم:\n"
    "🔹 نوع کلاس\n"
    "🔹 زمان‌بندی جلسات\n"
    "🔹 تعداد جلسات\n"
    "🔹 هزینه\n\n"
    "از یکی از راه‌های ارتباطی زیر با من در تماس باش تا بهترین گزینه را با هم انتخاب کنیم. 👇"
)


def upgrade() -> None:
    # The app seeds its default links at start-up.
    op.execute("DELETE FROM contact_links")

    # Upsert the registration message setting.
    op.execute("DELETE FROM settings WHERE key = 'registration_contact_message'")
    settings_tbl = sa.table("settings", sa.column("key", sa.String), sa.column("value", sa.Text))
    op.bulk_insert(settings_tbl, [{"key": "registration_contact_message", "value": _REGISTER_TEXT}])

    # Remove the old seeded default class types if no course uses them
    # (the coach now creates their own).
    op.execute(
        "DELETE FROM class_types "
        "WHERE key IN ('bodybuilding', 'functional', 'private') "
        "AND id NOT IN (SELECT class_type_id FROM courses)"
    )


def downgrade() -> None:
    # Content refresh — no meaningful reverse (app re-seeds defaults on startup).
    pass
