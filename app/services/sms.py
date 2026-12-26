"""Text messages, for the students no bot reaches.

A message is only queued here and leaves with the worker, by day (`FROM_HOUR` to `TO_HOUR`), within
the coach's daily ceiling. It costs money and cannot be taken back, so it is made short, and one
whose fate is unclear is not sent again. Advertising does not go this way: campaigns are for bots.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from datetime import UTC, datetime, time, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.copy import sms_texts as T
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ConflictError, UnavailableError, ValidationError
from app.core.phone import normalize_phone
from app.core.secret_box import open_sealed, seal
from app.models import Person, Platform, SmsMessage, SmsStatus
from app.models.setting import (
    KEY_GYM_NAME,
    KEY_SMS_DAILY,
    KEY_SMS_KEY,
    KEY_SMS_LINE,
    KEY_SMS_ON,
    KEY_SMS_PROVIDER,
)
from app.services import settings as settings_service
from app.services import sms_panels as panels

logger = logging.getLogger(__name__)

FROM_HOUR, TO_HOUR = 9, 21
MAX_PARTS = 3
DAILY = 100
_SECRET = "sms"
_OLD = timedelta(days=2)
_CHECK_EVERY = timedelta(minutes=15)
_BATCH = 30
_MOBILE = re.compile(r"09\d{9}")
_BOTS = (Platform.TELEGRAM, Platform.BALE)


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


# --- the coach's panel ---


def _key(db: Session) -> str:
    return open_sealed(settings_service.get_value(db, KEY_SMS_KEY), _SECRET)


def config(db: Session) -> panels.Config | None:
    provider, key = settings_service.get_value(db, KEY_SMS_PROVIDER), _key(db)
    line = settings_service.get_value(db, KEY_SMS_LINE)
    ready = provider in panels.PROVIDERS and key and line
    return panels.Config(provider, key, line) if ready else None


def key_end(db: Session) -> str:
    return _key(db)[-4:]


def is_on(db: Session) -> bool:
    return settings_service.get_bool(db, KEY_SMS_ON) and config(db) is not None


def daily(db: Session) -> int:
    return settings_service.get_int(db, KEY_SMS_DAILY, DAILY)


def connect(db: Session, provider: str, key: str, line: str) -> str:
    """Keep the key once the panel has answered to it; returns the credit left."""
    if not key.strip() and settings_service.get_value(db, KEY_SMS_PROVIDER) == provider:
        key = _key(db)
    found = panels.check(provider, key, line)
    left = panels.credit(found)
    settings_service.set_value(db, KEY_SMS_PROVIDER, provider)
    settings_service.set_value(db, KEY_SMS_KEY, seal(found.key, _SECRET))
    settings_service.set_value(db, KEY_SMS_LINE, found.line)
    return left


def switch(db: Session, on: bool, per_day: int) -> None:
    if on and config(db) is None:
        raise ConflictError(T.NEEDS_KEY)
    if not 1 <= per_day <= 5000:
        raise ValidationError(T.DAILY)
    settings_service.set_value(db, KEY_SMS_DAILY, str(per_day))
    settings_service.set_value(db, KEY_SMS_ON, "1" if on else "0")


def disconnect(db: Session) -> None:
    settings_service.set_value(db, KEY_SMS_ON, "0")
    for key in (KEY_SMS_PROVIDER, KEY_SMS_KEY, KEY_SMS_LINE):
        settings_service.set_value(db, key, "")


def send_test(db: Session, phone: str) -> None:
    """One real message to the coach's own number, now."""
    found, phone = config(db), normalize_phone(phone)
    if found is None:
        raise ConflictError(T.NEEDS_KEY)
    if not _MOBILE.fullmatch(phone):
        raise ValidationError(T.PHONE)
    gym = settings_service.get_value(db, KEY_GYM_NAME)
    panels.send(found, phone, T.TEST.format(gym=gym))


# --- the words ---


