"""Immediate push to clients / the coach via Telegram + Bale.

This is the low-level "send now" path used by domain events (attendance,
payment, new plan). Sends run in a daemon thread so an unreachable Bot API
never blocks or fails the originating request; failures are logged, never
raised. The scheduled/queued/idempotent notification system (with retries)
lives in `app/notifications/` and records rows in the `notifications` table.
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from sqlalchemy.orm import Session

from app.bots.common.client import build_client
from app.core import tenancy
from app.core.config import get_settings
from app.models import Person, Platform
from app.services import sms

logger = logging.getLogger(__name__)

# Tests and scripts flip this off to keep runs fully offline.
enabled = True

_BOT_PLATFORMS = (Platform.TELEGRAM, Platform.BALE)


def _send(platform: Platform, chat_id: str, text: str) -> bool:
    client = build_client(platform)
    if client is None:
        return False
    try:
        client.send_message(chat_id, text)
        return True
    except Exception:
        logger.warning("Failed to notify %s chat %s", platform.value, chat_id)
        return False
    finally:
        client.close()


def _dispatch(targets: list[tuple[Platform, str]], text: str) -> None:
    if not enabled or not targets:
        return

    def worker() -> None:
        for platform, chat_id in targets:
            _send(platform, chat_id, text)

    tenancy.start_thread(worker)


def person_targets(person: Person) -> list[tuple[Platform, str]]:
    return [
        (identity.platform, identity.platform_user_id)
        for identity in person.identities
        if identity.platform in _BOT_PLATFORMS
    ]


def reaches(db: Session, person: Person) -> bool:
    """Is there any way to write to this person: a bot, or SMS where the coach has it on?"""
    return bool(person_targets(person)) or sms.reaches(db, person)


def notify_person(db: Session, person: Person, text: str, by_sms: bool = False) -> None:
    """Send `text` to every bot account linked to this person.

    `by_sms` marks what is worth paying a text message for, when they have no bot: money, a new
    program, the coach's own words. Not every session.
    """
    targets = person_targets(person)
    if targets:
        _dispatch(targets, text)
    elif by_sms:
        sms.queue(db, person, text)


def _send_file(
    platform: Platform, chat_id: str, content: bytes, filename: str, caption: str
) -> bool:
    client = build_client(platform)
    if client is None:
        return False
    try:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "file"
            path.write_bytes(content)
            client.send_document_path(chat_id, path, filename, caption)
        return True
    except Exception:
        logger.warning("Failed to send a file to %s chat %s", platform.value, chat_id)
        return False
    finally:
        client.close()


def notify_person_file(
    person: Person, content: bytes, filename: str, caption: str, instead: list[str]
) -> None:
    """Send a file to every bot account of this person; where it fails, the words `instead`."""
    send_file(person_targets(person), content, filename, caption, instead)


def send_file(
    targets: list[tuple[Platform, str]], content: bytes, filename: str, caption: str,
    instead: list[str],
) -> None:
    if not enabled or not targets:
        return

    def worker() -> None:
        for platform, chat_id in targets:
            if _send_file(platform, chat_id, content, filename, caption):
                continue
            for text in instead:
                if not _send(platform, chat_id, text):
                    break  # the rest would arrive without its beginning

    tenancy.start_thread(worker)


def notify_owner(text: str) -> None:
    """Send `text` to every configured owner ID on every platform."""
    settings = get_settings()
    targets: list[tuple[Platform, str]] = []
    for owner_id in settings.telegram_owner_id_list:
        targets.append((Platform.TELEGRAM, str(owner_id)))
    for owner_id in settings.bale_owner_id_list:
        targets.append((Platform.BALE, str(owner_id)))
    _dispatch(targets, text)
