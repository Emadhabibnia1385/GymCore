"""Background notification worker: generate reminders + dispatch due notifications.

Run as its own process:  `python -m app.notifications.worker`

Admin-triggered broadcasts and reminders are dispatched immediately by the bot
handlers; this worker is the periodic safety net that also produces the
automatic low-session / course-ending reminders, and delivers anything scheduled.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import datetime

from app.core import clock, tenancy
from app.core.config import base_settings, get_settings
from app.core.exceptions import UnavailableError
from app.core.logging import setup_logging
from app.db.init import init_dev_schema
from app.db.session import session_scope
from app.notifications import service
from app.platform import channels, leads, notices, online, registry
from app.services import (
    bootstrap,
    chat,
    check_ins,
    foods,
    heartbeat,
    online_payments,
    progress,
    receipts,
    sequences,
    sms,
)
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
                + progress.remind(db)
                + sequences.run(db)
            )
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


def look_after_subscription() -> None:
    """Where the coach's own messages go, and telling them their time is running out."""
    if tenancy.current().is_main:
        remind_of_calls()
        return
    with session_scope() as db:
        channels.sync_owners(db)
    fresh = registry.get(tenancy.current().id)
    if fresh is not None:
        with tenancy.use(fresh):
            notices.remind()


def remind_of_calls() -> None:
    """The platform's owner, in the morning, about who to call today."""
    if not tenancy.is_multi() or clock.local_now().hour < 9:
        return
    text = leads.remind()
    if text:
        online.tell_owner(text)


def for_every_coach(work: Callable[[], None]) -> None:
    """One after another; what goes wrong for one is logged and the next has their turn."""
    try:
        everyone = registry.running()
    except Exception:
        logger.exception("could not read the list of coaches")
        return
    for workspace in everyone:
        try:
            with tenancy.use(workspace):
                work()
        except Exception:
            logger.exception("worker cycle failed for %s", workspace.slug)


def cycle() -> None:
    try:
        queued, delivered = run_once()
        if queued or delivered:
            logger.info("worker cycle: %s reminder(s) queued, %s delivered", queued, delivered)
    except Exception:
        logger.exception("worker cycle failed")
    look_after_subscription()
    follow_food_library()


def every_minute() -> None:
    """What cannot wait for the next cycle: money on its way from the bank, and text messages."""
    heartbeat.beat(heartbeat.WORKER)
    if tenancy.is_multi() and tenancy.current().is_main:
        try:
            online.follow_up()
        except Exception:
            logger.exception("asking about the coaches' payments failed")
    for work in (online_payments.follow_up, sms.dispatch, sms.follow_up):
        try:
            with session_scope() as db:
                work(db)
        except Exception:
            logger.exception("%s.%s failed", work.__module__, work.__name__)


def rest(seconds: int) -> None:
    """Sleep until the next cycle, still showing that the worker is alive."""
    until = time.monotonic() + seconds
    while (left := until - time.monotonic()) > 0:
        for_every_coach(every_minute)
        time.sleep(min(left, heartbeat.EVERY))


def run_worker() -> None:
    setup_logging()
    init_dev_schema()
    with tenancy.use(tenancy.main()), session_scope() as db:
        bootstrap.seed_all(db)

    interval = max(base_settings().reminder_interval_seconds, 60)
    logger.info("notification worker started (interval=%ss)", interval)
    while True:
        for_every_coach(cycle)
        rest(interval)


if __name__ == "__main__":
    run_worker()
