"""Signs of life from the bots and the worker, which run apart from the web panel.

Each writes the time into the settings table once a minute. When one stops, students get no
answer or no reminder and nothing else would say so; services/system.py reads these.
"""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core import tenancy
from app.db.session import session_scope
from app.models import Setting
from app.services import settings as settings_service

logger = logging.getLogger(__name__)

EVERY = 60  # seconds
WORKER, TELEGRAM, BALE = "worker", "telegram", "bale"
_last: dict[tuple, float] = {}


def _key(name: str) -> str:
    return f"beat_{name}"


def beat(name: str) -> None:
    """Never raises: a busy database must not stop the bot it reports on."""
    now, mine = time.monotonic(), tenancy.key(name)
    if now - _last.get(mine, float("-inf")) < EVERY:
        return
    _last[mine] = now
    try:
        with session_scope() as db:
            settings_service.set_value(db, _key(name), datetime.now(UTC).isoformat())
    except Exception:
        logger.warning("could not record the heartbeat of %s", name)


def last(db: Session, name: str) -> datetime | None:
    row = db.get(Setting, _key(name))
    return datetime.fromisoformat(row.value) if row else None
