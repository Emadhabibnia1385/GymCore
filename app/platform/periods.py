"""How long a coach may use the panel, and what happens when that runs out.

    paid until the last day → a few days of grace, nothing changes
    → read only: the coach sees everything and changes nothing; athletes notice nothing
    → closed: only the coach comes in, to pay; the bots rest

Nothing is ever deleted, and a payment opens everything again at once.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.core.tenancy import CLOSED, OPEN, READ_ONLY
from app.platform.models import Period, PlatformSetting

DEFAULTS = {
    "trial_days": "14", "grace_days": "5", "close_days": "30",
    "card_number": "", "card_name": "", "support": "", "sales_open": "1",
    "signup_open": "0", "signup_daily": "20",
}


@dataclass(frozen=True)
class Rules:
    grace_days: int
    close_days: int  # of being read only


def setting(db: Session, key: str) -> str:
    row = db.get(PlatformSetting, key)
    return row.value if row is not None else DEFAULTS[key]


def rules(db: Session) -> Rules:
    return Rules(int(setting(db, "grace_days")), int(setting(db, "close_days")))


def last_day(periods: Iterable[Period]) -> date | None:
    return max((p.ends_on for p in periods), default=None)


def access(ends_on: date | None, today: date, by: Rules) -> str:
    if ends_on is None:
        return CLOSED
    late = (today - ends_on).days
    if late <= by.grace_days:
        return OPEN
    return READ_ONLY if late <= by.grace_days + by.close_days else CLOSED


def read_only_from(ends_on: date, by: Rules) -> date:
    return ends_on + timedelta(days=by.grace_days + 1)


def next_span(periods: Iterable[Period], days: int, today: date) -> tuple[date, date]:
    """The next days bought: after what is already paid for, or from today."""
    last = last_day(periods)
    start = last + timedelta(days=1) if last is not None and last >= today else today
    return start, start + timedelta(days=days - 1)


def current(periods: Iterable[Period], today: date) -> Period | None:
    """The period of today, or else the last one there was."""
    rows = sorted(periods, key=lambda p: (p.ends_on, p.id))
    return next((p for p in rows if p.starts_on <= today <= p.ends_on), rows[-1] if rows else None)
