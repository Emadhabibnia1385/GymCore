"""Telling a coach that their subscription is ending, each stage once."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import or_, update

from app.copy import platform_texts as T
from app.core import clock, tenancy
from app.core.jalali import format_jalali
from app.platform import coaches, periods
from app.platform.db import platform_scope
from app.platform.models import Account
from app.services import notifications

_BEFORE = (1, 3, 7)  # days


def stage(ends_on: date, today: date, rules: periods.Rules) -> str | None:
    left = (ends_on - today).days
    if left > 0:
        return next((str(n) for n in _BEFORE if left <= n), None)
    if left == 0:
        return "last"
    return "grace" if -left <= rules.grace_days else "read_only"


def remind() -> bool:
    """For the current coach; True when something was sent."""
    workspace = tenancy.current()
    settings = workspace.settings
    if workspace.is_main or not (settings.telegram_owner_ids or settings.bale_owner_ids):
        return False  # nobody to tell yet; the panel shows it too
    today, url = clock.today(), f"{settings.app_base_url}/subscription"
    with platform_scope() as db:
        rules = periods.rules(db)
        account = coaches.get(db, workspace.id).account
        ends_on = periods.last_day(account.periods)
        now = stage(ends_on, today, rules) if ends_on else None
        if now is None:
            return False
        mark = f"{ends_on.isoformat()}:{now}"
        if db.execute(
            update(Account).where(
                Account.id == account.id, or_(Account.warned.is_(None), Account.warned != mark)
            ).values(warned=mark).execution_options(synchronize_session=False)
        ).rowcount != 1:
            return False
        grace_end = format_jalali(ends_on + timedelta(days=rules.grace_days))
    text = {
        "last": T.WARN_LAST, "grace": T.WARN_GRACE, "read_only": T.WARN_READ_ONLY,
    }.get(now, T.WARN_BEFORE)
    notifications.notify_owner(text.format(
        until=grace_end if now == "grace" else format_jalali(ends_on),
        days=(ends_on - today).days, url=url,
    ))
    return True
