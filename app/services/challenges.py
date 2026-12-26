"""Challenges: athletes who choose to take part are ranked by what they really did.

Nothing here is typed as a score. Training days come from the ticks, the logged sets and the
coach's attendance; steps and habit days from what each athlete logged themselves.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.copy import habit_texts as T
from app.core import clock
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import (
    AttendanceEvent,
    AttendanceStatus,
    BookingStatus,
    Challenge,
    ChallengeMember,
    ChallengeMetric,
    ClassBooking,
    Course,
    GroupClass,
    Habit,
    HabitKind,
    Person,
    TrainingSession,
    Workout,
    WorkoutCheck,
    WorkoutItem,
)
from app.services import habits as habits_service

LONGEST = 120  # days
_MOST_GOAL = {
    ChallengeMetric.TRAINING_DAYS: LONGEST, ChallengeMetric.HABIT_DAYS: LONGEST,
    ChallengeMetric.STEPS: 10_000_000,
}


def list_all(db: Session) -> list[Challenge]:
    return list(db.scalars(
        select(Challenge).options(selectinload(Challenge.members))
        .order_by(Challenge.ends_on.desc(), Challenge.id.desc())
    ))


def for_athletes(db: Session, person_id: int) -> list[Challenge]:
    """Those still open, and for a month the ended ones they took part in."""
    today = clock.today()
    return [
        c for c in list_all(db)
        if c.ends_on >= today or (
            c.ends_on >= today - timedelta(days=30) and any(m.person_id == person_id
                                                            for m in c.members))
    ]


def get(db: Session, challenge_id: int) -> Challenge:
    row = db.get(Challenge, challenge_id)
    if row is None:
        raise NotFoundError(T.CHALLENGE_NOT_FOUND)
    return row


def save(
    db: Session, title: str, metric: ChallengeMetric, starts_on: date, ends_on: date,
    goal: int | None = None, description: str | None = None, challenge_id: int | None = None,
) -> Challenge:
    title = " ".join((title or "").split())[:80]
    if not title:
        raise ValidationError(T.CHALLENGE_TITLE)
    if not 0 <= (ends_on - starts_on).days < LONGEST:
        raise ValidationError(T.CHALLENGE_DATES)
    if goal is not None and not 1 <= goal <= _MOST_GOAL[metric]:
        raise ValidationError(T.CHALLENGE_GOAL.format(n=_MOST_GOAL[metric]))
    today = clock.today()
    row = get(db, challenge_id) if challenge_id else Challenge()
    if row.id is None and ends_on < today:
        raise ValidationError(T.CHALLENGE_PAST)
    if (
        row.id is not None and row.starts_on <= today and row.members
        and (row.metric, row.starts_on) != (metric, starts_on)
    ):
        raise ConflictError(T.CHALLENGE_LOCKED)
    row.title, row.metric, row.goal = title, metric, goal
    row.starts_on, row.ends_on = starts_on, ends_on
    row.description = (description or "").strip()[:500] or None
    db.add(row)
    db.commit()
    return row


def remove(db: Session, challenge_id: int) -> None:
    db.delete(get(db, challenge_id))
    db.commit()


def join(db: Session, challenge_id: int, person: Person) -> Challenge:
    row = get(db, challenge_id)
    if row.ends_on < clock.today():
        raise ConflictError(T.CHALLENGE_OVER)
    if row.metric == ChallengeMetric.STEPS and not db.scalar(select(Habit.id).where(
        Habit.person_id == person.id, Habit.kind == HabitKind.STEPS, Habit.active.is_(True)
    )):
        raise ConflictError(T.NEEDS_HABIT.format(title=T.PRESETS["STEPS"][0]))
    if not any(m.person_id == person.id for m in row.members):
        db.add(ChallengeMember(challenge_id=row.id, person_id=person.id))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
        db.expire(row, ["members"])
    return row


def leave(db: Session, challenge_id: int, person_id: int) -> None:
    db.execute(delete(ChallengeMember).where(
        ChallengeMember.challenge_id == challenge_id, ChallengeMember.person_id == person_id
    ))
    db.commit()


# --- the table ---


def training_days(
    db: Session, person_ids: list[int], first: date, last: date
) -> dict[int, set[date]]:
    """Every day they trained: a logged set, a ticked exercise, a class they came to."""
    found: dict[int, set[date]] = defaultdict(set)
    if not person_ids:
        return found
    ticked = (
        select(Workout.person_id, WorkoutCheck.day)
        .join(WorkoutItem, WorkoutItem.id == WorkoutCheck.item_id)
        .join(Workout, Workout.id == WorkoutItem.workout_id)
        .where(Workout.person_id.in_(person_ids), WorkoutCheck.day.between(first, last))
    )
    lifted = select(TrainingSession.person_id, TrainingSession.day).where(
        TrainingSession.person_id.in_(person_ids), TrainingSession.day.between(first, last),
        TrainingSession.sets.any(),
    )
    booked = (
        select(ClassBooking.person_id, GroupClass.day).join(GroupClass)
        .where(ClassBooking.person_id.in_(person_ids), GroupClass.day.between(first, last),
               ClassBooking.status == BookingStatus.BOOKED, ClassBooking.attended_at.is_not(None))
    )
    for query in (ticked, lifted, booked):
        for person_id, day in db.execute(query):
            found[person_id].add(day)
    # The latest event of a session date is the one that counts (services/attendance.py).
    newest = (
        select(func.max(AttendanceEvent.id)).join(Course)
        .where(Course.client_id.in_(person_ids), AttendanceEvent.session_date.between(first, last))
        .group_by(AttendanceEvent.course_id, AttendanceEvent.session_date)
    )
    for person_id, day in db.execute(
        select(Course.client_id, AttendanceEvent.session_date).join(Course)
        .where(AttendanceEvent.id.in_(newest), AttendanceEvent.status == AttendanceStatus.PRESENT)
    ):
        found[person_id].add(day)
    return found


@dataclass(frozen=True)
class Rank:
    place: int  # equal scores share a place
    person: Person
    score: int
    reached: bool


def table(db: Session, row: Challenge) -> list[Rank]:
    people = {p.id: p for p in db.scalars(
        select(Person).join(ChallengeMember).where(ChallengeMember.challenge_id == row.id)
    )}
    ids, last = list(people), min(row.ends_on, clock.today())
    if not ids:
        return []
    if last < row.starts_on:
        scores = dict.fromkeys(ids, 0)
    elif row.metric == ChallengeMetric.STEPS:
        scores = habits_service.steps(db, ids, row.starts_on, last)
    elif row.metric == ChallengeMetric.HABIT_DAYS:
        scores = habits_service.full_days(db, ids, row.starts_on, last)
    else:
        trained = training_days(db, ids, row.starts_on, last)
        scores = {i: len(trained[i]) for i in ids}
    ranked = sorted(ids, key=lambda i: (-scores[i], people[i].name))
    higher = {i: sum(other > scores[i] for other in scores.values()) for i in ids}
    return [
        Rank(higher[i] + 1, people[i], scores[i], row.goal is not None and scores[i] >= row.goal)
        for i in ranked
    ]
