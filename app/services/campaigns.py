"""Campaigns: one message to the students it is meant for, and what came of it.

An audience is worked out when it is asked for, never stored. Somebody who got a campaign in
the last week is left out unless the coach insists: a gym that writes every day is muted.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.copy import growth_texts as G
from app.core import clock
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.jalali import gregorian_to_jalali
from app.models import (
    BodyProfile,
    Campaign,
    Course,
    CourseStatus,
    Notification,
    NotificationKind,
    NotificationStatus,
    OrderStatus,
    Payment,
    Person,
    Role,
    SiteRegistration,
    StudentType,
)
from app.notifications import service as ledger
from app.services import crm as crm_service
from app.services import discounts, notifications, receipts, retention
from app.services import payments as payments_service

REST_DAYS = 7
RESULT_DAYS = 30
RECENT_DAYS = 30  # a course that ended within these is a renewal, later it is a win-back
_KEY = "camp:"

SEND, RECENT, NO_BOT, STOPPED = "send", "recent", "no_bot", "stopped"


@dataclass(frozen=True)
class Recipient:
    person: Person
    status: str  # send | recent | no_bot | stopped


@dataclass(frozen=True)
class Result:
    delivered: int
    failed: int
    returned: int  # paid within RESULT_DAYS after it
    revenue: int


# --- who ---


def _ended(db: Session, long_ago: bool) -> set[int]:
    return {
        c.person.id for c in crm_service.renewal_candidates(db)
        if ((c.days_since or 0) > RECENT_DAYS) == long_ago
    }


def _never_bought(db: Session) -> set[int]:
    everyone = set(db.scalars(select(Person.id).where(Person.role == Role.CLIENT)))
    return (
        everyone - set(db.scalars(select(Course.client_id)))
        - set(db.scalars(select(Payment.person_id)))
        - set(db.scalars(select(SiteRegistration.person_id).where(
            SiteRegistration.person_id.is_not(None),
            SiteRegistration.order_status.is_not(None),
            SiteRegistration.order_status != OrderStatus.CANCELLED)))
    )


def _unpaid(db: Session) -> set[int]:
    """Ordered more than a day ago and sent no receipt."""
    yesterday = clock.today() - timedelta(days=1)
    return {
        person_id for person_id, stamp in db.execute(
            select(SiteRegistration.person_id, SiteRegistration.created_at).where(
                SiteRegistration.order_status == OrderStatus.PENDING,
                SiteRegistration.confirmed.is_(True), SiteRegistration.person_id.is_not(None),
                SiteRegistration.mode != "import"))
        if clock.local_date(stamp) <= yesterday
    }


def _loyal(db: Session) -> set[int]:
    many = set(db.scalars(
        select(Course.client_id).group_by(Course.client_id).having(func.count() >= 2)))
    return many & set(db.scalars(
        select(Course.client_id).where(Course.status == CourseStatus.ACTIVE)))


def _birthdays(db: Session) -> set[int]:
    def key(day) -> tuple[int, int]:
        _, jm, jd = gregorian_to_jalali(day.year, day.month, day.day)
        return (12, 29) if (jm, jd) == (12, 30) else (jm, jd)  # a leap day, every year

    near = {key(clock.today() + timedelta(days=n)) for n in range(7)}
    return {
        person_id for person_id, born in db.execute(
            select(BodyProfile.person_id, BodyProfile.birth_date)
            .where(BodyProfile.birth_date.is_not(None)))
        if key(born) in near
    }


def _kind(db: Session, kind: StudentType) -> set[int]:
    return set(db.scalars(select(Person.id).where(Person.student_type == kind)))


_FIND: dict[str, Callable[[Session], set[int]]] = {
    "all": lambda db: set(db.scalars(select(Person.id))),
    "in_person": lambda db: _kind(db, StudentType.IN_PERSON),
    "online": lambda db: _kind(db, StudentType.ONLINE),
    "at_risk": lambda db: {row.person.id for row in retention.at_risk(db) if not row.contacted},
    "ending": lambda db: {course.client_id for course in receipts.ending(db)},
    "ended_recent": lambda db: _ended(db, long_ago=False),
    "ended_long": lambda db: _ended(db, long_ago=True),
    "never_bought": _never_bought,
    "unpaid_order": _unpaid,
    "debtors": lambda db: {c.client_id for c, _ in payments_service.outstanding_courses(db)},
    "loyal": _loyal,
    "birthday": _birthdays,
}


def audience(db: Session, key: str) -> list[Person]:
    """Active students only, by name."""
    if key not in _FIND:
        raise ValidationError(G.AUDIENCE_UNKNOWN)
    ids = _FIND[key](db)
    return [
        person for person in db.scalars(
            select(Person).options(selectinload(Person.identities))
            .where(Person.role == Role.CLIENT, Person.is_active.is_(True)).order_by(Person.name))
        if person.id in ids
    ]


def recipients(db: Session, key: str, include_recent: bool = False) -> list[Recipient]:
    since = ledger.utcnow() - timedelta(days=REST_DAYS)
    rested = set() if include_recent else set(db.scalars(
        select(Notification.person_id).where(
            Notification.idempotency_key.startswith(_KEY), Notification.created_at >= since)
    ))
    return [
        Recipient(person, STOPPED if person.no_campaigns
                  else NO_BOT if not notifications.person_targets(person)
                  else RECENT if person.id in rested else SEND)
        for person in audience(db, key)
    ]


# --- sending ---


def render(text: str, name: str, code: str | None) -> str:
    return (
        text.replace(G.NAME, name).replace(G.CODE, code or "")
        .replace(G.LINK, discounts.order_link(code) or "")
    )


def send(
    db: Session, title: str, key: str, text: str, code_id: int | None = None,
    include_recent: bool = False, by: str | None = None,
) -> Campaign:
    """Queued in the ledger; whoever calls this has it delivered (`ledger.dispatch_due`)."""
    title, text = title.strip()[:150], text.strip()
    if not title:
        raise ValidationError(G.CAMPAIGN_TITLE)
    if not text:
        raise ValidationError(G.CAMPAIGN_TEXT)
    code = None
    if code_id is not None:
        code = discounts.get(db, code_id)
        if not code.active or code.referrer_id or code.person_id or (
            code.expires_on is not None and code.expires_on < clock.today()
        ):
            raise ConflictError(G.CAMPAIGN_CODE)
        if G.CODE not in text and G.LINK not in text:
            text += G.CODE_LINE.replace("{code}", G.CODE)
    elif G.CODE in text:
        raise ValidationError(G.CAMPAIGN_NEEDS_CODE)
    if G.LINK in text and discounts.order_link() is None:
        raise ValidationError(G.CAMPAIGN_NO_LINK)
    people = [r.person for r in recipients(db, key, include_recent) if r.status == SEND]
    if not people:
        raise ConflictError(G.CAMPAIGN_EMPTY)
    row = Campaign(title=title, audience=key, text=text, code=code, recipients=len(people),
                   created_by=by)
    db.add(row)
    db.commit()
    for person in people:
        ledger.queue(
            db, person.id, NotificationKind.BROADCAST,
            render(text, person.name, code.code if code else None) + G.STOP_LINE, title=title,
            idempotency_key=f"{_KEY}{row.id}:{person.id}", created_by=by,
        )
    return row


# --- what came of it ---


def list_campaigns(db: Session, limit: int = 50) -> list[Campaign]:
    return list(db.scalars(select(Campaign).order_by(Campaign.id.desc()).limit(limit)))


def result(db: Session, row: Campaign) -> Result:
    """Whoever paid after it. That they paid because of it is the coach's to judge."""
    people, delivered, failed = set(), 0, 0
    for person_id, status in db.execute(
        select(Notification.person_id, Notification.status)
        .where(Notification.idempotency_key.startswith(f"{_KEY}{row.id}:"))
    ):
        delivered += status == NotificationStatus.SENT
        failed += status == NotificationStatus.FAILED
        people.add(person_id)
    day = clock.local_date(row.created_at)
    # Stamps are whole seconds in the database: one of the same second is after it.
    after = row.created_at - timedelta(seconds=1)
    paid = db.execute(
        select(Payment.person_id, func.sum(Payment.amount)).where(
            Payment.person_id.in_(people), Payment.created_at >= after,
            Payment.paid_at >= day, Payment.paid_at <= day + timedelta(days=RESULT_DAYS))
        .group_by(Payment.person_id)
    ).all() if people else []
    paid = [amount for _, amount in paid if amount > 0]
    return Result(delivered, failed, len(paid), int(sum(paid)))


def get(db: Session, campaign_id: int) -> Campaign:
    row = db.get(Campaign, campaign_id)
    if row is None:
        raise NotFoundError(G.CAMPAIGN_NOT_FOUND)
    return row
