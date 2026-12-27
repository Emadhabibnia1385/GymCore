"""A coach making a panel of their own, with the trial days and nobody's help.

Each panel is a database, so it is kept from being made in bulk: closed until the owner opens it,
one panel for a mobile number, so many a day, and, when the owner's SMS panel is on, a code sent to
the number first. The username and password are picked afterwards, behind the same one-time link
an invited coach gets.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
import secrets
from datetime import UTC, datetime, time, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.copy import platform_texts as T
from app.core import clock, tenancy
from app.core.config import base_settings
from app.core.exceptions import ConflictError, DomainError, UnavailableError, ValidationError
from app.core.phone import normalize_phone
from app.db.session import session_scope
from app.platform import coaches, leads, online, periods, registry
from app.platform.db import platform_scope
from app.platform.models import Account, PhoneCode, WorkspaceState, utcnow
from app.services import sms, sms_panels

logger = logging.getLogger(__name__)

_MOBILE = re.compile(r"09\d{9}")
_CODE_LIVES = timedelta(minutes=10)
_BETWEEN = timedelta(seconds=60)
_HOURLY = 4  # codes to one number
_TRIES = 5
_CODES_PER_PANEL = 5  # a day's codes, for each panel that may be made in it


def is_open() -> bool:
    if not tenancy.is_multi():
        return False
    with platform_scope() as db:
        return periods.setting(db, "signup_open") == "1"


def needs_code() -> bool:
    """Only when a message can be sent: the SMS panel of the installation's own gym."""
    with tenancy.use(tenancy.main()), session_scope() as db:
        return sms.is_on(db)


def _today() -> datetime:
    midnight = datetime.combine(clock.today(), time(), tzinfo=clock.local_now().tzinfo)
    return midnight.astimezone(UTC).replace(tzinfo=None)


def _check(db: Session, raw: str) -> str:
    """The number, when a panel may be made with it now."""
    if periods.setting(db, "signup_open") != "1":
        raise ConflictError(T.SIGNUP_CLOSED)
    phone = normalize_phone(raw)
    if not _MOBILE.fullmatch(phone):
        raise ValidationError(T.SIGNUP_PHONE)
    if db.scalar(select(Account.id).where(Account.phone == phone).limit(1)):
        raise ConflictError(T.SIGNUP_USED)
    made = db.scalar(select(func.count(Account.id)).where(
        Account.self_made, Account.created_at >= _today()))
    if made >= int(periods.setting(db, "signup_daily")):
        raise ConflictError(T.SIGNUP_FULL)
    return phone


def _hash(phone: str, code: str) -> str:
    """Keyed: five digits alone could be guessed back from a plain hash."""
    return hmac.new(
        base_settings().secret_key.encode(), f"signup:{phone}:{code}".encode(), hashlib.sha256
    ).hexdigest()


def send_code(raw_phone: str) -> None:
    code = str(10_000 + secrets.randbelow(90_000))
    with platform_scope() as db:
        phone, now = _check(db, raw_phone), utcnow()
        sent = list(db.scalars(select(PhoneCode.created_at).where(
            PhoneCode.phone == phone, PhoneCode.created_at > now - timedelta(hours=1))))
        if sent and max(sent) > now - _BETWEEN:
            raise ConflictError(T.SIGNUP_SOON)
        if len(sent) >= _HOURLY:
            raise ConflictError(T.SIGNUP_MANY)
        today = db.scalar(
            select(func.count(PhoneCode.id)).where(PhoneCode.created_at >= _today()))
        if today >= int(periods.setting(db, "signup_daily")) * _CODES_PER_PANEL:
            raise ConflictError(T.SIGNUP_FULL)
        db.add(PhoneCode(phone=phone, code_hash=_hash(phone, code)))
    with tenancy.use(tenancy.main()), session_scope() as db:
        panel = sms.config(db)
    try:
        if panel is None:
            raise UnavailableError(T.SIGNUP_NOT_SENT)
        sms_panels.send(panel, phone, T.SIGNUP_SMS.format(code=code))
    except sms_panels.Unclear:
        pass  # it may well arrive
    except DomainError as exc:  # its words are for the owner, not for a stranger
        logger.warning("a sign-up code was not sent: %s", type(exc).__name__)
        raise UnavailableError(T.SIGNUP_NOT_SENT) from None


def _use_code(phone: str, code: str) -> None:
    """The newest code of this number, once, and only a few guesses at it."""
    with platform_scope() as db:
        row = db.scalar(
            select(PhoneCode).where(
                PhoneCode.phone == phone, PhoneCode.created_at > utcnow() - _CODE_LIVES
            ).order_by(PhoneCode.id.desc()).limit(1)
        )
        # The guess is counted before it is looked at, so many at once count as many.
        counted = row is not None and db.execute(
            update(PhoneCode).where(
                PhoneCode.id == row.id, PhoneCode.used.is_(False), PhoneCode.tries < _TRIES
            ).values(tries=PhoneCode.tries + 1).execution_options(synchronize_session=False)
        ).rowcount == 1
    if not counted or not hmac.compare_digest(row.code_hash, _hash(phone, normalize_phone(code))):
        raise ValidationError(T.SIGNUP_CODE)
    with platform_scope() as db:
        if db.execute(
            update(PhoneCode).where(PhoneCode.id == row.id, PhoneCode.used.is_(False))
            .values(used=True).execution_options(synchronize_session=False)
        ).rowcount != 1:
            raise ValidationError(T.SIGNUP_CODE)


def _about(about: leads.About) -> str:
    """What the owner reads of it in the bot, a line for each thing that was written."""
    said = [
        about.business, about.city, T.LEAD_KINDS.get(about.kind or ""),
        T.LEAD_SIZES.get(about.size or ""), about.wants,
    ]
    return "".join(f"\n{line.strip()[:300]}" for line in said if line and line.strip())


def order(name: str, raw_phone: str, about: leads.About) -> None:
    """Only the request: the owner calls them back and makes the panel."""
    name, phone = coaches.clean_name(name), normalize_phone(raw_phone)
    if not _MOBILE.fullmatch(phone):
        raise ValidationError(T.SIGNUP_PHONE)
    with platform_scope() as db:
        # Somebody with a panel already gets no hint of it here; it is one more person to call.
        leads.order(db, name, phone, about)
    online.tell_owner(T.OWNER_ORDER.format(name=name, phone=phone, about=_about(about)))


def register(
    name: str, slug: str, raw_phone: str, code: str, about: leads.About | None = None
) -> str | None:
    """The link to the new panel, where the coach picks a username and password. None when it
    was not built: the owner is told and finishes it."""
    with platform_scope() as db:
        # Everything that can be wrong is said before the code is spent.
        phone = _check(db, raw_phone)
        name, slug = coaches.clean_name(name), coaches.clean_slug(slug)
        coaches.free_slug(db, slug)
    if needs_code():
        _use_code(phone, code)
    about = about or leads.About()
    with platform_scope() as db:
        lead_id = leads.order(db, name, phone, about).id
    made = coaches.add(
        name, slug, phone, None, None, T.SIGNUP_ACTOR, self_made=True, lead_id=lead_id
    )
    with platform_scope() as db:
        is_ready = coaches.get(db, made).state == WorkspaceState.READY
    if not is_ready:
        online.tell_owner(T.OWNER_SIGNUP_FAILED.format(name=name, phone=phone))
        return None
    link = coaches.invite(made, T.SIGNUP_ACTOR)
    online.tell_owner(
        T.OWNER_SIGNUP.format(name=name, phone=phone, host=registry.host_of(slug)) + _about(about)
    )
    return link
