"""Group classes: a capacity, a waiting list that moves by itself, and who came.

Whoever changes a class's places first writes its `turn`. The database makes the next one wait for
that, so the last place is never given twice, on SQLite as on PostgreSQL.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.copy import group_class_texts as T
from app.core import clock
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.jalali import format_jalali
from app.models import BookingStatus, ClassBooking, GroupClass, Person, Role
from app.services import notifications
from app.services.schedule import weekday_name

MAX_CAPACITY, MAX_WEEKS = 500, 26
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def starts_at(row: GroupClass) -> datetime:
    """On the gym's own clock."""
    hour, minute = map(int, row.start.split(":"))
    return datetime.combine(row.day, time(hour, minute), clock.local_now().tzinfo)


def ends_at(row: GroupClass) -> datetime:
    return starts_at(row) + timedelta(minutes=row.minutes)


def _when(row: GroupClass) -> dict[str, str]:
    return {
        "title": row.title, "time": row.start,
        "day": f"{weekday_name(row.day)} {format_jalali(row.day)}",
    }


def get(db: Session, class_id: int) -> GroupClass:
    row = db.get(GroupClass, class_id)
    if row is None:
        raise NotFoundError(T.NOT_FOUND)
    return row


def between(db: Session, first: date, last: date, all_of_them: bool = True) -> list[GroupClass]:
    stmt = (
        select(GroupClass)
        .options(selectinload(GroupClass.bookings).selectinload(ClassBooking.person))
        .where(GroupClass.day.between(first, last)).order_by(GroupClass.day, GroupClass.start)
    )
    if not all_of_them:
        stmt = stmt.where(GroupClass.cancelled.is_(False))
    return list(db.scalars(stmt))


def booked(row: GroupClass) -> list[ClassBooking]:
    return sorted(
        (b for b in row.bookings if b.status == BookingStatus.BOOKED), key=lambda b: b.person.name
    )


def waiting(row: GroupClass) -> list[ClassBooking]:
    """The longest waiting first."""
    return sorted(
        (b for b in row.bookings if b.status == BookingStatus.WAITING),
        key=lambda b: (b.queued_at, b.id),
    )


# --- the coach ---


def _clock(raw: str) -> str:
    match = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", (raw or "").translate(_DIGITS))
    if match is None or int(match[1]) > 23 or int(match[2]) > 59:
        raise ValidationError(T.TIME)
    return f"{int(match[1]):02d}:{match[2]}"


def _checked(
    title: str, day: date, start: str, minutes: int, capacity: int, cancel_hours: int,
    place: str | None, note: str | None,
) -> dict:
    title = " ".join((title or "").split())[:80]
    if not title:
        raise ValidationError(T.TITLE)
    if not 10 <= minutes <= 300:
        raise ValidationError(T.MINUTES)
    if not 1 <= capacity <= MAX_CAPACITY:
        raise ValidationError(T.CAPACITY.format(n=MAX_CAPACITY))
    if not 0 <= cancel_hours <= 72:
        raise ValidationError(T.CANCEL_HOURS)
    return {
        "title": title, "day": day, "start": _clock(start), "minutes": minutes,
        "capacity": capacity, "cancel_hours": cancel_hours,
        "place": " ".join((place or "").split())[:80] or None,
        "note": (note or "").strip()[:500] or None,
    }


def create(
    db: Session, title: str, day: date, start: str, minutes: int, capacity: int,
    cancel_hours: int = 3, place: str | None = None, note: str | None = None, weeks: int = 1,
) -> list[GroupClass]:
    """One class, or the same one on this weekday for `weeks` weeks."""
    if not 1 <= weeks <= MAX_WEEKS:
        raise ValidationError(T.WEEKS.format(n=MAX_WEEKS))
    values = _checked(title, day, start, minutes, capacity, cancel_hours, place, note)
    rows = [
        GroupClass(**{**values, "day": day + timedelta(weeks=n)}) for n in range(weeks)
    ]
    if starts_at(rows[0]) <= clock.local_now():
        raise ValidationError(T.PAST)
    db.add_all(rows)
    db.commit()
    return rows


def _hold(db: Session, class_id: int) -> GroupClass:
    """Everyone else who wants to change this class now waits until we commit."""
    db.execute(
        update(GroupClass).where(GroupClass.id == class_id).values(turn=GroupClass.turn + 1)
        .execution_options(synchronize_session=False)
    )
    db.expire_all()
    return get(db, class_id)


def _open(row: GroupClass) -> None:
    if row.cancelled:
        raise ConflictError(T.CANCELLED_CLASS)
    if starts_at(row) <= clock.local_now():
        raise ConflictError(T.STARTED)


