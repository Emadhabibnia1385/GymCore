"""What a student's first page shows beside the course: today's training, this week, the weight."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.core import clock
from app.models import Course, Workout
from app.services import body as body_service
from app.services import challenges as challenges_service
from app.services import group_classes as classes_service
from app.services import schedule as schedule_service
from app.services import workouts as workouts_service

WEIGHTS = 12  # how many weighings the little chart draws


@dataclass(frozen=True)
class Training:
    workout: Workout
    done: int  # ticked today
    total: int


@dataclass(frozen=True)
class Day:
    day: date
    trained: bool  # came to a class, logged a set, or ticked an exercise
    planned: bool  # a class is due


def training(db: Session, person_id: int) -> Training | None:
    """The newest program the coach sent, and how much of it is ticked today."""
    sent = next(
        (w for w in workouts_service.list_workouts(db, person_id)
         if workouts_service.is_sent(w) and w.items), None,
    )
    if sent is None:
        return None
    ticked = workouts_service.checks(db, sent).get(clock.today(), [])
    return Training(sent, len(ticked), len(sent.items))


def week(db: Session, person_id: int, course: Course | None) -> list[Day]:
    """شنبه to جمعه of this week."""
    today = clock.today()
    first = today - timedelta(days=schedule_service.persian_weekday(today))
    days = [first + timedelta(days=n) for n in range(7)]
    trained = challenges_service.training_days(db, [person_id], days[0], days[-1])[person_id]
    planned = set()
    for slot in schedule_service.build(db, course) if course and not course.is_term else []:
        if slot.status is None and slot.date >= today:
            planned.add(slot.date)
    planned.update(
        c.day for c in classes_service.between(db, today, days[-1], all_of_them=False)
        if any(b.person_id == person_id for b in classes_service.booked(c))
    )
    return [Day(day, day in trained, day in planned) for day in days]


def weights(db: Session, person_id: int) -> list[tuple[date, float]]:
    """Oldest first."""
    rows = [(m.measured_on, m.weight) for m in body_service.measurements(db, person_id)
            if m.weight is not None]
    return rows[-WEIGHTS:]
