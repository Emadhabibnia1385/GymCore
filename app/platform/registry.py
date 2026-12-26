"""Which coach an address, or a bot, belongs to.

Read from the platform's database and kept for a few seconds, because every request asks.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import threading
import time
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core import clock, secret_box, tenancy
from app.core.config import Settings, base_settings
from app.core.tenancy import Workspace
from app.platform import periods
from app.platform.db import platform_scope
from app.platform.models import Account, WorkspaceRow, WorkspaceState

logger = logging.getLogger(__name__)

_KEEP = 5.0  # seconds
BOT_PURPOSE = "bot-token"


@dataclass(frozen=True)
class _Found:
    at: float
    by_id: dict[int, Workspace] = field(default_factory=dict)
    by_host: dict[str, int] = field(default_factory=dict)


_lock = threading.Lock()
_found: _Found | None = None


def host_of(slug: str) -> str:
    return f"{slug}.{base_settings().platform_domain}"


def _own_secret(workspace_id: int) -> str:
    """Different for every coach: what is sealed or signed for one is worth nothing to another."""
    return hmac.new(
        base_settings().secret_key.encode(), f"workspace:{workspace_id}".encode(), hashlib.sha256
    ).hexdigest()


def _settings(row: WorkspaceRow) -> Settings:
    base = base_settings()
    bots = {bot.platform: bot for bot in row.bots}
    own = next((d.host for d in row.domains if d.verified_at), host_of(row.slug))
    scheme = urlsplit(base.app_base_url).scheme or "https"

    def of(platform: str) -> dict[str, str]:
        bot, name = bots.get(platform), platform.lower()
        return {
            f"{name}_bot_token":
                secret_box.open_sealed(bot.token, BOT_PURPOSE, base.secret_key) if bot else "",
            f"{name}_owner_ids": bot.owner_ids if bot else "",
            f"{name}_bot_username": bot.username if bot else "",
        }

    return base.model_copy(update={
        **of("TELEGRAM"), **of("BALE"),
        "app_domain": own, "app_base_url": f"{scheme}://{own}",
        "upload_dir": base.upload_dir / "workspaces" / str(row.id),
        "secret_key": _own_secret(row.id),
        "site_api_key": "", "signup_url": "", "web_dev_login": False,
    })


def _workspace(row: WorkspaceRow, rules: periods.Rules) -> Workspace:
    ends_on = periods.last_day(row.account.periods)
    access = (
        tenancy.SUSPENDED if row.state == WorkspaceState.SUSPENDED
        else periods.access(ends_on, clock.today(), rules)
    )
    now = periods.current(row.account.periods, clock.today())
    return Workspace(
        row.id, row.slug, _settings(row), row.schema_name, access, ends_on,
        now.athletes if now else None,
    )


def _load() -> _Found:
    by_id, by_host = {}, {}
    with platform_scope() as db:
        rules = periods.rules(db)
        for row in db.scalars(select(WorkspaceRow).where(
            WorkspaceRow.state != WorkspaceState.BUILDING
        ).options(
            selectinload(WorkspaceRow.bots), selectinload(WorkspaceRow.domains),
            selectinload(WorkspaceRow.account).selectinload(Account.periods),
        )):
            by_id[row.id] = _workspace(row, rules)
            by_host[host_of(row.slug)] = row.id
            by_host.update({d.host: row.id for d in row.domains if d.verified_at})
    return _Found(time.monotonic(), by_id, by_host)


def _read() -> _Found:
    global _found
    with _lock:
        if _found is None or time.monotonic() - _found.at > _KEEP:
            _found = _load()
        return _found


def forget() -> None:
    """After a change, so that this process sees it at once; the others do within seconds."""
    global _found
    with _lock:
        _found = None


def _main_hosts() -> set[str]:
    base = base_settings()
    named = {base.app_domain, urlsplit(base.app_base_url).hostname, base.platform_domain}
    return {h.lower() for h in named if h} | {"localhost", "127.0.0.1"}


def is_main_host(host: str) -> bool:
    return host in _main_hosts()


def by_host(host: str) -> Workspace | None:
    """The panel at this address; None when it is nobody's."""
    name = host.lower().rsplit(":", 1)[0].rstrip(".")
    if name in _main_hosts():
        return tenancy.main()
    found = _read()
    workspace_id = found.by_host.get(name)
    return found.by_id.get(workspace_id) if workspace_id is not None else None


def get(workspace_id: int) -> Workspace | None:
    return tenancy.main() if workspace_id == tenancy.MAIN_ID else _read().by_id.get(workspace_id)


def running() -> list[Workspace]:
    """Every panel whose bots and reminders work: the first coach's, and all that are not
    closed or suspended."""
    if not tenancy.is_multi():
        return [tenancy.main()]
    return [tenancy.main(), *(
        w for w in _read().by_id.values() if w.access in (tenancy.OPEN, tenancy.READ_ONLY)
    )]
