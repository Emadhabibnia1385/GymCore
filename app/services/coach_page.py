"""The coach's public page: who they are, what they sell, and what athletes agreed to show.

Strangers read only `view`, and only while the page is on. A sample's pictures are copies made
when the coach asks, so the athlete says yes to exactly what will be seen.
"""

from __future__ import annotations

import json
import shutil
import uuid
from dataclasses import asdict, dataclass, fields
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import exists, select
from sqlalchemy.orm import Session, selectinload

from app.copy import page_texts as T
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import Course, PageReview, PageSample, Person, SampleStatus
from app.models.setting import KEY_COACH_NAME, KEY_COACH_PAGE, KEY_COACH_PAGE_ON
from app.services import body, notifications, pictures
from app.services import settings as settings_service

SIDES = ("before", "after")
PICTURE_SIDE = 1200
ADULT = 18
MIN_REVIEW = 10


@dataclass(frozen=True)
class Words:
    headline: str = ""
    about: str = ""
    points: tuple[str, ...] = ()  # why this coach, one line each
    picture: int = 0  # the version of the coach's own picture; 0 is none


def _dir() -> Path:
    return Path(get_settings().upload_dir) / "page"


def picture_path() -> Path:
    return _dir() / "coach.webp"


def _remove(*names: str | None) -> None:
    for name in names:
        if name:
            (_dir() / name).unlink(missing_ok=True)


# --- the coach's side ---


def words(db: Session) -> Words:
    try:
        saved = json.loads(settings_service.get_value(db, KEY_COACH_PAGE) or "{}")
    except ValueError:
        saved = {}
    known = {f.name for f in fields(Words)}
    kept = {key: value for key, value in saved.items() if key in known}
    return Words(**{**kept, "points": tuple(kept.get("points", ()))})


def _store(db: Session, page: Words) -> Words:
    settings_service.set_value(db, KEY_COACH_PAGE, json.dumps(asdict(page), ensure_ascii=False))
    return page


def save_words(db: Session, headline: str, about: str, points: list[str]) -> Words:
    headline, about = headline.strip(), about.strip()
    if not headline or not about:
        raise ValidationError(T.NEEDS_WORDS)
    return _store(db, Words(headline, about, tuple(p.strip() for p in points if p.strip()),
                            words(db).picture))


def set_picture(db: Session, content: bytes | None) -> Words:
    page = words(db)
    if content is None:
        picture_path().unlink(missing_ok=True)
        return _store(db, Words(page.headline, page.about, page.points))
    pictures.save(content, picture_path(), PICTURE_SIDE)
    version = int(datetime.now(UTC).timestamp())
    return _store(db, Words(page.headline, page.about, page.points, version))


def is_on(db: Session) -> bool:
    return settings_service.get_bool(db, KEY_COACH_PAGE_ON)


def switch(db: Session, on: bool) -> None:
    if on and not words(db).headline:
        raise ConflictError(T.NEEDS_WORDS)
    settings_service.set_value(db, KEY_COACH_PAGE_ON, "1" if on else "0")


def link() -> str | None:
    base = get_settings().app_base_url.rstrip("/")
    return f"{base}/c" if base else None


def reviews(db: Session, only_shown: bool = False) -> list[PageReview]:
    stmt = (select(PageReview).options(selectinload(PageReview.person))
            .order_by(PageReview.id.desc()))
    return list(db.scalars(stmt.where(PageReview.shown.is_(True)) if only_shown else stmt))


def show_review(db: Session, review_id: int, shown: bool) -> None:
    row = db.get(PageReview, review_id)
    if row is None:
        raise NotFoundError(T.NOT_FOUND)
    row.shown = shown
    db.commit()


def samples(db: Session, only_approved: bool = False) -> list[PageSample]:
    stmt = (select(PageSample).options(selectinload(PageSample.person))
            .order_by(PageSample.id.desc()))
    return list(db.scalars(
        stmt.where(PageSample.status == SampleStatus.APPROVED) if only_approved else stmt
    ))


def _sample(db: Session, sample_id: int, person_id: int | None = None) -> PageSample:
    row = db.get(PageSample, sample_id)
    if row is None or (person_id is not None and row.person_id != person_id):
        raise NotFoundError(T.NOT_FOUND)
    return row


