"""Profile photos: one small square image per person.

A photo is never kept as sent: it is opened as an image (PNG, JPEG or WebP, size-limited,
fully decoded), cropped to a centred square, shrunk and re-encoded as PNG under
`<upload_dir>/avatars/<person id>.png`. `Person.avatar_version` rises with every change and
rides in the URL, so browsers refetch.

Without a photo a person is drawn as an athlete: the one they or the coach picked, else one by the
gender in their body profile. The drawings
are the web panel's own files (`web/public/avatars`); an unknown gender with no pick has
none, since a name does not tell it.
"""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ValidationError
from app.models import Gender, Person
from app.services import branding
from app.services import persons as persons_service

SIDE = 256
CHARACTERS = 20  # drawings per gender
GIVEN = 16  # the last four are worn by choice only (a headscarf, a hat): nobody is given one


def _dir() -> Path:
    path = get_settings().upload_dir / "avatars"
    path.mkdir(parents=True, exist_ok=True)
    return path


def path_of(person_id: int) -> Path:
    return _dir() / f"{int(person_id)}.png"


def character(person: Person) -> str | None:
    """The drawing that stands in for a photo: the one they picked, else one by their gender."""
    key = person.avatar_character
    if key is None:
        gender = person.body_profile.gender if person.body_profile else None
        if gender is None:
            return None
        key = f"{gender.value.lower()}-{person.id % GIVEN + 1}"
    return f"/avatars/{key}.svg"


def characters() -> dict[str, list[str]]:
    """Every drawing a person can pick, by gender."""
    return {
        g.value: [f"{g.value.lower()}-{n}" for n in range(1, CHARACTERS + 1)] for g in Gender
    }


def pick(db: Session, person_id: int, key: str | None) -> Person:
    """Choose a drawing; None goes back to the one their gender gives."""
    if key is not None and not any(key in keys for keys in characters().values()):
        raise ValidationError("این آواتار در فهرست نیست")
    person = persons_service.get(db, person_id)
    person.avatar_character = key
    db.commit()
    return person


def save(db: Session, person_id: int, content: bytes) -> Person:
    person = persons_service.get(db, person_id)
    image = ImageOps.fit(branding._open(content), (SIDE, SIDE), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, "PNG", optimize=True)
    path_of(person.id).write_bytes(buffer.getvalue())
    person.avatar_version = (person.avatar_version or 0) + 1
    db.commit()
    return person


def remove(db: Session, person_id: int) -> Person:
    person = persons_service.get(db, person_id)
    path_of(person.id).unlink(missing_ok=True)
    person.avatar_version = 0
    db.commit()
    return person
