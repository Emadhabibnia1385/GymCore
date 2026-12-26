"""Weekly check-ins: the student's week in one minute, and the coach's answer.

A week runs شنبه to جمعه on the coach's clock. Until the coach answers, sending again changes
the same week; afterwards it is closed, so an answer never belongs to words that changed.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.copy import growth_texts as G
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import (
    CheckIn,
    Course,
    CourseStatus,
    NotificationKind,
    Person,
    Role,
    StudentType,
    WeeklyCheckIn,
)
from app.models.setting import KEY_CHECKIN_DAY, KEY_CHECKIN_ON
from app.notifications import service as ledger
from app.services import body as body_service
from app.services import notifications
from app.services import schedule as schedule_service
from app.services import settings as settings_service

SCORES = ("training", "food", "sleep", "energy", "stress")
FROM_HOUR = 10  # nobody is asked at night
_SETTLED = timedelta(days=3)  # a course that has just started has no week to tell yet


def is_on(db: Session) -> bool:
    return settings_service.get_bool(db, KEY_CHECKIN_ON)


def week_of(day: date | None = None) -> date:
    day = day or clock.today()
    return day - timedelta(days=schedule_service.persian_weekday(day))


def is_low(row: WeeklyCheckIn) -> bool:
    """A week the coach should not leave unanswered."""
    return min(row.training, row.food, row.energy) <= 2 or row.stress >= 5


def of_person(db: Session, person_id: int, limit: int = 26) -> list[WeeklyCheckIn]:
    """Newest first."""
    return list(db.scalars(
        select(WeeklyCheckIn).where(WeeklyCheckIn.person_id == person_id)
        .order_by(WeeklyCheckIn.week.desc()).limit(limit)
    ))


def _weigh(db: Session, row: WeeklyCheckIn, weight: float) -> None:
    """Into the body measurements: this week's own row, other sizes in it untouched."""
    old = row.measurement
    sizes = {key: getattr(old, key) for key in body_service.SIZES} if old else {}
    saved = body_service.save_measurement(
        db, row.person_id, old.measured_on if old else clock.today(),
        {**sizes, "weight": weight}, old.id if old else None,
    )
    row.measurement = saved


def submit(
    db: Session, person: Person, scores: dict[str, int], weight: float | None = None,
    note: str | None = None,
) -> WeeklyCheckIn:
    if not is_on(db) or person.role != Role.CLIENT:
        raise NotFoundError(G.CHECKIN_OFF)
    week = week_of()
    row = db.scalar(select(WeeklyCheckIn).where(
        WeeklyCheckIn.person_id == person.id, WeeklyCheckIn.week == week))
    fresh = row is None
    if row is None:
        row = WeeklyCheckIn(person_id=person.id, week=week)
    elif row.reply:
        raise ConflictError(G.CHECKIN_ANSWERED)
    for key in SCORES:
        setattr(row, key, scores[key])
    row.note = (note or "").strip()[:2000] or None
    db.add(row)
    try:
        db.commit()
    except IntegrityError:  # the same press, twice at once
        db.rollback()
        raise ConflictError(G.CHECKIN_ANSWERED) from None
    if weight is not None:
        _weigh(db, row, weight)
        row.weight = weight
        db.commit()
    if fresh:
        notifications.notify_owner(G.CHECKIN_ARRIVED.format(name=person.name))
    return row


# --- the coach ---


def waiting(db: Session) -> list[WeeklyCheckIn]:
    """Not answered yet, from the last four weeks: bad weeks first, then the oldest."""
    return sorted(db.scalars(
        select(WeeklyCheckIn).options(selectinload(WeeklyCheckIn.person))
        .where(WeeklyCheckIn.reply.is_(None), WeeklyCheckIn.week >= week_of() - timedelta(weeks=4))
        .order_by(WeeklyCheckIn.created_at, WeeklyCheckIn.id)
    ), key=lambda row: not is_low(row))


def count_waiting(db: Session) -> int:
    return len(waiting(db))