def ask(
    db: Session, before_id: int, after_id: int, caption: str, slot: int | None, weights: bool,
) -> PageSample:
    """Prepare a before-and-after and ask the athlete. `slot`: which photo of both days."""
    first, last = body.get(db, before_id), body.get(db, after_id)
    if first.person_id != last.person_id:
        raise NotFoundError(T.NOT_FOUND)
    if first.measured_on >= last.measured_on:
        raise ValidationError(T.SAMPLE_ORDER)
    if not caption.strip():
        raise ValidationError(T.SAMPLE_CAPTION)
    person = first.person
    profile = body.profile(db, person.id)
    age = body.age(profile.birth_date if profile else None)
    if age is None:
        raise ConflictError(T.AGE_UNKNOWN)
    if age < ADULT:
        raise ConflictError(T.UNDER_AGE)
    weighed = weights and first.weight is not None and last.weight is not None
    if slot is None and not weighed:
        raise ValidationError(T.SAMPLE_EMPTY)
    files: list[str | None] = [None, None]
    if slot is not None:
        found = [next((p for p in day.photos if p.slot == slot), None) for day in (first, last)]
        if None in found or not all(body.path_of(photo).is_file() for photo in found):
            raise ValidationError(T.SAMPLE_PHOTO)
        _dir().mkdir(parents=True, exist_ok=True)
        files = [f"{uuid.uuid4().hex}.webp" for _ in found]
        for photo, name in zip(found, files, strict=True):
            shutil.copyfile(body.path_of(photo), _dir() / name)
    row = PageSample(
        person_id=person.id, caption=caption.strip()[:300],
        days=(last.measured_on - first.measured_on).days,
        weight_before=first.weight if weighed else None,
        weight_after=last.weight if weighed else None,
        before_file=files[0], after_file=files[1], status=SampleStatus.ASKED,
    )
    db.add(row)
    db.commit()
    base = get_settings().app_base_url.rstrip("/")
    notifications.notify_person(db, person, T.ASK.format(
        name=person.name, coach=settings_service.get_value(db, KEY_COACH_NAME),
        link=f"\n{base}/account" if base else "",
    ))
    return row


def delete_sample(db: Session, sample_id: int, person_id: int | None = None) -> PageSample:
    """By the coach, or with `person_id` by the athlete, who needs give no reason."""
    row = _sample(db, sample_id, person_id)
    files, person, public = (row.before_file, row.after_file), row.person, (
        row.status == SampleStatus.APPROVED)
    db.delete(row)
    db.commit()
    _remove(*files)
    if person_id is not None and public:
        notifications.notify_owner(T.OWNER_WITHDRAWN.format(name=person.name))
    return row


def sample_picture(
    db: Session, sample_id: int, side: str, person_id: int | None = None, public: bool = False
) -> Path:
    row = _sample(db, sample_id, person_id)
    name = row.before_file if side == "before" else row.after_file
    if side not in SIDES or not name or (
        public and (not is_on(db) or row.status != SampleStatus.APPROVED)
    ) or not (_dir() / name).is_file():
        raise NotFoundError(T.NOT_FOUND)
    return _dir() / name


# --- the athlete's side ---


def _agreed(name: str, agree: bool) -> str:
    if not agree:
        raise ValidationError(T.AGREE)
    if not (name := " ".join(name.split())[:80]):
        raise ValidationError(T.NAME)
    return name


def can_review(db: Session, person: Person) -> bool:
    return bool(db.scalar(select(exists().where(Course.client_id == person.id))))


def write_review(db: Session, person: Person, name: str, text: str, agree: bool) -> PageReview:
    """New words wait for the coach again: what is shown is always what was looked at."""
    name, text = _agreed(name, agree), text.strip()[:1000]
    if len(text) < MIN_REVIEW:
        raise ValidationError(T.REVIEW_SHORT)
    if not can_review(db, person):
        raise ConflictError(T.REVIEW_ATHLETES)
    row = person.page_review or PageReview(person=person)
    row.name, row.text, row.shown = name, text, False
    db.add(row)
    db.commit()
    notifications.notify_owner(T.OWNER_REVIEW.format(name=person.name))
    return row


def delete_review(db: Session, person: Person) -> None:
    person.page_review = None
    db.commit()


def approve(db: Session, person: Person, sample_id: int, name: str, agree: bool) -> PageSample:
    row = _sample(db, sample_id, person.id)
    row.name = _agreed(name, agree)
    row.status, row.approved_at = SampleStatus.APPROVED, datetime.now(UTC)
    db.commit()
    notifications.notify_owner(T.OWNER_APPROVED.format(name=person.name))
    return row


def files_of(db: Session, person_id: int) -> list[Path]:
    return [
        _dir() / name
        for row in db.scalars(select(PageSample).where(PageSample.person_id == person_id))
        for name in (row.before_file, row.after_file) if name
    ]
