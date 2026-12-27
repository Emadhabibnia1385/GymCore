"""What the platform's owner does about coaches: add, invite, suspend, give days."""

from __future__ import annotations

import hashlib
import logging
import re
import secrets
from datetime import timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.copy import platform_texts as T
from app.core import clock, tenancy
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.phone import is_valid_phone, normalize_phone
from app.db.session import session_scope
from app.models import Person, Role, StudentType, WebSession
from app.platform import leads, periods, provision, registry
from app.platform.db import platform_scope
from app.platform.models import (
    Account,
    Event,
    Invite,
    Period,
    PeriodKind,
    WorkspaceRow,
    WorkspaceState,
    utcnow,
)
from app.services import persons, web_accounts

logger = logging.getLogger(__name__)

_SLUG = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
_RESERVED = frozenset({
    "www", "api", "app", "admin", "panel", "platform", "main", "mail", "smtp", "imap", "ftp",
    "ns1", "ns2", "dns", "cdn", "static", "assets", "status", "support", "help", "blog", "shop",
    "login", "auth", "account", "billing", "pay", "test", "dev", "staging", "demo", "gymcore",
    "autodiscover", "webmail", "root", "coach", "gym", "edge",
})
INVITE_DAYS = 7


def log(db: Session, account_id: int | None, actor: str, text: str) -> None:
    db.add(Event(account_id=account_id, actor=actor[:80], text=text[:400]))


def clean_slug(raw: str) -> str:
    slug = (raw or "").strip().lower()
    if not 3 <= len(slug) <= 30 or not _SLUG.match(slug):
        raise ValidationError(T.BAD_SLUG)
    if slug in _RESERVED or slug.startswith("xn-"):
        raise ValidationError(T.RESERVED_SLUG)
    return slug


def clean_name(raw: str) -> str:
    name = " ".join((raw or "").split())
    if not name:
        raise ValidationError(T.COACH_NAME)
    return name[:120]


def _phone(raw: str | None) -> str | None:
    phone = normalize_phone(raw or "")
    if phone and not is_valid_phone(phone):
        raise ValidationError(T.BAD_PHONE)
    return phone or None


def free_slug(db: Session, slug: str, except_id: int | None = None) -> None:
    taken = db.scalar(select(WorkspaceRow.id).where(WorkspaceRow.slug == slug))
    if taken is not None and taken != except_id:
        raise ConflictError(T.TAKEN_SLUG)


def get(db: Session, workspace_id: int) -> WorkspaceRow:
    row = db.get(WorkspaceRow, workspace_id)
    if row is None:
        raise NotFoundError(T.COACH_NOT_FOUND)
    return row


def add(
    name: str, slug: str, phone: str | None, note: str | None, trial_days: int | None, actor: str,
    self_made: bool = False, lead_id: int | None = None,
) -> int:
    """A coach with a panel of their own. The row is kept even when building its database
    fails, so that it can be tried again rather than entered again."""
    name, slug, phone = clean_name(name), clean_slug(slug), _phone(phone)
    with platform_scope() as db:
        free_slug(db, slug)
        days = int(periods.setting(db, "trial_days")) if trial_days is None else trial_days
        if not 1 <= days <= 730:
            raise ValidationError(T.BAD_DAYS)
        account = Account(
            name=name, phone=phone, note=(note or "").strip()[:2000] or None,
            self_made=self_made,
        )
        row = WorkspaceRow(account=account, slug=slug)
        db.add_all([account, row])
        db.flush()
        leads.attach(db, account, lead_id)
        _give(db, account, PeriodKind.TRIAL, T.TRIAL_TITLE, days)
        log(db, account.id, actor, T.E_CREATED.format(days=days))
        workspace_id = row.id
    try:
        provision.build(workspace_id)
    except Exception:  # logged and kept on the row, where the owner sees it
        logger.warning("workspace %s waits to be built again", workspace_id)
    return workspace_id


def _give(
    db: Session, account: Account, kind: PeriodKind, title: str, days: int,
    athletes: int | None = None, payment_id: int | None = None,
) -> Period:
    held = list(db.scalars(select(Period).where(Period.account_id == account.id)))
    start, end = periods.next_span(held, days, clock.today())
    row = Period(
        account_id=account.id, kind=kind, title=title, starts_on=start, ends_on=end,
        athletes=athletes, payment_id=payment_id,
    )
    db.add(row)
    account.warned = None
    return row


def give(workspace_id: int, days: int, reason: str, actor: str) -> None:
    """Days without a payment, with what the coach has now; the reason is kept."""
    if not 1 <= days <= 730:
        raise ValidationError(T.BAD_DAYS)
    reason = _reason(reason)
    with platform_scope() as db:
        account = get(db, workspace_id).account
        now = periods.current(account.periods, clock.today())
        _give(db, account, PeriodKind.GIFT, T.GIFT_TITLE, days, now.athletes if now else None)
        log(db, account.id, actor, T.E_GIFT.format(days=days, reason=reason))
    registry.forget()


