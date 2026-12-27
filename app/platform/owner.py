"""The first way in to a panel that is only the platform's (PLATFORM_ONLY).

    python -m app.platform.owner "name"

makes the owner's account, if it is not there, and prints a link that works once, where they pick
a username and password. Run again when the password is lost; the earlier link stops working.
With `--month 999000` it also sells a monthly plan at that price (Toman) and lets coaches order
a panel by themselves, when there is no plan yet.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.copy import platform_texts as T
from app.core import tenancy
from app.core.config import base_settings
from app.core.exceptions import NotFoundError
from app.db.session import session_scope
from app.models import Person, Role, StudentType, WebSession
from app.platform import billing
from app.platform.db import platform_scope
from app.platform.models import PlatformSetting, utcnow
from app.services import persons, web_accounts

_KEY = "owner_invite"  # "<hash of the token> <until>"; not among the owner's own settings
_LIVES = timedelta(days=2)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _owner(db: Session) -> Person | None:
    return db.scalar(select(Person).where(Person.role == Role.COACH).order_by(Person.id))


def invite(name: str) -> str:
    if not (tenancy.is_multi() and base_settings().platform_only):
        raise SystemExit("PLATFORM_DOMAIN and PLATFORM_ONLY are not set in .env")
    with tenancy.use(tenancy.main()), session_scope() as db:
        if _owner(db) is None:
            persons.create(db, name=name, role=Role.COACH, student_type=StudentType.IN_PERSON)
    token = secrets.token_urlsafe(32)
    with platform_scope() as books:
        books.execute(delete(PlatformSetting).where(PlatformSetting.key == _KEY))
        until = (utcnow() + _LIVES).isoformat()
        books.add(PlatformSetting(key=_KEY, value=f"{_hash(token)} {until}"))
    return f"{base_settings().app_base_url.rstrip('/')}/welcome#{token}"


def open_shop(price: int) -> None:
    with platform_scope() as books:
        if billing.plans(books):
            return
        billing.save_plan(books, None, T.MONTHLY_TITLE, T.MONTHLY_TEXT, price, 30, None, True)
        billing.save_settings(books, {"signup_open": "1"})


def _check(books: Session, token: str) -> PlatformSetting:
    row = books.get(PlatformSetting, _KEY)
    held, _, until = (row.value if row else "").partition(" ")
    if (
        not base_settings().platform_only or not held
        or not hmac.compare_digest(held, _hash(token)) or datetime.fromisoformat(until) < utcnow()
    ):
        raise NotFoundError(T.BAD_OWNER_INVITE)
    return row


def invited_name(db: Session, token: str) -> str:
    with platform_scope() as books:
        _check(books, token)
    return _owner(db).name


def accept(db: Session, token: str, username: str, password: str) -> Person:
    with platform_scope() as books:
        row = _check(books, token)
        person = _owner(db)
        web_accounts.set_credentials(db, person.id, username, password)
        # Last, and only once: of two that arrive together one gets nothing.
        if books.execute(delete(PlatformSetting).where(
            PlatformSetting.key == _KEY, PlatformSetting.value == row.value
        ).execution_options(synchronize_session=False)).rowcount != 1:
            raise NotFoundError(T.BAD_OWNER_INVITE)
    db.execute(delete(WebSession).where(WebSession.person_id == person.id))
    db.commit()
    return person


if __name__ == "__main__":
    asked = argparse.ArgumentParser(prog="python -m app.platform.owner")
    asked.add_argument("name", nargs="?", default="GymCore")
    asked.add_argument("--month", type=int, metavar="TOMAN")
    given = asked.parse_args()
    link = invite(given.name.strip() or "GymCore")
    if given.month:
        open_shop(given.month)
    print(link)
