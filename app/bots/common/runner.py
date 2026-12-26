"""Long-polling runner shared by both bot entrypoints.

Long polling is the safe default — the bots need no public web endpoint to
operate (see install.sh / README for optional webhook mode).
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass

from app.bots.common.client import build_client, token_of
from app.bots.common.context import make_context
from app.bots.common.router import Dispatcher
from app.core import tenancy
from app.core.logging import setup_logging
from app.db.init import init_dev_schema
from app.db.session import session_scope
from app.models import Platform
from app.platform import registry
from app.services import bootstrap, heartbeat

logger = logging.getLogger(__name__)

_ERROR_BACKOFF_SECONDS = 5


_LOOK_AGAIN_SECONDS = 5


def _seed() -> None:
    # Idempotent: makes a standalone bot run (without the API process) safe too.
    init_dev_schema()
    with session_scope() as db:
        bootstrap.seed_all(db)


def listen(platform: Platform, stop: threading.Event) -> None:
    """Answer the current coach's bot until told to stop."""
    client = build_client(platform)
    if client is None:
        return
    dispatcher = Dispatcher(make_context(client))
    me = client.call("getMe")
    logger.info("%s bot started as @%s", platform.value, (me or {}).get("username"))

    # Register the /start command so it appears in the bot's command menu.
    try:
        client.set_my_commands([{"command": "start", "description": "شروع و منوی اصلی"}])
    except Exception:
        logger.debug("setMyCommands failed (non-fatal)")

    offset: int | None = None
    while not stop.is_set():
        try:
            updates = client.get_updates(offset=offset)
        except Exception:
            logger.exception("getUpdates failed — retrying")
            stop.wait(_ERROR_BACKOFF_SECONDS)
            continue
        heartbeat.beat(platform.value.lower())  # the platform answered: the bot is reachable
        for update in updates:
            offset = update["update_id"] + 1
            dispatcher.handle_update(update)
    if offset is not None:  # or whoever listens next is given the last messages again
        try:
            client.get_updates(offset=offset, timeout=0)
        except Exception:
            logger.warning("the last updates could not be confirmed")
    client.close()


def run_bot(platform: Platform) -> None:
    setup_logging()
    if tenancy.is_multi():
        with tenancy.use(tenancy.main()):
            _seed()
        BotSupervisor(platform).run()
        return
    if build_client(platform) is None:
        raise SystemExit(f"{platform.value} bot token is not configured — set it in .env")
    _seed()
    listen(platform, threading.Event())


@dataclass
class _Running:
    workspace: tenancy.Workspace
    stop: threading.Event
    thread: threading.Thread


class BotSupervisor:
    """One platform's bots of all coaches, each listened to on a thread of its own.

    It follows the platform's database: a coach who connects a bot, changes its token or renews
    is served within seconds, without a restart. A new listener waits for the old one to end,
    because two on one bot would take each other's messages.
    """

    def __init__(self, platform: Platform):
        self.platform = platform
        self.running: dict[int, _Running] = {}

    def _start(self, workspace: tenancy.Workspace) -> None:
        stop = threading.Event()

        def work() -> None:
            try:
                listen(self.platform, stop)
            except Exception:  # one coach's bot never takes the others down
                logger.exception("the %s bot of %s stopped", self.platform.value, workspace.slug)
                stop.wait(_ERROR_BACKOFF_SECONDS)

        with tenancy.use(workspace):
            thread = tenancy.start_thread(work, f"{self.platform.value}-{workspace.slug}")
        self.running[workspace.id] = _Running(workspace, stop, thread)

    def look(self) -> None:
        """Bring what runs in line with what should."""
        wanted = {}
        for workspace in registry.running():
            with tenancy.use(workspace):
                if token_of(self.platform):
                    wanted[workspace.id] = workspace
        for workspace_id, now in list(self.running.items()):
            # The whole workspace is compared: an address or access that changed counts too.
            if wanted.get(workspace_id) != now.workspace:
                now.stop.set()
            if not now.thread.is_alive():
                del self.running[workspace_id]
        for workspace_id, workspace in wanted.items():
            if workspace_id not in self.running:
                self._start(workspace)

    def run(self) -> None:
        while True:
            try:
                self.look()
            except Exception:
                logger.exception("could not read the list of coaches; asking again")
            time.sleep(_LOOK_AGAIN_SECONDS)