def answered(db: Session, limit: int = 50) -> list[WeeklyCheckIn]:
    return list(db.scalars(
        select(WeeklyCheckIn).options(selectinload(WeeklyCheckIn.person)).where(WeeklyCheckIn.reply.is_not(None))
        .order_by(WeeklyCheckIn.replied_at.desc(), WeeklyCheckIn.id.desc()).limit(limit)
    ))


def expected(db: Session) -> list[Person]:
    """Who is asked every week: remote students with a running course, a few days into it."""
    since = clock.today() - _SETTLED
    return list(db.scalars(
        select(Person).where(
            Person.role == Role.CLIENT, Person.is_active.is_(True),
            Person.student_type == StudentType.ONLINE,
            Person.id.in_(select(Course.client_id).where(
                Course.status == CourseStatus.ACTIVE, Course.start_date <= since)),
        ).order_by(Person.name)
    ))


def reported(db: Session, since: date) -> set[int]:
    """Who sent the monthly report since then: it asks the same questions and more."""
    return set(db.scalars(select(CheckIn.person_id).where(CheckIn.day >= since)))


def missing(db: Session) -> list[Person]:
    """Expected this week and not heard from, in a check-in or in a monthly report."""
    week = week_of()
    sent = set(db.scalars(select(WeeklyCheckIn.person_id).where(WeeklyCheckIn.week == week)))
    sent |= reported(db, week)
    return [person for person in expected(db) if person.id not in sent]


def before(db: Session, rows: list[WeeklyCheckIn]) -> dict[int, float]:
    """For each row, the weight of the last check-in before it that had one."""
    found = {}
    for row in rows:
        weight = db.scalar(
            select(WeeklyCheckIn.weight).where(
                WeeklyCheckIn.person_id == row.person_id, WeeklyCheckIn.week < row.week,
                WeeklyCheckIn.weight.is_not(None),
            ).order_by(WeeklyCheckIn.week.desc()).limit(1)
        )
        if weight is not None:
            found[row.id] = weight
    return found


def reply(db: Session, check_in_id: int, text: str, by: str) -> WeeklyCheckIn:
    row = db.get(WeeklyCheckIn, check_in_id)
    if row is None:
        raise NotFoundError(G.CHECKIN_NOT_FOUND)
    text = (text or "").strip()[:2000]
    if not text:
        raise ValidationError(G.CHECKIN_REPLY_EMPTY)
    row.reply, row.replied_by = text, by
    row.replied_at = datetime.now(UTC).replace(tzinfo=None)
    db.commit()
    notifications.notify_person(db, row.person, G.CHECKIN_REPLIED.format(reply=text))
    return row


def latest(db: Session) -> dict[int, WeeklyCheckIn]:
    """Each student's newest one."""
    newest = select(func.max(WeeklyCheckIn.week)).where(
        WeeklyCheckIn.person_id == Person.id).correlate(Person).scalar_subquery()
    return {row.person_id: row for row in db.scalars(
        select(WeeklyCheckIn).join(Person, Person.id == WeeklyCheckIn.person_id)
        .where(WeeklyCheckIn.week == newest)
    )}


# --- the reminder ---


def remind(db: Session) -> int:
    """Once a week, from the chosen day on, whoever has not written yet. The worker sends it."""
    if not is_on(db):
        return 0
    now = clock.local_now()
    day = settings_service.get_int(db, KEY_CHECKIN_DAY, 6)
    if schedule_service.persian_weekday(now.date()) < day or now.hour < FROM_HOUR:
        return 0
    base, week = get_settings().app_base_url.rstrip("/"), week_of(now.date())
    queued = 0
    for person in missing(db):
        if not notifications.person_targets(person):
            continue
        text = G.CHECKIN_ASK.format(name=person.name) + (f"\n{base}/check-in" if base else "")
        queued += ledger.queue(
            db, person.id, NotificationKind.MANUAL, text,
            idempotency_key=f"weekly:{person.id}:{week.isoformat()}",
        ) is not None
    return queued