def parts_of(text: str) -> int:
    """How many messages the panel charges for: 70 letters of Persian, 67 each when joined."""
    one, joined = (160, 153) if text.isascii() else (70, 67)
    return 1 if len(text) <= one else -(-len(text) // joined)


def shorten(text: str) -> str:
    """The same words without pictures and empty lines, and no longer than MAX_PARTS."""
    plain = "".join(
        c for c in text
        if c in "\n\u200c" or unicodedata.category(c) not in ("So", "Sk", "Mn", "Cf", "Cn", "Cs")
    )
    lines = [" ".join(line.split(" ")).strip() for line in plain.splitlines()]
    plain = "\n".join(line for line in lines if line)
    if parts_of(plain) <= MAX_PARTS:
        return plain
    base = get_settings().app_base_url.rstrip("/")
    tail = T.MORE.format(link=base) if base else "…"
    kept = plain[:MAX_PARTS * 67 - len(tail)]
    return kept[:max(kept.rfind(" "), kept.rfind("\n"))].rstrip() + tail


# --- the queue ---


def _phone(person: Person) -> str | None:
    return next(
        (p for p in (person.phone, person.phone2) if p and _MOBILE.fullmatch(p)), None
    )


def reaches(db: Session, person: Person) -> bool:
    """Would a message to this person go by SMS? Never beside a bot."""
    return (
        not any(i.platform in _BOTS for i in person.identities) and not person.no_sms
        and _phone(person) is not None and is_on(db)
    )


def queue(db: Session, person: Person, text: str, key: str | None = None) -> bool:
    """False when this person is not written to by SMS, or `key` was used before."""
    if not reaches(db, person):
        return False
    if key and db.scalar(select(SmsMessage.id).where(SmsMessage.idempotency_key == key)):
        return False
    body = shorten(text)
    db.add(SmsMessage(
        person_id=person.id, phone=_phone(person), text=body, parts=parts_of(body),
        idempotency_key=key, status=SmsStatus.QUEUED,
    ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return False
    return True


def sent_today(db: Session) -> int:
    midnight = datetime.combine(clock.today(), time(), tzinfo=clock.local_now().tzinfo)
    start = midnight.astimezone(UTC).replace(tzinfo=None)
    return db.scalar(
        select(func.coalesce(func.sum(SmsMessage.parts), 0)).where(SmsMessage.sent_at >= start)
    ) or 0


def dispatch(db: Session) -> int:
    """For the worker, every minute: send what waits."""
    db.execute(
        update(SmsMessage)
        .where(SmsMessage.status == SmsStatus.QUEUED, SmsMessage.created_at < _now() - _OLD)
        .values(status=SmsStatus.FAILED, error=T.EXPIRED)
    )
    # Handed over by a worker that stopped before the answer came.
    db.execute(
        update(SmsMessage)
        .where(SmsMessage.status == SmsStatus.SENDING,
               SmsMessage.sent_at < _now() - timedelta(minutes=10))
        .values(status=SmsStatus.FAILED, error=T.UNCLEAR)
    )
    db.commit()
    found = config(db)
    if found is None or not is_on(db) or not FROM_HOUR <= clock.local_now().hour < TO_HOUR:
        return 0
    left, sent = daily(db) - sent_today(db), 0
    for row in db.scalars(
        select(SmsMessage).where(SmsMessage.status == SmsStatus.QUEUED)
        .order_by(SmsMessage.id).limit(_BATCH)
    ).all():
        if row.parts > left:
            break
        # Joined a bot since, or asked for no SMS: it would only cost.
        if not reaches(db, row.person):
            db.delete(row)
            db.commit()
            continue
        taken = db.execute(
            update(SmsMessage)
            .where(SmsMessage.id == row.id, SmsMessage.status == SmsStatus.QUEUED)
            .values(status=SmsStatus.SENDING, sent_at=_now(), provider=found.provider)
        )
        db.commit()
        if taken.rowcount != 1:
            continue
        db.refresh(row)
        try:
            row.provider_id = panels.send(found, row.phone, row.text)[:64]
            row.status, row.error = SmsStatus.SENT, None
            left, sent = left - row.parts, sent + 1
        except (UnavailableError, panels.Blocked) as exc:  # nothing went; the others wait too
            row.status, row.error, row.sent_at = SmsStatus.QUEUED, str(exc)[:300], None
            db.commit()
            break
        except (panels.Refused, panels.Unclear) as exc:
            row.status, row.error = SmsStatus.FAILED, str(exc)[:300]
        db.commit()
    return sent


def follow_up(db: Session) -> None:
    """Ask the panel which of the last days' messages arrived."""
    found = config(db)
    if found is None:
        return
    for row in db.scalars(
        select(SmsMessage).where(
            SmsMessage.status == SmsStatus.SENT, SmsMessage.provider == found.provider,
            SmsMessage.provider_id.is_not(None), SmsMessage.sent_at >= _now() - _OLD,
            func.coalesce(SmsMessage.checked_at, SmsMessage.sent_at) < _now() - _CHECK_EVERY,
        ).order_by(SmsMessage.checked_at, SmsMessage.id).limit(20)
    ).all():
        try:
            arrived = panels.delivered(found, row.provider_id)
        except (UnavailableError, panels.Blocked, panels.Unclear):
            return
        except panels.Refused:
            arrived = None
        row.checked_at = _now()
        if arrived is not None:
            row.status = SmsStatus.DELIVERED if arrived else SmsStatus.FAILED
        db.commit()


def problem(db: Session) -> str | None:
    """Why the oldest waiting message has not gone, when the panel said so."""
    return db.scalar(
        select(SmsMessage.error).where(
            SmsMessage.status == SmsStatus.QUEUED, SmsMessage.error.is_not(None)
        ).order_by(SmsMessage.id).limit(1)
    )


def recent(db: Session, limit: int = 50) -> list[SmsMessage]:
    return list(db.scalars(select(SmsMessage).order_by(SmsMessage.id.desc()).limit(limit)))
