"""Everybody the platform is sold to, from the order form to a paying coach.

Someone without a panel is where the owner puts them (new, talking, lost). Once there is a panel
nobody keeps a stage by hand: the subscription says whether it is a trial, paid for, or over.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.copy import platform_texts as T
from app.core import clock
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.phone import is_valid_phone, normalize_phone
from app.platform import periods
from app.platform.db import platform_scope
from app.platform.models import (
    Account,
    Lead,
    LeadNote,
    LeadStage,
    PeriodKind,
    PlatformSetting,
)

KINDS = tuple(T.LEAD_KINDS)
SIZES = tuple(T.LEAD_SIZES)
SOURCES = tuple(T.LEAD_SOURCES)
TRIAL, CUSTOMER, ENDED = "TRIAL", "CUSTOMER", "ENDED"
_TOLD = "follow_ups_told"  # the last day; not among the owner's own settings
_A_DAY = 100  # orders of new people, so that nobody can fill the list


@dataclass(frozen=True)
class About:
    """What somebody wrote about themselves in the order form."""

    business: str = ""
    city: str = ""
    kind: str | None = None
    size: str | None = None
    source: str = "OTHER"
    wants: str = ""


def _line(raw: str | None, limit: int) -> str | None:
    return " ".join((raw or "").split())[:limit] or None


def _one_of(value: str | None, allowed: tuple[str, ...]) -> str | None:
    if value and value not in allowed:
        raise ValidationError(T.LEAD_CHOICE)
    return value or None


def _fill(row: Lead, about: About) -> None:
    row.business, row.city = _line(about.business, 120), _line(about.city, 60)
    row.kind, row.size = _one_of(about.kind, KINDS), _one_of(about.size, SIZES)
    row.source = _one_of(about.source, SOURCES) or "OTHER"
    row.wants = (about.wants or "").strip()[:2000] or None


def order(db: Session, name: str, phone: str, about: About) -> Lead:
    """From the order form. The same number again is the same person, who asked once more."""
    if about.source == "OWNER":
        raise ValidationError(T.LEAD_CHOICE)
    row = db.scalar(
        select(Lead).where(Lead.phone == phone, Lead.account_id.is_(None))
        .order_by(Lead.id.desc()).limit(1)
    )
    if row is not None:
        # Whoever knows a number may write here, so what is known already stays as it is.
        again = Lead()
        _fill(again, about)
        said = [getattr(again, field) for field in ("business", "city", "wants")]
        db.add(LeadNote(lead_id=row.id, actor=name[:80], text="\n".join(
            [T.LEAD_AGAIN, *(line for line in said if line)])))
        for field in ("business", "city", "kind", "size", "wants"):
            if getattr(row, field) is None:
                setattr(row, field, getattr(again, field))
        if row.stage == LeadStage.LOST:  # changed their mind
            row.stage, row.lost_reason = LeadStage.NEW, None
        db.flush()
        return row
    midnight = datetime.combine(clock.today(), time(), tzinfo=clock.local_now().tzinfo)
    since = midnight.astimezone(UTC).replace(tzinfo=None)
    if db.scalar(select(func.count(Lead.id)).where(Lead.created_at >= since)) >= _A_DAY:
        raise ConflictError(T.LEAD_MANY)
    row = Lead(name=name, phone=phone)
    _fill(row, about)
    db.add(row)
    db.flush()
    return row


def attach(db: Session, account: Account, lead_id: int | None) -> None:
    """Everybody with a panel is in the list too: who ordered it, or somebody new."""
    row = get(db, lead_id) if lead_id else Lead(source="OWNER")
    if row.account_id is not None:
        raise ConflictError(T.LEAD_HAS_PANEL)
    row.name, row.phone = account.name, account.phone
    row.account, row.lost_reason = account, None
    db.add(row)


def get(db: Session, lead_id: int) -> Lead:
    row = db.get(Lead, lead_id)
    if row is None:
        raise NotFoundError(T.LEAD_NOT_FOUND)
    return row


def everyone(db: Session) -> list[Lead]:
    return list(db.scalars(select(Lead).order_by(Lead.id.desc()).options(
        selectinload(Lead.notes),
        selectinload(Lead.account).selectinload(Account.periods),
        selectinload(Lead.account).selectinload(Account.workspaces),
    )))


def stage(row: Lead, today: date) -> str:
    if row.account is None:
        return row.stage.value
    held = row.account.periods
    if any(p.kind == PeriodKind.PAID and p.ends_on >= today for p in held):
        return CUSTOMER
    last = periods.last_day(held)
    return TRIAL if last is not None and last >= today else ENDED


def save(
    db: Session, lead_id: int | None, name: str, raw_phone: str | None, about: About,
    where: str, lost_reason: str | None, follow_up_on: date | None,
) -> Lead:
    """By the owner, for somebody new (no id) or known."""
    row = get(db, lead_id) if lead_id else Lead()
    phone = normalize_phone(raw_phone or "")
    if phone and not is_valid_phone(phone):
        raise ValidationError(T.BAD_PHONE)
    if row.account_id is None:  # with a panel, the name and number are changed there
        row.name, row.phone = _line(name, 120) or "", phone or None
        if not row.name:
            raise ValidationError(T.LEAD_NAME)
        if where not in LeadStage.__members__:
            raise ValidationError(T.LEAD_CHOICE)
        row.stage = LeadStage(where)
        row.lost_reason = _line(lost_reason, 300) if row.stage == LeadStage.LOST else None
    _fill(row, about)
    row.follow_up_on = None if row.stage == LeadStage.LOST else follow_up_on
    db.add(row)
    db.flush()
    return row


def note(db: Session, lead_id: int, text: str, actor: str) -> None:
    text = (text or "").strip()[:2000]
    if not text:
        raise ValidationError(T.LEAD_NOTE)
    row = get(db, lead_id)
    db.add(LeadNote(lead_id=row.id, actor=actor[:80], text=text))
    # Somebody who was written to is not new any more.
    if row.account_id is None and row.stage == LeadStage.NEW:
        row.stage = LeadStage.TALKING


def remove(db: Session, lead_id: int) -> None:
    """A wrong or joking order. Somebody with a panel stays."""
    row = get(db, lead_id)
    if row.account_id is not None:
        raise ConflictError(T.LEAD_HAS_PANEL)
    db.delete(row)


def due(db: Session, today: date) -> list[Lead]:
    return list(db.scalars(
        select(Lead).where(Lead.follow_up_on <= today).order_by(Lead.follow_up_on, Lead.id)))


def waiting(db: Session, today: date) -> int:
    """New orders nobody has answered, and calls whose day has come; each person once."""
    return db.scalar(select(func.count(Lead.id)).where(
        (Lead.follow_up_on <= today)
        | (Lead.account_id.is_(None) & (Lead.stage == LeadStage.NEW))
    ))


def remind() -> str | None:
    """Once a day, what to tell the owner about today's calls."""
    today = clock.today()
    with platform_scope() as db:
        rows = [row for row in due(db, today) if row.follow_up_on == today]
        told = db.get(PlatformSetting, _TOLD)
        if not rows or (told is not None and told.value == today.isoformat()):
            return None
        db.merge(PlatformSetting(key=_TOLD, value=today.isoformat()))
        names = "\n".join(
            f"• {(row.account or row).name}" for row in rows[:20])
        return T.OWNER_FOLLOW_UPS.format(count=len(rows), names=names)
