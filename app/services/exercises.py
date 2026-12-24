"""The coach's bank of exercises: a name and an optional picture (or a moving GIF).

A picture lives at `<upload_dir>/exercises/<id>.webp`; `image_version` rises with every
change and rides in the URL, so browsers refetch. An exercise a program uses is switched
off, never deleted.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.copy import workouts_texts as W
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import Exercise, ExerciseRecord, WorkoutItem
from app.services import pictures

SIDE = 640
MUSCLES = (
    "CHEST", "BACK", "SHOULDERS", "BICEPS", "TRICEPS", "FOREARMS", "ABS", "GLUTES", "QUADS",
    "HAMSTRINGS", "CALVES", "NECK", "CARDIO", "STRETCH",
)
EQUIPMENT = (
    "MACHINE", "CABLE", "BARBELL", "DUMBBELL", "KETTLEBELL", "BAND", "SUSPENSION", "BODYWEIGHT",
    "OTHER",
)


def path_of(exercise_id: int) -> Path:
    return get_settings().upload_dir / "exercises" / f"{int(exercise_id)}.webp"


def get(db: Session, exercise_id: int) -> Exercise:
    exercise = db.get(Exercise, exercise_id)
    if exercise is None:
        raise NotFoundError(W.EXERCISE_NOT_FOUND)
    return exercise


def list_all(db: Session) -> list[Exercise]:
    return list(db.scalars(select(Exercise).order_by(func.lower(Exercise.name), Exercise.id)))


def usage(db: Session) -> dict[int, int]:
    """How many program lines use each exercise."""
    counts: dict[int, int] = {}
    for column in (WorkoutItem.exercise_id, WorkoutItem.pair_id):
        rows = db.execute(select(column, func.count()).where(column.is_not(None)).group_by(column))
        for exercise_id, n in rows:
            counts[exercise_id] = counts.get(exercise_id, 0) + n
    return counts


def find_by_name(db: Session, name: str) -> Exercise | None:
    return db.scalar(select(Exercise).where(func.lower(Exercise.name) == name.strip().lower()))


def _clean_name(db: Session, name: str, own_id: int | None = None) -> str:
    name = " ".join((name or "").split())[:150]
    if not name:
        raise ValidationError(W.EXERCISE_NAME_REQUIRED)
    existing = find_by_name(db, name)
    if existing is not None and existing.id != own_id:
        raise ConflictError(W.EXERCISE_EXISTS)
    return name


def _codes(given: Iterable[str], known: tuple[str, ...]) -> str:
    given = set(given)
    if not given <= set(known):
        raise ValidationError(W.EXERCISE_GROUP_UNKNOWN)
    return " ".join(code for code in known if code in given)


def create(
    db: Session, name: str, muscles: Iterable[str] = (), equipment: Iterable[str] = ()
) -> Exercise:
    exercise = Exercise(
        name=_clean_name(db, name), muscles=_codes(muscles, MUSCLES),
        equipment=_codes(equipment, EQUIPMENT),
    )
    db.add(exercise)
    db.commit()
    return exercise


def update(
    db: Session, exercise_id: int, name: str | None = None, active: bool | None = None,
    muscles: Iterable[str] | None = None, equipment: Iterable[str] | None = None,
) -> Exercise:
    exercise = get(db, exercise_id)
    if name is not None:
        exercise.name = _clean_name(db, name, exercise.id)
    if active is not None:
        exercise.active = active
    if muscles is not None:
        exercise.muscles = _codes(muscles, MUSCLES)
    if equipment is not None:
        exercise.equipment = _codes(equipment, EQUIPMENT)
    db.commit()
    return exercise


def set_image(db: Session, exercise_id: int, content: bytes) -> Exercise:
    exercise = get(db, exercise_id)
    exercise.moving = pictures.save(content, path_of(exercise.id), SIDE, animated=True)
    exercise.image_version += 1
    db.commit()
    return exercise


def delete(db: Session, exercise_id: int) -> None:
    exercise = get(db, exercise_id)
    used = db.scalar(
        select(WorkoutItem.id).where(
            or_(WorkoutItem.exercise_id == exercise.id, WorkoutItem.pair_id == exercise.id)
        ).limit(1)
    )
    recorded = db.scalar(
        select(ExerciseRecord.id).where(ExerciseRecord.exercise_id == exercise.id).limit(1)
    )
    if used is not None or recorded is not None:
        raise ConflictError(W.EXERCISE_IN_USE)
    db.delete(exercise)
    db.commit()
    path_of(exercise_id).unlink(missing_ok=True)