def _reason(raw: str) -> str:
    reason = " ".join((raw or "").split())[:300]
    if len(reason) < 3:
        raise ValidationError(T.NEED_REASON)
    return reason


def edit(
    workspace_id: int, name: str, slug: str, phone: str | None, note: str | None, actor: str
) -> None:
    name, slug, phone = clean_name(name), clean_slug(slug), _phone(phone)
    with platform_scope() as db:
        row = get(db, workspace_id)
        free_slug(db, slug, except_id=row.id)
        if row.slug != slug:
            log(db, row.account_id, actor, T.E_SLUG.format(old=row.slug, new=slug))
            row.slug = slug
        account, note = row.account, (note or "").strip()[:2000] or None
        if (account.name, account.phone, account.note) != (name, phone, note):
            account.name, account.phone, account.note = name, phone, note
            log(db, row.account_id, actor, T.E_EDITED)
    registry.forget()


def suspend(workspace_id: int, reason: str, actor: str) -> None:
    reason = _reason(reason)
    with platform_scope() as db:
        row = get(db, workspace_id)
        if row.state == WorkspaceState.BUILDING:
            raise ConflictError(T.NOT_READY)
        row.state, row.problem = WorkspaceState.SUSPENDED, reason
        log(db, row.account_id, actor, T.E_SUSPENDED.format(reason=reason))
    registry.forget()


def resume(workspace_id: int, actor: str) -> None:
    with platform_scope() as db:
        row = get(db, workspace_id)
        if row.state == WorkspaceState.SUSPENDED:
            row.state, row.problem = WorkspaceState.READY, None
            log(db, row.account_id, actor, T.E_RESUMED)
    registry.forget()


# --- the way in ---


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def invite(workspace_id: int, actor: str) -> str:
    """A link for the coach to pick a username and password, for the first time or because they
    forgot. Shown once; an earlier one stops working. The part after # never reaches a log."""
    token = secrets.token_urlsafe(32)
    with platform_scope() as db:
        row = get(db, workspace_id)
        if row.state == WorkspaceState.BUILDING:
            raise ConflictError(T.NOT_READY)
        db.execute(delete(Invite).where(
            Invite.workspace_id == row.id, Invite.used_at.is_(None)
        ))
        db.add(Invite(
            workspace_id=row.id, token_hash=_hash(token),
            expires_at=utcnow() + timedelta(days=INVITE_DAYS),
        ))
        log(db, row.account_id, actor, T.E_INVITE)
    registry.forget()
    return f"{registry.get(workspace_id).settings.app_base_url}/welcome#{token}"


def _open_invite(db: Session, token: str) -> Invite:
    """Only in the panel it was made for."""
    row = db.scalar(select(Invite).where(Invite.token_hash == _hash(token)))
    if (
        row is None or row.used_at is not None or row.expires_at < utcnow()
        or row.workspace_id != tenancy.current().id
    ):
        raise NotFoundError(T.BAD_INVITE)
    return row


def invited_name(token: str) -> str:
    with platform_scope() as db:
        row = _open_invite(db, token)
        return get(db, row.workspace_id).account.name


def accept(db: Session, token: str, username: str, password: str) -> Person:
    """The coach's own account in their own panel (`db`), signed out everywhere else."""
    with platform_scope() as books:
        row = _open_invite(books, token)
        account = get(books, row.workspace_id).account
        coach = db.scalar(select(Person).where(Person.role == Role.COACH).order_by(Person.id))
        if coach is None:
            coach = persons.create(
                db, name=account.name, role=Role.COACH, student_type=StudentType.IN_PERSON
            )
        web_accounts.set_credentials(db, coach.id, username, password)
        # Last, and only once: of two that arrive together one gets nothing.
        used = books.execute(
            update(Invite).where(Invite.id == row.id, Invite.used_at.is_(None))
            .values(used_at=utcnow())
        ).rowcount
        if used != 1:
            raise NotFoundError(T.BAD_INVITE)
        log(books, account.id, account.name, T.E_JOINED)
    db.execute(delete(WebSession).where(WebSession.person_id == coach.id))
    db.commit()
    return coach


def usage(workspace_id: int) -> int | None:
    """Athletes with a running course; None when their database cannot be read just now."""
    from app.services import capacity

    workspace = registry.get(workspace_id)
    if workspace is None:
        return None
    try:
        with tenancy.use(workspace), session_scope() as db:
            return capacity.used(db)
    except Exception:
        logger.exception("reading workspace %s failed", workspace_id)
        return None
