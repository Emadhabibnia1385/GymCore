"""Is everything running? What the coach would otherwise hear first from a student.

The bots, the worker, the last backup and the messages that never arrived, read from what each
leaves behind; nothing here restarts or repairs anything.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.copy import system_texts as S
from app.core.config import base_settings, get_settings
from app.models import Notification, NotificationStatus, Person
from app.services import heartbeat

# A bot asks for updates every half minute, the worker beats every minute.
_SILENT = timedelta(minutes=5)
_BACKUP_OLD = timedelta(days=2)
_FAILED_DAYS = 7
OK, OFF, BAD = "ok", "off", "bad"


@dataclass(frozen=True)
class Part:
    key: str
    title: str
    state: str  # ok | off (never set up) | bad
    detail: str
    at: datetime | None = None


def _process(db: Session, name: str, title: str, configured: bool, off: str) -> Part:
    if not configured:
        return Part(name, title, OFF, off)
    seen = heartbeat.last(db, name)
    if seen is None:
        return Part(name, title, BAD, S.NEVER)
    if datetime.now(UTC) - seen > _SILENT:
        return Part(name, title, BAD, S.SILENT, seen)
    return Part(name, title, OK, S.RUNNING, seen)


def last_backup() -> tuple[datetime | None, bool]:
    """(when, with the uploaded files): deploy/backup.sh leaves them here; the backups
    themselves are root's alone."""
    try:
        when, _, missing = (
            (base_settings().upload_dir / ".last-backup").read_text().strip().partition(" ")
        )
        return datetime.fromisoformat(when), not missing
    except (OSError, ValueError):
        return None, False


def _backup() -> Part:
    at, with_files = last_backup()
    if at is None:
        return Part("backup", S.BACKUP, BAD, S.BACKUP_NONE)
    if datetime.now(UTC) - at > _BACKUP_OLD:
        return Part("backup", S.BACKUP, BAD, S.BACKUP_OLD, at)
    if not with_files:
        return Part("backup", S.BACKUP, BAD, S.BACKUP_NO_FILES, at)
    return Part("backup", S.BACKUP, OK, S.BACKUP_OK, at)


def parts(db: Session) -> list[Part]:
    settings = get_settings()
    return [
        _process(db, heartbeat.TELEGRAM, S.TELEGRAM, bool(settings.telegram_bot_token), S.NO_BOT),
        _process(db, heartbeat.BALE, S.BALE, bool(settings.bale_bot_token), S.NO_BOT),
        _process(db, heartbeat.WORKER, S.WORKER, True, ""),
        _backup(),
    ]


def _failed_where():
    since = (datetime.now(UTC) - timedelta(days=_FAILED_DAYS)).replace(tzinfo=None)
    return Notification.status == NotificationStatus.FAILED, Notification.failed_at >= since


def count_failed(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Notification).where(*_failed_where())) or 0


def failed(db: Session, limit: int = 20) -> list[tuple[Notification, str | None]]:
    """Messages given up on in the last week, newest first, with the student's name."""
    return [
        (row, name) for row, name in db.execute(
            select(Notification, Person.name)
            .outerjoin(Person, Person.id == Notification.person_id)
            .where(*_failed_where()).order_by(Notification.id.desc()).limit(limit)
        )
    ]


def count_problems(db: Session) -> int:
    return sum(part.state == BAD for part in parts(db)) + bool(count_failed(db))
