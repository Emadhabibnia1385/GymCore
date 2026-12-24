"""What a student has lifted, and the kilos a program's percentages mean for them.

1RM = weight × (1 + reps / 30), the coach's own formula. The coach writes «80%» on a set
and leaves the weight empty: the kilos are worked out from the student's newest record
whenever the program is shown, printed or sent, so a new record reaches every program at
once. A weight or a 1RM the coach typed always wins.
"""

from __future__ import annotations

import re
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, object_session, selectinload

from app.copy import workouts_texts as W
from app.core import clock
from app.core.exceptions import NotFoundError, ValidationError
from app.models import Exercise, ExerciseRecord, Workout, WorkoutItem, WorkoutSet

MAX_WEIGHT, MAX_REPS = 1000, 30
STEP = 0.5  # kilos; a finer weight cannot be loaded
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫٪", "01234567890123456789.%")
_PERCENT = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*(%?)")
_KILOS = re.compile(r"(\d{1,4}(?:\.\d+)?)\s*(?:kg|کیلو|کیلوگرم)?", re.IGNORECASE)


def one_rm(weight: float, reps: int) -> float:
    """The heaviest single repetition; one repetition is already that."""
    return weight if reps == 1 else weight * (1 + reps / 30)


def percent(text: str | None) -> float | None:
    """«80%», «۸۰٪» or «80» as 80; anything that is not one percentage («RPE 8») is None."""
    match = _PERCENT.fullmatch((text or "").strip().translate(_DIGITS))
    if match is None:
        return None
    value = float(match[1])
    lowest = 1 if match[2] else 30  # a bare «8» is effort out of ten, not a percentage
    return value if lowest <= value <= 120 else None


def _kilos(text: str | None) -> float | None:
    match = _KILOS.fullmatch((text or "").strip().translate(_DIGITS))
    return float(match[1]) if match else None


def number(value: float) -> str:
    return f"{round(value, 1):g}"


# --- the records themselves ---


def history(db: Session, person_id: int) -> list[ExerciseRecord]:
    """Newest first."""
    return list(db.scalars(
        select(ExerciseRecord).options(selectinload(ExerciseRecord.exercise))
        .where(ExerciseRecord.person_id == person_id)
        .order_by(ExerciseRecord.recorded_on.desc(), ExerciseRecord.id.desc())
    ))


def add(
    db: Session, person_id: int, exercise_id: int, weight: float, reps: int,
    recorded_on: date | None = None, by_student: bool = False,
) -> ExerciseRecord:
    if db.get(Exercise, exercise_id) is None:
        raise NotFoundError(W.EXERCISE_NOT_FOUND)
    if not 0 < weight <= MAX_WEIGHT:
        raise ValidationError(W.RECORD_WEIGHT)
    if not 1 <= reps <= MAX_REPS:
        raise ValidationError(W.RECORD_REPS.format(n=MAX_REPS))
    day = recorded_on or clock.today()
    if day > clock.today():
        raise ValidationError(W.FUTURE_DATE)
    row = ExerciseRecord(
        person_id=person_id, exercise_id=exercise_id, weight=weight, reps=reps,
        recorded_on=day, by_student=by_student,
    )
    db.add(row)
    db.commit()
    return row


def delete(db: Session, record_id: int) -> None:
    row = db.get(ExerciseRecord, record_id)
    if row is None:
        raise NotFoundError(W.RECORD_NOT_FOUND)
    db.delete(row)
    db.commit()


# --- what they make of a program ---


class Figures:
    """The 1RM and weights of one student's program, typed or worked out."""

    def __init__(self, workout: Workout) -> None:
        db = object_session(workout)
        self._max: dict[int, float] = {}
        for row in history(db, workout.person_id) if db else []:
            self._max.setdefault(row.exercise_id, one_rm(row.weight, row.reps))

    def _maxes(self, item: WorkoutItem) -> list[float | None]:
        typed = (item.one_rm or "").strip()
        first = _kilos(typed) if typed else self._max.get(item.exercise_id)
        return [first, self._max.get(item.pair_id)] if item.pair_id else [first]

    @staticmethod
    def _joined(values: list[float | None], unit: str) -> str | None:
        """«80 kg», or «80 + 40 kg» for a superset, where a missing half is a dash."""
        if not any(values):
            return None
        return " + ".join(number(v) if v else "—" for v in values) + unit

    def one_rm(self, item: WorkoutItem) -> str | None:
        return item.one_rm or (self._joined(self._maxes(item), "") if item.sets else None)

    def weight(self, item: WorkoutItem, line: WorkoutSet) -> str | None:
        share = percent(line.intensity)
        if line.weight or share is None:
            return line.weight
        return self._joined(
            [round(m * share / 100 / STEP) * STEP if m else None for m in self._maxes(item)],
            " kg",
        )
