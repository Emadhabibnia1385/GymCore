"""Daily habits: what an athlete does every day outside the gym, and the days they kept to it."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.copy import habit_texts as T
from app.core import clock
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import Habit, HabitKind, HabitLog, Person, Role
from app.models.setting import KEY_HABITS_ON
from app.services import notifications
from app.services import settings as settings_service

MOST = 6  # more than this is not a habit list, it is homework
BADGES = (3, 7, 14, 30, 60, 100)  # days in a row


def is_on(db: Session) -> bool:
    return settings_service.get_bool(db, KEY_HABITS_ON)


def set_on(db: Session, on: bool) -> None:
    settings_service.set_value(db, KEY_HABITS_ON, "1" if on else "0")


def _most(kind: HabitKind) -> int:
    return T.PRESETS[kind.value][3] if kind != HabitKind.CUSTOM else T.CUSTOM_MOST


def most(habit: Habit) -> int:
    return _most(habit.kind)


def of_person(db: Session, person_id: int) -> list[Habit]:
    return list(db.scalars(
        select(Habit).where(Habit.person_id == person_id, Habit.active.is_(True))
        .order_by(Habit.by_coach.desc(), Habit.id)
    ))


def _get(db: Session, habit_id: int, person_id: int) -> Habit:
    row = db.get(Habit, habit_id)
    if row is None or row.person_id != person_id or not row.active:
        raise NotFoundError(T.NOT_FOUND)
    return row


def add(
    db: Session, person: Person, kind: HabitKind, target: int | None = None,
    title: str | None = None, unit: str | None = None, by_coach: bool = False,
) -> Habit:
    if person.role != Role.CLIENT:
        raise NotFoundError(T.NOT_FOUND)
    if kind == HabitKind.CUSTOM:
        name = " ".join((title or "").split())[:80]
        if not name:
            raise ValidationError(T.TITLE)
        measure, wanted = " ".join((unit or "").split())[:20] or None, target or 1
    else:
        name, measure, offered, _ = T.PRESETS[kind.value]
        wanted = target or offered
    if not 1 <= wanted <= _most(kind):
        raise ValidationError(T.TARGET.format(n=_most(kind)))
    now = of_person(db, person.id)
    twin = next((h for h in now if h.kind == kind and h.title == name), None)
    if twin is not None:
        if not by_coach:
            raise ConflictError(T.SAME)
        twin.by_coach, twin.target, twin.unit = True, wanted, measure  # the coach takes it over
        row = twin
    elif len(now) >= MOST:
        raise ConflictError(T.TOO_MANY.format(n=MOST))
    else:
        row = Habit(
            person_id=person.id, kind=kind, title=name, unit=measure, target=wanted,
            by_coach=by_coach, started_on=clock.today(),
        )
        db.add(row)
    db.commit()
    if by_coach:
        words = T.ASSIGNED if measure else T.ASSIGNED_PLAIN
        notifications.notify_person(
            db, person, words.format(title=name, target=wanted, unit=measure)
        )
    return row


def remove(db: Session, person_id: int, habit_id: int, by_coach: bool = False) -> None:
    row = _get(db, habit_id, person_id)
    if row.by_coach and not by_coach:
        raise ConflictError(T.BY_COACH)
    row.active, row.ended_on = False, clock.today()
    db.commit()


def log(db: Session, person_id: int, habit_id: int, amount: int, day: date | None = None) -> None:
    """The day's whole amount, so sending it twice changes nothing."""
    row = _get(db, habit_id, person_id)
    today = clock.today()
    day = day or today
    if not today - timedelta(days=1) <= day <= today:
        raise ValidationError(T.DAY)
    if not 0 <= amount <= most(row):
        raise ValidationError(T.AMOUNT.format(n=most(row)))
    where = select(HabitLog).where(HabitLog.habit_id == row.id, HabitLog.day == day)
    entry = db.scalar(where)
    if entry is None:
        entry = HabitLog(habit_id=row.id, day=day, amount=amount)
        db.add(entry)
    entry.amount = amount
    try:
        db.commit()
    except IntegrityError:  # two presses at once
        db.rollback()
        entry = db.scalar(where)
        entry.amount = amount
        db.commit()


# --- the days ---


@dataclass(frozen=True)
class Day:
    day: date
    done: int
    total: int  # 0: no habit yet on that day

    @property
    def full(self) -> bool:
        return self.total > 0 and self.done == self.total


def _all(db: Session, person_ids: list[int]) -> dict[int, list[Habit]]:
    """Put-away ones too: their days were lived."""
    found: dict[int, list[Habit]] = defaultdict(list)
    for row in db.scalars(select(Habit).where(Habit.person_id.in_(person_ids))):
        found[row.person_id].append(row)
    return found


def _amounts(db: Session, habits: list[Habit], first: date, last: date) -> dict:
    if not habits:
        return {}
    return {
        (habit_id, day): amount for habit_id, day, amount in db.execute(
            select(HabitLog.habit_id, HabitLog.day, HabitLog.amount).where(
                HabitLog.habit_id.in_([h.id for h in habits]), HabitLog.day.between(first, last)
            )
        )
    }


def _days(habits: list[Habit], amounts: dict, first: date, last: date) -> list[Day]:
    """A habit counts from the day it began to the day before it was put away."""
    days = []
    for n in range((last - first).days + 1):
        day = first + timedelta(days=n)
        due = [
            h for h in habits
            if h.started_on <= day and (h.ended_on is None or day < h.ended_on)
        ]
        done = sum(amounts.get((h.id, day), 0) >= h.target for h in due)
        days.append(Day(day, done, len(due)))
    return days


def days(db: Session, person_id: int, first: date, last: date) -> list[Day]:
    habits = _all(db, [person_id])[person_id]
    return _days(habits, _amounts(db, habits, first, last), first, last)


def full_days(db: Session, person_ids: list[int], first: date, last: date) -> dict[int, int]:
    """How many days each of them kept every habit they had."""
    habits = _all(db, person_ids)
    amounts = _amounts(db, [h for rows in habits.values() for h in rows], first, last)
    return {
        i: sum(d.full for d in _days(habits.get(i, []), amounts, first, last)) for i in person_ids
    }


def steps(db: Session, person_ids: list[int], first: date, last: date) -> dict[int, int]:
    found = dict.fromkeys(person_ids, 0)
    found.update(db.execute(
        select(Habit.person_id, func.sum(HabitLog.amount)).join(HabitLog)
        .where(Habit.person_id.in_(person_ids), Habit.kind == HabitKind.STEPS,
               HabitLog.day.between(first, last)).group_by(Habit.person_id)
    ).all())
    return {person_id: int(total) for person_id, total in found.items()}


def today_amounts(db: Session, habits: list[Habit], day: date) -> dict[int, int]:
    return {habit_id: n for (habit_id, _), n in _amounts(db, habits, day, day).items()}


@dataclass(frozen=True)
class Streak:
    now: int
    best: int


def streak(rows: list[Day]) -> Streak:
    """Full days in a row. Today counts once it is done and breaks nothing until it is over."""
    run = best = 0
    for n, day in enumerate(rows):
        if day.full:
            run += 1
        elif n < len(rows) - 1:
            run = 0
        best = max(best, run)
    return Streak(run, best)


def history(db: Session, person_id: int) -> list[Day]:
    """From the first habit to today."""
    first = db.scalar(select(func.min(Habit.started_on)).where(Habit.person_id == person_id))
    return days(db, person_id, first, clock.today()) if first else []