def _tell(db: Session, rows: list[ClassBooking], text: str) -> None:
    for row in rows:
        notifications.notify_person(db, row.person, text)


def _promote(row: GroupClass) -> list[ClassBooking]:
    """Free places go to the head of the queue."""
    free = max(0, row.capacity - len(booked(row)))
    lucky = waiting(row)[:free]
    for booking in lucky:
        booking.status = BookingStatus.BOOKED
    return lucky


def edit(
    db: Session, class_id: int, title: str, day: date, start: str, minutes: int, capacity: int,
    cancel_hours: int = 3, place: str | None = None, note: str | None = None,
) -> GroupClass:
    values = _checked(title, day, start, minutes, capacity, cancel_hours, place, note)
    row = _hold(db, class_id)
    try:
        _open(row)
        taken = len(booked(row))
        if capacity < taken:
            raise ConflictError(T.FULLER.format(n=taken))
        before = (row.day, row.start)
        for key, value in values.items():
            setattr(row, key, value)
        if starts_at(row) <= clock.local_now():
            raise ValidationError(T.PAST)
    except Exception:
        db.rollback()
        raise
    known = [b for b in row.bookings if b.status != BookingStatus.CANCELLED]
    lucky = _promote(row)
    db.commit()
    if (row.day, row.start) != before:
        _tell(db, known, T.CHANGED.format(**_when(row)))
    _tell(db, lucky, T.PROMOTED.format(**_when(row)))
    return row


def call_off(db: Session, class_id: int) -> GroupClass:
    row = _hold(db, class_id)
    try:
        _open(row)
    except Exception:
        db.rollback()
        raise
    row.cancelled = True
    db.commit()
    _tell(db, [b for b in row.bookings if b.status != BookingStatus.CANCELLED],
          T.OFF.format(**_when(row)))
    return row


def delete(db: Session, class_id: int) -> None:
    row = get(db, class_id)
    if any(b.status != BookingStatus.CANCELLED for b in row.bookings):
        raise ConflictError(T.HAS_BOOKINGS)
    db.delete(row)
    db.commit()


def set_attended(db: Session, class_id: int, person_id: int, came: bool) -> GroupClass:
    row = get(db, class_id)
    booking = next((b for b in booked(row) if b.person_id == person_id), None)
    if booking is None:
        raise NotFoundError(T.NOT_BOOKED)
    booking.attended_at = (booking.attended_at or datetime.now(UTC)) if came else None
    db.commit()
    return row


# --- the athlete ---


def of(row: GroupClass, person_id: int) -> ClassBooking | None:
    return next((b for b in row.bookings
                 if b.person_id == person_id and b.status != BookingStatus.CANCELLED), None)


def place_in_queue(row: GroupClass, person_id: int) -> int | None:
    return next(
        (n for n, b in enumerate(waiting(row), start=1) if b.person_id == person_id), None
    )


def book(db: Session, class_id: int, person: Person) -> GroupClass:
    """A place, or one in the queue; asking twice changes nothing."""
    if person.role != Role.CLIENT:
        raise NotFoundError(T.NOT_FOUND)
    person_id = person.id
    row = _hold(db, class_id)
    try:
        _open(row)
    except Exception:
        db.rollback()
        raise
    booking = next((b for b in row.bookings if b.person_id == person_id), None)
    if booking is None or booking.status == BookingStatus.CANCELLED:
        full = len(booked(row)) >= row.capacity
        if booking is None:
            booking = ClassBooking(class_id=row.id, person_id=person_id)
            row.bookings.append(booking)
        booking.status = BookingStatus.WAITING if full else BookingStatus.BOOKED
        booking.queued_at, booking.attended_at = datetime.now(UTC), None
    db.commit()
    db.expire_all()
    return get(db, class_id)


def may_cancel(row: GroupClass, booking: ClassBooking) -> bool:
    """Leaving the queue is always fine; a place is given back while someone else can still come."""
    if booking.status == BookingStatus.WAITING:
        return clock.local_now() < starts_at(row)
    return clock.local_now() < starts_at(row) - timedelta(hours=row.cancel_hours)


def give_back(db: Session, class_id: int, person_id: int, by_coach: bool = False) -> GroupClass:
    row = _hold(db, class_id)
    try:
        booking = of(row, person_id)
        if booking is None:
            raise NotFoundError(T.NOT_BOOKED)
        _open(row)
        if not by_coach and not may_cancel(row, booking):
            raise ConflictError(T.TOO_LATE.format(n=row.cancel_hours))
    except Exception:
        db.rollback()
        raise
    booking.status = BookingStatus.CANCELLED
    lucky = _promote(row)
    db.commit()
    _tell(db, lucky, T.PROMOTED.format(**_when(row)))
    db.expire_all()
    return get(db, class_id)
