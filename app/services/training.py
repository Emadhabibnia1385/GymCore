"""The live workout: what an athlete really lifts, set by set.

- One visit is open at a time. Opening the same program again goes back to it; one left open is
  closed at its last set, or thrown away if it has none.
- Logging the same set again corrects it, so a phone that lost the network can simply send again.
- A set heavier (by its 1RM) than everything before it is a record. When the visit is finished the
  best one becomes an `ExerciseRecord`, which is what a program's percentages are worked out from.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.copy import training_texts as T
from app.core import clock
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import (
    ExerciseRecord,
    Person,
    TrainingSession,
    TrainingSet,
    Workout,
    WorkoutCheck,
    WorkoutItem,
)
from app.services import records as records_service
from app.services import workouts as workouts_service

MAX_REPS = 200
MAX_SET_NO = 30
FORGOTTEN = timedelta(hours=6)  # nobody trains this long; the visit was left open
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫", "01234567890123456789.")


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


# --- the program as a list of sets to do ---


@dataclass(frozen=True)
class Slot:
    """One set to do: what the coach asked for, in his words."""

    no: int
    reps: str | None
    weight: str | None
    kilos: tuple[float | None, ...]  # the same as figures, one for each movement of the line
    rest: int | None  # seconds


def _count(text: str | None) -> int:
    """«4», «۴ ست» or «3-4» as a number of sets; anything else is one."""
    match = re.search(r"\d+", (text or "").translate(_DIGITS))
    return min(max(int(match[0]), 1), 10) if match else 1


def rest_seconds(text: str | None) -> int | None:
    """«90», «90 ثانیه», «2 دقیقه», «1:30» or «60s» in seconds; None when it says no time."""
    raw = (text or "").translate(_DIGITS).strip().lower()
    clocked = re.search(r"(\d{1,2}):(\d{2})", raw)
    if clocked:
        value = int(clocked[1]) * 60 + int(clocked[2])
    else:
        match = re.search(r"\d+(?:\.\d+)?", raw)
        if match is None:
            return None
        value = float(match[0])
        in_minutes = re.search(r"دقیقه|min|m\b|'", raw) is not None
        in_seconds = re.search(r"ثانیه|sec|s\b|\"", raw) is not None
        if in_minutes or (not in_seconds and value <= 10):  # a bare «2» is two minutes
            value *= 60
    return int(value) if 5 <= value <= 1800 else None


def plan(workout: Workout) -> dict[int, list[Slot]]:
    """Item id → its sets in order. An item without figures (cardio, a stretch) has none."""
    known = records_service.Figures(workout)
    between = rest_seconds(workout.rest_between)
    slots: dict[int, list[Slot]] = {}
    for item in workout.items:
        rows: list[Slot] = []
        for line in item.sets if item.exercise_id else []:
            weight = known.weight(item, line)
            parts = (weight or "").split("+")
            kilos = tuple(records_service.kilos(part) for part in parts)
            for _ in range(_count(line.sets)):
                rows.append(Slot(
                    len(rows) + 1, line.reps, weight, kilos, rest_seconds(line.rest) or between
                ))
        slots[item.id] = rows[:MAX_SET_NO]
    return slots


# --- the visit ---


def of_person(db: Session, person_id: int, limit: int = 60) -> list[TrainingSession]:
    """Finished visits, newest first."""
    return list(db.scalars(
        select(TrainingSession).options(selectinload(TrainingSession.sets))
        .where(TrainingSession.person_id == person_id, TrainingSession.finished_at.is_not(None))
        .order_by(TrainingSession.day.desc(), TrainingSession.id.desc()).limit(limit)
    ))


def get(db: Session, session_id: int, person_id: int | None = None) -> TrainingSession:
    row = db.get(TrainingSession, session_id)
    if row is None or (person_id is not None and row.person_id != person_id):
        raise NotFoundError(T.NOT_FOUND)
    return row


def _put_away(db: Session, row: TrainingSession) -> None:
    if row.sets:
        _close(db, row, max(_aware(s.logged_at) for s in row.sets))
    else:
        db.delete(row)
        db.commit()


def open_one(db: Session, person_id: int) -> TrainingSession | None:
    """The visit still running, once those left open are put away."""
    rows = db.scalars(
        select(TrainingSession).where(
            TrainingSession.person_id == person_id, TrainingSession.finished_at.is_(None)
        ).order_by(TrainingSession.id.desc())
    ).all()
    running = None
    for row in rows:
        fresh = _now() - _aware(row.started_at) < FORGOTTEN
        if running is None and fresh and row.workout is not None:
            running = row
        else:
            _put_away(db, row)
    return running


def start(db: Session, person: Person, workout_id: int) -> TrainingSession:
    workout = workouts_service.open_for(db, workout_id, person.id)
    if workout is None:
        raise NotFoundError(T.NO_PROGRAM)
    running = open_one(db, person.id)
    if running is not None and running.workout_id == workout.id:
        return running
    if running is not None:
        _put_away(db, running)
    row = TrainingSession(
        person_id=person.id, workout_id=workout.id, title=workout.title, day=clock.today(),
        started_at=_now(),
    )
    db.add(row)
    db.commit()
    return row


def _item(row: TrainingSession, item_id: int, exercise_id: int) -> tuple[WorkoutItem, str]:
    item = next((i for i in row.workout.items if i.id == item_id), None) if row.workout else None
    if item is None or exercise_id not in (item.exercise_id, item.pair_id):
        raise NotFoundError(T.NOT_IN_PROGRAM)
    exercise = item.exercise if exercise_id == item.exercise_id else item.pair
    return item, exercise.name


def best(db: Session, row: TrainingSession, exercise_id: int) -> float | None:
    """The highest 1RM this athlete had for it before this visit."""
    stmt = select(TrainingSet.weight, TrainingSet.reps).join(TrainingSession).where(
        TrainingSession.person_id == row.person_id, TrainingSession.id != row.id,
        TrainingSet.exercise_id == exercise_id, TrainingSet.weight.is_not(None),
        TrainingSet.reps <= records_service.MAX_REPS,
    )
    kept = select(ExerciseRecord.weight, ExerciseRecord.reps).where(
        ExerciseRecord.person_id == row.person_id, ExerciseRecord.exercise_id == exercise_id
    )
    found = [
        records_service.one_rm(weight, reps)
        for query in (stmt, kept) for weight, reps in db.execute(query)
    ]
    return max(found, default=None)


def _mark(db: Session, row: TrainingSession, exercise_id: int) -> None:
    """Which sets of this visit beat everything before them; worked out again after each change,
    so a mistyped weight leaves no record behind. The first weight ever is a start, not a record."""
    top = best(db, row, exercise_id)
    for entry in sorted(row.sets, key=lambda s: s.id):
        if entry.exercise_id != exercise_id:
            continue
        counts = entry.weight is not None and entry.reps <= records_service.MAX_REPS
        value = _strength(entry) if counts else 0
        entry.is_record = counts and top is not None and value > top + 0.05
        if counts:
            top = max(top or 0, value)
    db.commit()


def log_set(
    db: Session, row: TrainingSession, item_id: int, exercise_id: int, set_no: int, reps: int,
    weight: float | None = None,
) -> TrainingSet:
    if row.finished_at is not None:
        raise ConflictError(T.FINISHED)
    if not 1 <= set_no <= MAX_SET_NO:
        raise ValidationError(T.SET_NO)
    if not 1 <= reps <= MAX_REPS:
        raise ValidationError(T.REPS.format(n=MAX_REPS))
    if weight is not None and not 0 <= weight <= records_service.MAX_WEIGHT:
        raise ValidationError(T.WEIGHT)
    weight = weight or None  # nothing on the bar is body weight
    _, name = _item(row, item_id, exercise_id)
    where = (
        TrainingSet.session_id == row.id, TrainingSet.item_id == item_id,
        TrainingSet.exercise_id == exercise_id, TrainingSet.set_no == set_no,
    )
    entry = db.scalar(select(TrainingSet).where(*where))
    if entry is None:
        entry = TrainingSet(
            session_id=row.id, item_id=item_id, exercise_id=exercise_id, set_no=set_no,
            name=name, reps=reps, logged_at=_now(),
        )
        db.add(entry)
    entry.reps, entry.weight = reps, weight
    try:
        db.commit()
    except IntegrityError:  # the same press, twice at once
        db.rollback()
        return db.scalar(select(TrainingSet).where(*where))
    db.expire(row, ["sets"])
    _mark(db, row, exercise_id)
    _tick(db, row, item_id)
    return entry


def remove_set(db: Session, row: TrainingSession, set_id: int) -> None:
    if row.finished_at is not None:
        raise ConflictError(T.FINISHED)
    entry = next((s for s in row.sets if s.id == set_id), None)
    if entry is None:
        return  # already gone: a second press asks for the same thing
    row.sets.remove(entry)
    db.commit()
    _mark(db, row, entry.exercise_id)


def _tick(db: Session, row: TrainingSession, item_id: int) -> None:
    """An exercise whose every set is logged is ticked in the program by itself."""
    item = next(i for i in row.workout.items if i.id == item_id)
    wanted = len(plan(row.workout)[item_id])
    for exercise_id in {item.exercise_id, item.pair_id} - {None}:
        if sum(s.item_id == item_id and s.exercise_id == exercise_id for s in row.sets) < wanted:
            return
    day = db.scalar(select(WorkoutCheck.id).where(
        WorkoutCheck.item_id == item_id, WorkoutCheck.day == clock.today()
    ))
    if day is None:
        workouts_service.tick(db, row.workout, item_id, True)


def finish(
    db: Session, row: TrainingSession, effort: int | None = None, note: str | None = None
) -> TrainingSession:
    if row.finished_at is not None:
        return row  # pressed twice
    if effort is not None and not 1 <= effort <= 10:
        raise ValidationError(T.EFFORT)
    if not row.sets:
        raise ValidationError(T.EMPTY)
    row.effort, row.note = effort, (note or "").strip()[:500] or None
    _close(db, row, _now())
    return row


def _close(db: Session, row: TrainingSession, moment: datetime) -> None:
    """Ends the visit and keeps the best record of each exercise, all in one transaction."""
    row.finished_at = moment
    top: dict[int, TrainingSet] = {}
    for entry in row.sets:
        if entry.is_record and entry.weight:
            now = top.get(entry.exercise_id)
            if now is None or _strength(entry) > _strength(now):
                top[entry.exercise_id] = entry
    for exercise_id, entry in top.items():
        db.add(ExerciseRecord(
            person_id=row.person_id, exercise_id=exercise_id, weight=entry.weight,
            reps=entry.reps, recorded_on=row.day, by_student=True,
        ))
    db.commit()


def _strength(entry: TrainingSet) -> float:
    return records_service.one_rm(entry.weight, entry.reps)


def discard(db: Session, row: TrainingSession) -> None:
    if row.finished_at is not None:
        raise ConflictError(T.FINISHED)
    db.delete(row)
    db.commit()


# --- what it adds up to ---


@dataclass(frozen=True)
class Totals:
    minutes: int
    sets: int
    exercises: int
    volume: float  # kilos lifted; a body-weight set adds nothing
    records: int


def totals(row: TrainingSession) -> Totals:
    end = _aware(row.finished_at) if row.finished_at else _now()
    return Totals(
        minutes=max(0, round((end - _aware(row.started_at)).total_seconds() / 60)),
        sets=len(row.sets), exercises=len({s.exercise_id for s in row.sets}),
        volume=round(sum((s.weight or 0) * s.reps for s in row.sets), 1),
        records=len({s.exercise_id for s in row.sets if s.is_record}),
    )


@dataclass
class Last:
    day: date
    sets: list[TrainingSet] = field(default_factory=list)


def last_time(db: Session, row: TrainingSession) -> dict[int, Last]:
    """What the athlete did the last time they trained each exercise of this program."""
    if row.workout is None:
        return {}
    wanted = workouts_service.exercise_ids(row.workout)
    newest = dict(db.execute(
        select(TrainingSet.exercise_id, func.max(TrainingSession.id)).join(TrainingSession)
        .where(TrainingSession.person_id == row.person_id, TrainingSession.id != row.id,
               TrainingSession.finished_at.is_not(None), TrainingSet.exercise_id.in_(wanted))
        .group_by(TrainingSet.exercise_id)
    ).all()) if wanted else {}
    found: dict[int, Last] = {}
    for session in db.scalars(
        select(TrainingSession).options(selectinload(TrainingSession.sets))
        .where(TrainingSession.id.in_(set(newest.values())))
    ):
        for entry in session.sets:
            if newest.get(entry.exercise_id) == session.id:
                found.setdefault(entry.exercise_id, Last(session.day)).sets.append(entry)
    return found


def days(db: Session, person_id: int, first: date, last: date) -> set[date]:
    """Days with at least one logged set, for the week of the home page and the challenges."""
    return set(db.scalars(
        select(TrainingSession.day).where(
            TrainingSession.person_id == person_id, TrainingSession.day.between(first, last),
            TrainingSession.sets.any(),
        )
    ))
