"""The link a website form shows once: `/start rg_<token>` joins this chat to that account.

The bot names the account and asks; only the person pressing «حساب منه» is joined. That
question is the defence against someone sending their own link to another person.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from app.bots.common import callbacks as cb
from app.bots.common.context import BotContext
from app.copy import site_texts as S
from app.models import Person
from app.services import site_registrations as site_service
from app.services import web_link

FLOW = "site_link"
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{16,40}$")
_ANSWERS = {
    web_link.LINKED: S.LINKED, web_link.ALREADY: S.LINKED, web_link.REFUSED_STAFF: S.STAFF,
    web_link.REFUSED_HAS_WEB: S.NEEDS_COACH, web_link.REFUSED_BOTH: S.NEEDS_COACH,
}


def token_from_start(text: str) -> str | None:
    """The token in `/start rg_<token>`; "" when malformed, None for any other message."""
    prefix = f"/start {site_service.START_PREFIX}"
    if not text.startswith(prefix):
        return None
    token = text[len(prefix):].strip()
    return token if _TOKEN.match(token) else ""


def offer(ctx: BotContext, db: Session, chat_id: object, token: str) -> None:
    row = site_service.pending_link(db, token, ctx.platform) if token else None
    if row is None:
        ctx.send(chat_id, S.EXPIRED)
        return
    text = S.ASK.format(name=row.name, username=site_service.username_of(db, row))
    ctx.send(chat_id, text, {"inline_keyboard": [
        [{"text": S.CONFIRM, "callback_data": f"{cb.SITE_LINK}{cb.SEP}ok{cb.SEP}{token}"}],
        [{"text": S.REFUSE, "callback_data": f"{cb.SITE_LINK}{cb.SEP}no{cb.SEP}{token}"}],
    ]})


def answer(
    ctx: BotContext, db: Session, chat_id: object, user_id: str, person: Person,
    message_id: int | None, rest: str | None,
) -> None:
    decision, _, token = (rest or "").partition(cb.SEP)
    if decision not in ("ok", "no") or not _TOKEN.match(token):
        ctx.show(chat_id, S.EXPIRED, None, message_id)
        return
    alive = site_service.pending_link(db, token, ctx.platform) is not None
    outcome = site_service.answer_link(
        db, token, ctx.platform, user_id, person, accepted=decision == "ok"
    )
    if outcome is None:
        text = S.REFUSED if alive and decision == "no" else S.EXPIRED
    else:
        text = _ANSWERS[outcome]
    ctx.show(chat_id, text, None, message_id)
