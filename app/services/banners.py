"""Advertising slides: the coach writes them, students and visitors see the active ones."""

from __future__ import annotations

import time
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.copy import banner_texts as B
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import Banner, BannerPlace
from app.services import pictures

MAX_PER_PLACE = 8
_SIDE = 1600


def path_of(banner_id: int) -> Path:
    return get_settings().upload_dir / "banners" / f"{banner_id}.webp"


def list_all(db: Session) -> list[Banner]:
    return list(db.scalars(select(Banner).order_by(Banner.place, Banner.sort_order, Banner.id)))


def shown(db: Session, place: BannerPlace) -> list[Banner]:
    return list(db.scalars(
        select(Banner).where(Banner.place == place, Banner.active.is_(True))
        .order_by(Banner.sort_order, Banner.id)
    ))


def get(db: Session, banner_id: int) -> Banner:
    row = db.get(Banner, banner_id)
    if row is None:
        raise NotFoundError(B.NOT_FOUND)
    return row


def _link(raw: str | None) -> str | None:
    """A page of the panel or an https address; anything else could run a script or mislead."""
    link = (raw or "").strip()
    if not link:
        return None
    if any(c.isspace() or c == "\\" for c in link):
        raise ValidationError(B.BAD_LINK)
    if link.startswith("/") and not link.startswith("//"):
        return link
    try:
        parts = urlsplit(link)
    except ValueError:
        raise ValidationError(B.BAD_LINK) from None
    if parts.scheme != "https" or not parts.hostname:
        raise ValidationError(B.BAD_LINK)
    return link


def save(
    db: Session, banner_id: int | None, place: BannerPlace, title: str, text: str | None = None,
    button: str | None = None, link: str | None = None, active: bool = True,
) -> Banner:
    title, text, button = title.strip(), (text or "").strip(), (button or "").strip()
    if not title:
        raise ValidationError(B.TITLE_REQUIRED)
    link = _link(link)
    if bool(button) != bool(link):
        raise ValidationError(B.BUTTON_AND_LINK)
    row = get(db, banner_id) if banner_id else Banner(image_version=0)
    if row.place != place:  # new, or moved to the other place: last in line there
        count, last = db.execute(
            select(func.count(), func.max(Banner.sort_order)).where(Banner.place == place)
        ).one()
        if count >= MAX_PER_PLACE:
            raise ConflictError(B.TOO_MANY.format(n=MAX_PER_PLACE))
        row.place, row.sort_order = place, (last or 0) + 1
    row.title, row.text, row.button, row.link = title, text or None, button or None, link
    row.active = active
    db.add(row)
    db.commit()
    return row


def move(db: Session, banner_id: int, direction: int) -> None:
    row = get(db, banner_id)
    rows = [b for b in list_all(db) if b.place == row.place]
    at = rows.index(row)
    to = at + direction
    if 0 <= to < len(rows):
        rows[at], rows[to] = rows[to], rows[at]
        for order, one in enumerate(rows, 1):
            one.sort_order = order
        db.commit()


def set_image(db: Session, banner_id: int, content: bytes) -> Banner:
    row = get(db, banner_id)
    pictures.save(content, path_of(row.id), _SIDE)
    # The time, not a counter: a new slide may get a deleted one's id, and browsers keep pictures.
    row.image_version = max(row.image_version + 1, int(time.time()))
    db.commit()
    return row


def delete(db: Session, banner_id: int) -> None:
    row = get(db, banner_id)
    file = path_of(row.id)
    db.delete(row)
    db.commit()
    file.unlink(missing_ok=True)  # the id is reused, and so would the picture be
