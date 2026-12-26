"""Background notification worker: generate reminders + dispatch due notifications.

Run as its own process:  `python -m app.notifications.worker`

Admin-triggered broadcasts and reminders are dispatched immediately by the bot
handlers; this worker is the periodic safety net that also produces the
automatic low-session / course-ending reminders, and delivers anything scheduled.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime

from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import UnavailableError
from app.core.logging import setup_logging
from app.db.init import init_dev_schema
from app.db.session import session_scope
from app.notifications import service
from app.services import bootstrap, chat, check_ins, foods, heartbeat, progress, receipts
from app.services import courses as courses_service

logger = logging.getLogger(__name__)


def run_once(now: datetime | None = None) -> tuple[int, int]:
    """One worker cycle: (reminders queued, notifications delivered)."""
    settings = get_settings()
    queued = 0
    with session_scope() as db:
        courses_service.finish_ended_terms(db)
        chat.drop_old_videos(db)
        if settings.reminders_enabled:
            queued = (
                service.generate_reminders(db) + receipts.remind_ending(db) + check_ins.remind(db)
            )
            queued += progress.remind(db)
        delivered = service.dispatch_due(db, now=now)
    return queued, delivered


def follow_food_library() -> None:
    """On its own, so a slow or broken site never holds a notification back."""
    try:
        with session_scope() as db:
            added = foods.follow_library(db, clock.today())
        if added:
            logger.info("food bank: %s new food(s) from the library", added)
    except UnavailableError:
        logger.warning("food library not reachable; asking again tomorrow")
    except Exception:
        logger.exception("reading the food library failed")


def rest(seconds: int) -> None:
    """Sleep until the next cycle, still showing that the worker is alive."""
    until = time.monotonic() + seconds
    while (left := until - time.monotonic()) > 0:
        heartbeat.beat(heartbeat.WORKER)
        time.sleep(min(left, heartbeat.EVERY))


def run_worker() -> None:
    setup_logging()
    init_dev_schema()
    with session_scope() as db:
        bootstrap.seed_all(db)

    interval = max(get_settings().reminder_interval_seconds, 60)
    logger.info("notification worker started (interval=%ss)", interval)
    while True:
        try:
            queued, delivered = run_once()
            if queued or delivered:
                logger.info("worker cycle: %s reminder(s) queued, %s delivered", queued, delivered)
        except Exception:
            logger.exception("worker cycle failed")
        follow_food_library()
        rest(interval)


if __name__ == "__main__":
    run_worker()
