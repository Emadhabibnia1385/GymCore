"""Automatic messages in steps: a new student, an unpaid order, a course that was not renewed.

Nothing is planned ahead: each time it runs, it looks at who is in that situation today, so
paying or renewing ends the messages by itself. Off until the coach turns one on, and then
only for what happens from that day on.
"""

from __future__ import annotations

import secrets
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.copy import growth_texts as G
from app.copy import sequence_texts as T
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationError
from app.models import (
    Course,
    CourseStatus,
    MessageSequence,
    Notification,
    NotificationKind,
    OrderStatus,
    Person,
    Role,
    SiteRegistration,
)
from app.notifications import service as ledger
from app.services import crm, discounts, notifications

WELCOME, ORDER, ENDED = TRIGGERS = ("WELCOME", "ORDER", "ENDED")
MAX_STEPS = 10
LATE_DAYS = 2  # a step the server slept through is still sent this long, then it is dropped
FROM_HOUR, TO_HOUR = 9, 21
_KEY = "seq:"


@dataclass(frozen=True)
class Event:
    person: Person
    key: str  # what happened: «course:12»
    day: date
    course: str


@dataclass(frozen=True)
class Sequence:
    trigger: str
    active: bool
    active_since: date | None
    steps: list[dict]
    sent: int  # in the last 30 days


# --- what the coach writes ---


def _known(trigger: str) -> str:
    if trigger not in TRIGGERS:
        raise NotFoundError(T.UNKNOWN)
    return trigger


def _ready(trigger: str) -> list[dict]:
    return [{"id": f"r{n}", "day": day, "text": text}
            for n, (day, text) in enumerate(T.STEPS[trigger])]


def _row(db: Session, trigger: str) -> MessageSequence:
    row = db.get(MessageSequence, _known(trigger))
    if row is None:
        row = MessageSequence(trigger=trigger, active=False, steps=_ready(trigger))
        db.add(row)
    return row


def get(db: Session, trigger: str) -> Sequence:
    """The coach's own, or the ready-made one while nothing was saved."""
    row = db.get(MessageSequence, _known(trigger))
    since = ledger.utcnow() - timedelta(days=30)
    return Sequence(
        trigger, bool(row and row.active), row.active_since if row else None,
        row.steps if row else _ready(trigger),
        db.scalar(select(func.count()).select_from(Notification).where(
            Notification.idempotency_key.startswith(f"{_KEY}{trigger}:"),
            Notification.created_at >= since)) or 0,
    )


def save(db: Session, trigger: str, steps: list[tuple[str | None, int, str]]) -> Sequence:
    """The whole list. A step keeps its id, so whoever got it does not get it again."""
    _known(trigger)
    if not 1 <= len(steps) <= MAX_STEPS:
        raise ValidationError(T.STEP_COUNT)
    days = [day for _, day, _ in steps]
    if len(set(days)) != len(days) or min(days) < 0 or max(days) > 365:
        raise ValidationError(T.STEP_DAY)
    if any(not text.strip() for _, _, text in steps):
        raise ValidationError(T.STEP_TEXT)
    if any(G.LINK in text for _, _, text in steps) and not get_settings().app_base_url:
        raise ValidationError(T.NO_LINK)
    row = _row(db, trigger)
    known = {step["id"] for step in row.steps}
    row.steps = sorted(
        ({"id": id_ if id_ in known else secrets.token_hex(4), "day": day, "text": text.strip()}
         for id_, day, text in steps), key=lambda step: step["day"],
    )
    db.commit()
    return get(db, trigger)


def switch(db: Session, trigger: str, on: bool) -> Sequence:
    row = _row(db, trigger)
    if on and not row.active:
        if any(G.LINK in step["text"] for step in row.steps) and not get_settings().app_base_url:
            raise ValidationError(T.NO_LINK)
        row.active_since = clock.today()
    row.active = on
    db.commit()
    return get(db, trigger)


# --- sending ---


def _link(trigger: str) -> str:
    base = get_settings().app_base_url.rstrip("/")
    if trigger == ENDED:
        return discounts.order_link() or ""
    return f"{base}/payments" if trigger == ORDER else base


def render(trigger: str, text: str, name: str, course: str) -> str:
    return (text.replace(G.NAME, name).replace(T.COURSE, course)
            .replace(G.LINK, _link(trigger)) + G.STOP_LINE)


def _welcome(db: Session, since: date) -> Iterator[Event]:
    """The first course of a student, while it is open."""
    first = select(func.min(Course.id)).group_by(Course.client_id)
    for course in db.scalars(select(Course).where(
        Course.id.in_(first), Course.status == CourseStatus.ACTIVE, Course.start_date >= since,
    )):
        yield Event(course.client, f"course:{course.id}", course.start_date,
                    course.class_type.title)


def _orders(db: Session, since: date) -> Iterator[Event]:
    for order, person in db.execute(
        select(SiteRegistration, Person).join(Person, Person.id == SiteRegistration.person_id)
        .where(SiteRegistration.order_status == OrderStatus.PENDING,
               SiteRegistration.confirmed.is_(True), SiteRegistration.mode != "import")
    ):
        day = clock.local_date(order.created_at)
        if day >= since:
            yield Event(person, f"order:{order.id}", day, order.product or "")


def _ended(db: Session, since: date) -> Iterator[Event]:
    for one in crm.renewal_candidates(db):
        if one.ended_on is not None and one.ended_on >= since:
            yield Event(one.person, f"course:{one.course.id}", one.ended_on,
                        one.course.class_type.title)


_FIND = {WELCOME: _welcome, ORDER: _orders, ENDED: _ended}


def _written_today(db: Session) -> set[int]:
    """One automatic message or campaign a day is enough for anybody."""
    recent = ledger.utcnow() - timedelta(days=1)
    return {
        person_id for person_id, stamp in db.execute(
            select(Notification.person_id, Notification.created_at).where(
                Notification.created_at >= recent,
                or_(Notification.idempotency_key.startswith(_KEY),
                    Notification.idempotency_key.startswith("camp:"))))
        if clock.local_date(stamp) == clock.today()
    }


def run(db: Session) -> int:
    """Queue today's messages in the ledger; the worker delivers them."""
    if not FROM_HOUR <= clock.local_now().hour < TO_HOUR:
        return 0
    today, queued = clock.today(), 0
    rested = _written_today(db)
    for row in db.scalars(select(MessageSequence).where(MessageSequence.active.is_(True))).all():
        for event in list(_FIND[row.trigger](db, row.active_since or today)):
            person, passed = event.person, (today - event.day).days
            # After a gap only the newest step is still worth saying.
            step = max((s for s in row.steps if 0 <= passed - s["day"] <= LATE_DAYS),
                       key=lambda s: s["day"], default=None)
            if (
                step is None or person.id in rested or person.no_campaigns
                or not person.is_active or person.role != Role.CLIENT
                or not notifications.person_targets(person)
            ):
                continue
            if ledger.queue(
                db, person.id, NotificationKind.BROADCAST,
                render(row.trigger, step["text"], person.name, event.course),
                title=T.TITLES[row.trigger],
                idempotency_key=f"{_KEY}{row.trigger}:{step['id']}:{event.key}",
            ) is not None:
                rested.add(person.id)
                queued += 1
    return queued
