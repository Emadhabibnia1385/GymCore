"""The bots' usernames, for links into them («https://t.me/<name>?start=…»).

An operator may write one in `.env`; otherwise the platform is asked once with the bot's token,
so a link can never point at somebody else's bot.
"""

from __future__ import annotations

import time

from app.bots.common.client import BotApiError, build_client
from app.core import tenancy
from app.core.config import get_settings
from app.models import Platform

_AGAIN = 300  # seconds before a platform that did not answer is asked again
_known: dict[tuple, tuple[str, float]] = {}  # by the token's owner, so a new bot is asked again


def of(platform: Platform) -> str:
    """Without the «@»; empty when there is no such bot."""
    settings = get_settings()
    written = (settings.telegram_bot_username if platform is Platform.TELEGRAM
               else settings.bale_bot_username)
    if written.strip():
        return written.strip().lstrip("@")
    token = (settings.telegram_bot_token if platform is Platform.TELEGRAM
             else settings.bale_bot_token)
    mine = tenancy.key(platform, token)
    name, asked = _known.get(mine, ("", float("-inf")))
    if name or time.monotonic() - asked < _AGAIN:
        return name
    try:
        client = build_client(platform)
        name = str((client.call("getMe") or {}).get("username") or "") if client else ""
    except BotApiError:
        name = ""
    _known[mine] = (name, time.monotonic())
    return name
