"""The coach's bank of exercises: a name and an optional picture (or a moving GIF).

A picture lives at `<upload_dir>/exercises/<id>.webp`; `image_version` rises with every
change and rides in the URL, so browsers refetch. An exercise a program uses is switched
off, never deleted.
"""

from __future__ import annotations

import secrets
from collections.abc import Iterable
from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.copy import workouts_texts as W
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import Exercise, ExerciseRecord, TrainingSet, WorkoutItem
from app.services import pictures

SIDE = 640
SMALL_SIDE = 192
ENDS = ("start", "peak")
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


def small_path(exercise: Exercise) -> Path:
    """The picture for a list: one still frame of a few kilobytes, where a moving picture weighs
    hundreds. Made the first time it is asked for."""
    picture = path_of(exercise.id)
    small = _small(exercise.id)
    if not small.is_file() or small.stat().st_mtime < picture.stat().st_mtime:
        pictures.still(picture, small, SMALL_SIDE)
    return small


def _small(exercise_id: int) -> Path:
    return path_of(exercise_id).with_name(f"{int(exercise_id)}-small.webp")


def end_path(exercise_id: int, end: str, own: bool) -> Path:
    """The picture of one end of the movement: the coach's own, or the one cut from the GIF."""
    kind = "" if own else "-cut"
    return path_of(exercise_id).with_name(f"{int(exercise_id)}-{end}{kind}.webp")


def ends(exercise: Exercise) -> dict[str, Path]:
    """What paper shows instead of a moving picture: the start and the peak of the movement.

    The coach's own pictures come first. The others are cut from the moving one the first time
    they are needed. A picture that stands still is its own start, and has no peak.
    """
    found: dict[str, Path] = {}
    picture = path_of(exercise.id)
    if exercise.image_version and picture.is_file():
        found["start"] = picture
        if exercise.moving:
            cut = {end: end_path(exercise.id, end, own=False) for end in ENDS}
            if not cut["start"].is_file():
                _cut(picture, cut)
            found |= {end: path for end, path in cut.items() if path.is_file()}
    for end, version in (("start", exercise.own_start), ("peak", exercise.own_peak)):
        path = end_path(exercise.id, end, own=True)
        if version and path.is_file():
            found[end] = path
    return found


def _cut(picture: Path, cut: dict[str, Path]) -> None:
    images = pictures.ends(picture)
    # The start is written last: it is the sign that the cutting is done.
    for end, image in reversed(list(zip(ENDS, images, strict=False))):
        part = cut[end].with_suffix(f".{secrets.token_hex(4)}")
        image.save(part, "WEBP", quality=85)
        part.replace(cut[end])


def set_end(db: Session, exercise_id: int, end: str, content: bytes) -> Exercise:
    exercise = get(db, exercise_id)
    pictures.save(content, end_path(exercise.id, end, own=True), SIDE)
    setattr(exercise, f"own_{end}", getattr(exercise, f"own_{end}") + 1)
    db.commit()
    return exercise


def clear_end(db: Session, exercise_id: int, end: str) -> Exercise:
    """Back to the picture cut from the moving one."""
    exercise = get(db, exercise_id)
    setattr(exercise, f"own_{end}", 0)
    db.commit()
    end_path(exercise.id, end, own=True).unlink(missing_ok=True)
    return exercise


def get(db: Session, exercise_id: int) -> Exercise:
    exercise = db.get(Exercise, exercise_id)
    if exercise is None:
        raise NotFoundError(W.EXERCISE_NOT_FOUND)
    return exercise


def list_all(db: Session) -> list[Exercise]:
    return list(db.scalars(select(Exercise).order_by(func.lower(Exercise.name), Exercise.id)))


def search(
    db: Session, words: str = "", muscle: str | None = None, equipment: str | None = None
) -> list[Exercise]:
    """Exercises whose name has every one of these words, for a muscle, with a machine."""
    wanted = words.lower().split()
    return [
        one for one in list_all(db)
        if all(word in one.name.lower() for word in wanted)
        and (not muscle or muscle.upper() in one.muscles.split())
        and (not equipment or equipment.upper() in one.equipment.split())
    ]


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
    _small(exercise.id).unlink(missing_ok=True)
    for end in ENDS:
        end_path(exercise.id, end, own=False).unlink(missing_ok=True)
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
    lifted = db.scalar(
        select(TrainingSet.id).where(TrainingSet.exercise_id == exercise.id).limit(1)
    )
    if used is not None or recorded is not None or lifted is not None:
        raise ConflictError(W.EXERCISE_IN_USE)
    db.delete(exercise)
    db.commit()
    path_of(exercise_id).unlink(missing_ok=True)
    _small(exercise_id).unlink(missing_ok=True)
    for end in ENDS:
        for own in (True, False):
            end_path(exercise_id, end, own).unlink(missing_ok=True)
