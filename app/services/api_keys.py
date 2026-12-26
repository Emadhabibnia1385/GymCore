"""Keys for other programs and AI agents: made in the panel, shown once, taken back any time.

A key stands in for a sign-in, so it resolves to the same thing a cookie does: a person and,
for the coach, their Telegram account. What that person may do is decided where it always is.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.copy import api_texts as T
from app.core.exceptions import NotFoundError, ValidationError
from app.models import ApiKey, Person

PREFIX = "gck_"
MAX_DAYS = 3650
MAX_KEYS = 50
_TOUCH_EVERY = timedelta(minutes=5)  # so that reading does not write on every request


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def create(
    db: Session, name: str, person_id: int, telegram_user_id: str | None = None,
    can_write: bool = False, days: int | None = None,
) -> tuple[ApiKey, str]:
    """The row and the key itself, which is never readable again."""
    name = " ".join((name or "").split())[:60]
    if not name:
        raise ValidationError(T.KEY_NAME)
    if days is not None and not 1 <= days <= MAX_DAYS:
        raise ValidationError(T.KEY_DAYS)
    if len(list_all(db)) >= MAX_KEYS:
        raise ValidationError(T.KEY_TOO_MANY.format(n=MAX_KEYS))
    key = PREFIX + secrets.token_urlsafe(32)
    row = ApiKey(
        name=name, person_id=person_id, telegram_user_id=telegram_user_id, can_write=can_write,
        token_hash=_hash(key), hint=key[-4:],
        expires_at=_now() + timedelta(days=days) if days else None,
    )
    db.add(row)
    db.commit()
    return row, key


def list_all(db: Session) -> list[ApiKey]:
    return list(db.scalars(
        select(ApiKey).options(selectinload(ApiKey.person)).order_by(ApiKey.id.desc())
    ))


def is_expired(row: ApiKey) -> bool:
    return row.expires_at is not None and _aware(row.expires_at) <= _now()


def resolve(db: Session, key: str) -> ApiKey | None:
    """The live key, or None: unknown, taken back, expired, or its person is switched off."""
    if not key.startswith(PREFIX):
        return None
    row = db.scalar(select(ApiKey).where(ApiKey.token_hash == _hash(key)))
    if row is None or is_expired(row):
        return None
    person = db.get(Person, row.person_id)
    if person is None or not person.is_active:
        return None
    if row.last_used_at is None or _now() - _aware(row.last_used_at) > _TOUCH_EVERY:
        row.last_used_at = _now()
        db.commit()
    return row


def delete(db: Session, key_id: int) -> None:
    row = db.get(ApiKey, key_id)
    if row is None:
        raise NotFoundError(T.KEY_NOT_FOUND)
    db.delete(row)
    db.commit()
