"""Checking in at the door: the gym's screen shows a code that changes, the athlete scans it.

The code is worked out from a secret of this gym and the half-minute it is in, and is good for a
minute and a half: long enough to scan, too short to pass around for tomorrow. It proves that
someone saw the screen just now, not that they are standing before it; the coach sees who came
this way and can correct any session as always.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.copy import group_class_texts as T
from app.core import clock
from app.core.exceptions import ConflictError, ValidationError
from app.models import (
    AttendanceStatus,
    BookingStatus,
    ClassBooking,
    CourseStatus,
    GroupClass,
    Person,
    Setting,
)
from app.models.setting import KEY_DOOR_SECRET
from app.services import attendance as attendance_service
from app.services import courses as courses_service
from app.services import group_classes as classes_service
from app.services import schedule as schedule_service

STEP = 30  # seconds a code is on the screen
OLD = 2  # how many past codes still open
EARLY = timedelta(minutes=90)  # before a group class
DIGITS = 8


def _secret(db: Session) -> bytes:
    row = db.get(Setting, KEY_DOOR_SECRET)
    if row is None or not row.value:
        db.merge(Setting(key=KEY_DOOR_SECRET, value=secrets.token_hex(32)))
        try:
            db.commit()
        except IntegrityError:  # two screens opened at once: the first one's stays
            db.rollback()
        db.expire_all()
        row = db.get(Setting, KEY_DOOR_SECRET)
    return row.value.encode()


def _code(secret: bytes, step: int) -> str:
    digest = hmac.new(secret, str(step).encode(), hashlib.sha256).digest()
    return f"{int.from_bytes(digest[:8], 'big') % 10**DIGITS:0{DIGITS}d}"


def current(db: Session, now: float | None = None) -> tuple[str, int]:
    """The code on the screen, and the seconds left until the next one."""
    now = time.time() if now is None else now
    return _code(_secret(db), int(now // STEP)), STEP - int(now % STEP)


def is_good(db: Session, code: str, now: float | None = None) -> bool:
    now = time.time() if now is None else now
    secret, step = _secret(db), int(now // STEP)
    return any([
        hmac.compare_digest(_code(secret, step - n).encode(), (code or "").encode())
        for n in range(OLD + 1)
    ])


@dataclass(frozen=True)
class Arrival:
    title: str
    time: str
    again: bool = False  # it was already recorded
    note: str | None = None


def _classes(db: Session, person: Person) -> list[Arrival]:
    now, found = clock.local_now(), []
    rows = db.scalars(
        select(ClassBooking).join(GroupClass).where(
            ClassBooking.person_id == person.id, ClassBooking.status == BookingStatus.BOOKED,
            GroupClass.day == now.date(), GroupClass.cancelled.is_(False),
        )
    ).all()
    for row in rows:
        begins, ends = (f(row.group_class) for f in (classes_service.starts_at,
                                                     classes_service.ends_at))
        if not begins - EARLY <= now <= ends:
            continue
        again = row.attended_at is not None
        row.attended_at = row.attended_at or datetime.now(UTC)
        found.append(Arrival(row.group_class.title, row.group_class.start, again))
    db.commit()
    return found


def _sessions(db: Session, person: Person) -> list[Arrival]:
    today, found = clock.today(), []
    for course in courses_service.list_courses(
        db, client_id=person.id, status=CourseStatus.ACTIVE
    ):
        if course.is_term:
            continue
        slot = schedule_service.find_slot(schedule_service.build(db, course), today)
        if slot is None:
            continue
        hour = schedule_service.day_time(course, schedule_service.persian_weekday(today))
        if slot.status is None:
            attendance_service.record(
                db, course.id, today, AttendanceStatus.PRESENT, note=T.DOOR_NOTE,
                created_by=f"door:{person.id}",
            )
            found.append(Arrival(course.class_type.title, hour))
        else:
            came = slot.status == AttendanceStatus.PRESENT
            found.append(Arrival(
                course.class_type.title, hour, again=came, note=None if came else T.DOOR_DECIDED
            ))
    return found


def arrive(db: Session, person: Person, code: str) -> list[Arrival]:
    if not is_good(db, code):
        raise ValidationError(T.DOOR_CODE)
    found = _classes(db, person) + _sessions(db, person)
    if not found:
        raise ConflictError(T.DOOR_NOTHING)
    return found
