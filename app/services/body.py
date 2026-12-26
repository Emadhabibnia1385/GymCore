"""A student's body profile and measurements over time, with up to three photos each.

Photos are files with random names under `<upload_dir>/body`, removed with their row.
"""

from __future__ import annotations

import uuid
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.copy import workouts_texts as W
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationError
from app.models import BodyMeasurement, BodyPhoto, BodyProfile, Gender
from app.services import pictures

SIZES = (
    "weight", "chest", "waist", "abdomen", "hip", "thigh", "calf", "biceps", "wrist",
    "neck", "shoulder", "forearm", "body_fat",
)
_RANGES = {"weight": (20, 400), "body_fat": (2, 70)}  # the rest are sizes in cm
SLOTS = (1, 2, 3)
PHOTO_SIDE = 1600
_TEXTS = {"job": 150, "goal": 300, "injuries": 500, "description": 3000}


def _dir() -> Path:
    return get_settings().upload_dir / "body"


def path_of(photo: BodyPhoto) -> Path:
    return _dir() / photo.file


def _checked(name: str, value: float | None, low: float, high: float) -> float | None:
    if value is not None and not low <= value <= high:
        raise ValidationError(W.MEASUREMENT_RANGE.format(field=W.FIELDS[name]))
    return value


def range_of(size: str) -> tuple[float, float]:
    return _RANGES.get(size, (5, 300))


# --- profile ---


def profile(db: Session, person_id: int) -> BodyProfile | None:
    return db.get(BodyProfile, person_id)


def save_profile(
    db: Session, person_id: int, gender: Gender | None, birth_date: date | None,
    height_cm: float | None, **texts: str | None,
) -> BodyProfile:
    if birth_date is not None and birth_date > clock.today():
        raise ValidationError(W.FUTURE_DATE)
    height_cm = _checked("height_cm", height_cm, 50, 260)
    row = profile(db, person_id)
    if row is None:
        row = BodyProfile(person_id=person_id)
        db.add(row)
    row.gender, row.birth_date, row.height_cm = gender, birth_date, height_cm
    for key, limit in _TEXTS.items():
        setattr(row, key, (texts.get(key) or "").strip()[:limit] or None)
    db.commit()
    return row


def set_gender(db: Session, person_id: int, gender: Gender) -> None:
    """Only the gender; the rest of the profile stays as it is."""
    row = profile(db, person_id)
    if row is None:
        row = BodyProfile(person_id=person_id)
        db.add(row)
    row.gender = gender
    db.commit()


def age(birth_date: date | None) -> int | None:
    if birth_date is None:
        return None
    today = clock.today()
    before = (today.month, today.day) < (birth_date.month, birth_date.day)
    return today.year - birth_date.year - before


# --- measurements ---


def measurements(db: Session, person_id: int) -> list[BodyMeasurement]:
    """Oldest first, as a chart reads."""
    return list(
        db.scalars(
            select(BodyMeasurement).options(selectinload(BodyMeasurement.photos))
            .where(BodyMeasurement.person_id == person_id)
            .order_by(BodyMeasurement.measured_on, BodyMeasurement.id)
        )
    )


def get(db: Session, measurement_id: int) -> BodyMeasurement:
    row = db.get(BodyMeasurement, measurement_id)
    if row is None:
        raise NotFoundError(W.MEASUREMENT_NOT_FOUND)
    return row


def save_measurement(
    db: Session, person_id: int, measured_on: date, sizes: dict[str, float | None],
    measurement_id: int | None = None, by_student: bool = False,
) -> BodyMeasurement:
    if measured_on > clock.today():
        raise ValidationError(W.FUTURE_DATE)
    values = {
        key: _checked(key, sizes.get(key), *range_of(key))
        for key in SIZES
    }
    if not any(v is not None for v in values.values()):
        raise ValidationError(W.MEASUREMENT_EMPTY)
    row = get(db, measurement_id) if measurement_id else BodyMeasurement(
        person_id=person_id, by_student=by_student
    )
    row.measured_on = measured_on
    for key, value in values.items():
        setattr(row, key, value)
    db.add(row)
    db.commit()
    return row


def delete_measurement(db: Session, measurement_id: int) -> None:
    row = get(db, measurement_id)
    files = [path_of(p) for p in row.photos]
    db.delete(row)
    db.commit()
    _remove(files)


def _remove(files: list[Path]) -> None:
    for path in files:
        path.unlink(missing_ok=True)


def photo_files(db: Session, person_id: int) -> list[Path]:
    """Every photo file of a student, for when the student is deleted."""
    return [path_of(p) for m in measurements(db, person_id) for p in m.photos]


def find_photo(measurement: BodyMeasurement, slot: int) -> BodyPhoto:
    photo = next((p for p in measurement.photos if p.slot == slot), None)
    if photo is None or not path_of(photo).is_file():
        raise NotFoundError(W.PHOTO_NOT_FOUND)
    return photo


def set_photo(db: Session, measurement_id: int, slot: int, content: bytes) -> BodyMeasurement:
    if slot not in SLOTS:
        raise ValidationError(W.PHOTO_SLOT)
    row = get(db, measurement_id)
    name = f"{uuid.uuid4().hex}.webp"
    pictures.save(content, _dir() / name, PHOTO_SIDE)
    photo = next((p for p in row.photos if p.slot == slot), None)
    old = [path_of(photo)] if photo else []
    if photo is None:
        row.photos.append(BodyPhoto(slot=slot, file=name))
    else:
        photo.file = name
    db.commit()
    _remove(old)
    return row


def remove_photo(db: Session, measurement_id: int, slot: int) -> BodyMeasurement:
    row = get(db, measurement_id)
    photo = find_photo(row, slot)
    path = path_of(photo)
    row.photos.remove(photo)
    db.commit()
    _remove([path])
    return row
