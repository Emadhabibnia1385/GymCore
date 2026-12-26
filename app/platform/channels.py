"""A coach's own bots and address, set by the coach in their panel."""

from __future__ import annotations

import hashlib
import re
import socket

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.bots.common.client import BotApiError, BotClient
from app.copy import platform_texts as T
from app.core import secret_box, tenancy
from app.core.config import base_settings
from app.core.exceptions import ConflictError, NotFoundError, UnavailableError, ValidationError
from app.models import ChannelIdentity, Person, Platform, Role
from app.platform import coaches, registry
from app.platform.db import platform_scope
from app.platform.models import Bot, Domain, WorkspaceRow, utcnow

_TOKEN = re.compile(r"^\d{5,15}:[A-Za-z0-9_-]{20,80}$")
_HOST = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}$")


def _row(db: Session) -> WorkspaceRow:
    return coaches.get(db, tenancy.current().id)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _ask(platform: Platform, token: str) -> str:
    """The bot's username, from the platform itself: a wrong token is found now, by the person
    who typed it, and not later by an athlete who gets no answer."""
    base = base_settings()
    address = base.telegram_api_base if platform is Platform.TELEGRAM else base.bale_api_base
    name, client = T.PLATFORM_NAMES[platform.value], BotClient(address, token, platform)
    try:
        username = str((client.call("getMe") or {}).get("username") or "")
        # A bot that was used elsewhere may still deliver there; it could not be listened to here.
        client.call("deleteWebhook")
    except BotApiError as exc:
        # «failed:» is an answer, and a no; anything else is a platform that did not answer.
        if " failed: " in str(exc):
            raise ValidationError(T.TOKEN_REFUSED.format(platform=name)) from None
        raise UnavailableError(T.TOKEN_UNREACHABLE.format(platform=name)) from None
    finally:
        client.close()
    return username


def set_bot(platform: Platform, token: str, coach: Session) -> str:
    token = "".join((token or "").split())
    if not _TOKEN.match(token):
        raise ValidationError(T.BAD_TOKEN)
    base = base_settings()
    if token in (base.telegram_bot_token, base.bale_bot_token):
        raise ConflictError(T.TOKEN_USED)
    username = _ask(platform, token)
    try:
        with platform_scope() as db:
            row = _row(db)
            other = db.scalar(select(Bot).where(Bot.token_hash == _hash(token)))
            if other is not None and other.workspace_id != row.id:
                raise ConflictError(T.TOKEN_USED)
            bot = db.scalar(select(Bot).where(
                Bot.workspace_id == row.id, Bot.platform == platform.value
            )) or Bot(workspace_id=row.id, platform=platform.value)
            bot.token = secret_box.seal(token, registry.BOT_PURPOSE, base.secret_key)
            bot.token_hash, bot.username = _hash(token), username
            bot.owner_ids = _owner_ids(coach, platform)
            db.add(bot)
            coaches.log(db, row.account_id, row.account.name, T.E_BOT_SET.format(
                platform=T.PLATFORM_NAMES[platform.value], username=username
            ))
    except IntegrityError:  # two panels sent the same one at the same moment
        raise ConflictError(T.TOKEN_USED) from None
    registry.forget()
    return username


def remove_bot(platform: Platform) -> None:
    with platform_scope() as db:
        row = _row(db)
        for bot in row.bots:
            if bot.platform == platform.value:
                db.delete(bot)
                coaches.log(db, row.account_id, row.account.name, T.E_BOT_OFF.format(
                    platform=T.PLATFORM_NAMES[platform.value]
                ))
    registry.forget()


def _owner_ids(coach: Session, platform: Platform) -> str:
    """The coach's own accounts on the platform, from their panel's database."""
    found = coach.scalars(
        select(ChannelIdentity.platform_user_id).join(Person)
        .where(ChannelIdentity.platform == platform, Person.role.in_((Role.COACH, Role.ADMIN)))
        .order_by(ChannelIdentity.id)
    )
    return ",".join(i for i in found if i.isdigit())[:200]


def sync_owners(coach: Session) -> None:
    """Where the coach's own messages go. Followed from the panel, so nobody types an id."""
    workspace = tenancy.current()
    if workspace.is_main:
        return
    changed = False
    with platform_scope() as db:
        for bot in _row(db).bots:
            ids = _owner_ids(coach, Platform(bot.platform))
            if bot.owner_ids != ids:
                bot.owner_ids, changed = ids, True
    if changed:
        registry.forget()


# --- the address ---


def set_domain(raw: str) -> str:
    host = (raw or "").strip().lower().rstrip(".")
    if not _HOST.match(host):
        raise ValidationError(T.BAD_HOST)
    ours = base_settings().platform_domain.lower()
    if host == ours or host.endswith(f".{ours}") or registry.is_main_host(host):
        raise ValidationError(T.HOST_OURS)
    try:
        with platform_scope() as db:
            row = _row(db)
            if db.scalar(select(Domain.id).where(
                Domain.host == host, Domain.workspace_id != row.id
            )):
                raise ConflictError(T.HOST_USED)
            kept = row.domains[0] if row.domains else Domain(workspace_id=row.id)
            if kept.host != host:
                kept.host, kept.verified_at = host, None
                db.add(kept)
                coaches.log(db, row.account_id, row.account.name, T.E_DOMAIN.format(host=host))
    except IntegrityError:
        raise ConflictError(T.HOST_USED) from None
    registry.forget()
    return host


def _addresses(host: str) -> set[str]:
    try:
        return {row[4][0] for row in socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)}
    except OSError:
        return set()


def leads_here(host: str) -> bool:
    """Whoever can point a name at this server controls it; that is all the proof needed."""
    return bool(_addresses(host) & _addresses(base_settings().platform_domain))


def check_domain() -> bool:
    with platform_scope() as db:
        row = _row(db)
        if not row.domains:
            raise NotFoundError(T.NO_HOST)
        host = row.domains[0].host
    if not leads_here(host):
        return False
    confirm_domain(tenancy.current().id)
    return True


def confirm_domain(workspace_id: int, actor: str | None = None) -> None:
    """Also pressed by the owner, for a name behind a CDN, whose addresses are not ours."""
    with platform_scope() as db:
        row = coaches.get(db, workspace_id)
        if not row.domains:
            raise NotFoundError(T.NO_HOST)
        domain = row.domains[0]
        if domain.verified_at is None:
            domain.verified_at = utcnow()
            coaches.log(
                db, row.account_id, actor or row.account.name,
                T.E_DOMAIN_OK.format(host=domain.host),
            )
    registry.forget()


def remove_domain(workspace_id: int, actor: str | None = None) -> None:
    with platform_scope() as db:
        row = coaches.get(db, workspace_id)
        for domain in row.domains:
            db.delete(domain)
            coaches.log(
                db, row.account_id, actor or row.account.name,
                T.E_DOMAIN_OFF.format(host=domain.host),
            )
    registry.forget()
