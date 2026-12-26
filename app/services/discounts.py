"""Discount codes and invites.

A price is always worked out here, from the stored product: never from what a client sends.
A code is used by an order that is alive (waiting, sent, refused or approved); cancelling the
order gives the use back. Nobody uses the same code twice.
"""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.copy import growth_texts as G
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.jalali import format_jalali
from app.models import (
    Course,
    DiscountCode,
    OrderStatus,
    Payment,
    Person,
    Product,
    Role,
    SiteRegistration,
)
from app.models.setting import KEY_REFERRAL_FRIEND, KEY_REFERRAL_ON, KEY_REFERRAL_REWARD
from app.services import catalog, notifications
from app.services import crm as crm_service
from app.services import settings as settings_service

MAX_PERCENT = 90  # an order always costs something: a free one is a gift, not a sale
REWARD_DAYS = 180
_ALIVE = (OrderStatus.PENDING, OrderStatus.RECEIPT_SENT, OrderStatus.REJECTED,
          OrderStatus.APPROVED)
_CODE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{2,39}$")
_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # nothing that reads like something else
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


@dataclass(frozen=True)
class Quote:
    price: int
    discount: int
    code: DiscountCode

    @property
    def total(self) -> int:
        return self.price - self.discount


@dataclass(frozen=True)
class Usage:
    uses: int  # alive orders
    paid: int  # approved ones
    revenue: int
    discount: int  # given on the approved ones


def clean(raw: str | None) -> str:
    return "".join((raw or "").translate(_DIGITS).split()).upper()


def _off(price: int, percent: int | None, amount: int | None) -> int:
    return min(price * (percent or 0) // 100 + (amount or 0), price * MAX_PERCENT // 100)


def percent_of(db: Session, row: DiscountCode) -> int | None:
    """An invite code follows the setting, so changing it changes every student's code."""
    if row.referrer_id is None:
        return row.percent
    return min(settings_service.get_int(db, KEY_REFERRAL_FRIEND, 10), MAX_PERCENT)


# --- using a code ---


def is_new(db: Session, person_id: int) -> bool:
    """Has bought nothing yet: no course, no payment, no approved order."""
    return not any(
        db.scalar(query.limit(1)) for query in (
            select(Course.id).where(Course.client_id == person_id),
            select(Payment.id).where(Payment.person_id == person_id),
            select(SiteRegistration.id).where(
                SiteRegistration.person_id == person_id,
                SiteRegistration.order_status == OrderStatus.APPROVED,
            ),
        )
    )


def _uses(db: Session, code_id: int, person_id: int | None = None) -> int:
    query = select(func.count()).select_from(SiteRegistration).where(
        SiteRegistration.code_id == code_id, SiteRegistration.order_status.in_(_ALIVE)
    )
    if person_id is not None:
        query = query.where(SiteRegistration.person_id == person_id)
    return db.scalar(query) or 0


def quote(
    db: Session, person: Person, product: Product, raw: str, lock: bool = False
) -> Quote:
    """What this person pays for this product with this code, or why they cannot use it.

    `lock` is for ordering: two people cannot both take the last use (SQLite ignores it).
    """
    query = select(DiscountCode).where(DiscountCode.code == clean(raw))
    row = db.scalar(query.with_for_update() if lock else query)
    if row is None or not row.active or row.person_id not in (None, person.id):
        raise NotFoundError(G.CODE_NOT_FOUND)
    if row.referrer_id is not None:
        if not referral_on(db):
            raise NotFoundError(G.CODE_NOT_FOUND)
        if row.referrer_id == person.id:
            raise ConflictError(G.CODE_OWN)
    if row.expires_on is not None and row.expires_on < clock.today():
        raise ConflictError(G.CODE_EXPIRED)
    if row.product_id not in (None, product.id):
        raise ConflictError(G.CODE_OTHER_PRODUCT.format(title=row.product.title))
    if _uses(db, row.id, person.id):
        raise ConflictError(G.CODE_USED)
    if (row.new_only or row.referrer_id is not None) and not is_new(db, person.id):
        raise ConflictError(G.CODE_NEW_ONLY)
    if row.max_uses is not None and _uses(db, row.id) >= row.max_uses:
        raise ConflictError(G.CODE_USED_UP)
    return Quote(product.price, _off(product.price, percent_of(db, row), row.amount), row)


# --- the coach's codes ---


def get(db: Session, code_id: int) -> DiscountCode:
    row = db.get(DiscountCode, code_id)
    if row is None:
        raise NotFoundError(G.CODE_NOT_FOUND)
    return row


def codes(db: Session) -> list[DiscountCode]:
    """The coach's own, newest first; invites and rewards are made by themselves."""
    return list(db.scalars(
        select(DiscountCode)
        .where(DiscountCode.referrer_id.is_(None), DiscountCode.person_id.is_(None))
        .order_by(DiscountCode.active.desc(), DiscountCode.id.desc())
    ))


def usage(db: Session) -> dict[int, Usage]:
    """By code id; a code nobody used is absent."""
    rows: dict[int, list[int]] = {}
    for code_id, status, amount, off in db.execute(
        select(SiteRegistration.code_id, SiteRegistration.order_status, SiteRegistration.amount,
               SiteRegistration.discount)
        .where(SiteRegistration.code_id.is_not(None), SiteRegistration.order_status.in_(_ALIVE))
    ):
        found = rows.setdefault(code_id, [0, 0, 0, 0])
        found[0] += 1
        if status == OrderStatus.APPROVED:
            found[1] += 1
            found[2] += amount or 0
            found[3] += off
    return {code_id: Usage(*found) for code_id, found in rows.items()}


def save(
    db: Session, code_id: int | None, code: str, *, title: str | None = None,
    percent: int | None = None, amount: int | None = None, product_id: int | None = None,
    expires_on: date | None = None, max_uses: int | None = None, new_only: bool = False,
    active: bool = True, by: str | None = None,
) -> DiscountCode:
    """Orders made with it before keep the price they were made with."""
    code = clean(code)
    if not _CODE.match(code):
        raise ValidationError(G.CODE_FORMAT)
    if (percent is None) == (amount is None):
        raise ValidationError(G.CODE_ONE_KIND)
    if percent is not None and not 1 <= percent <= MAX_PERCENT:
        raise ValidationError(G.CODE_PERCENT)
    if amount is not None and amount <= 0:
        raise ValidationError(G.CODE_AMOUNT)
    if max_uses is not None and max_uses < 1:
        raise ValidationError(G.CODE_MAX_USES)
    if product_id is not None:
        catalog.get_product(db, product_id)
    row = get(db, code_id) if code_id else DiscountCode(created_by=by)
    if row.referrer_id or row.person_id:
        raise ConflictError(G.CODE_AUTOMATIC)
    same = db.scalar(select(DiscountCode).where(DiscountCode.code == code))
    if same is not None and same.id != code_id:
        raise ConflictError(G.CODE_TAKEN)
    row.code, row.title = code, (title or "").strip()[:150] or None
    row.percent, row.amount, row.product_id = percent, amount, product_id
    row.expires_on, row.max_uses = expires_on, max_uses
    row.new_only, row.active = new_only, active
    db.add(row)
    db.commit()
    return row


def delete(db: Session, code_id: int) -> None:
    row = get(db, code_id)
    if row.referrer_id or row.person_id:
        raise ConflictError(G.CODE_AUTOMATIC)
    if row.orders or row.campaigns:
        raise ConflictError(G.CODE_KEPT)
    db.delete(row)
    db.commit()


# --- inviting friends ---


def referral_on(db: Session) -> bool:
    return settings_service.get_bool(db, KEY_REFERRAL_ON)


def _new_code(db: Session, prefix: str, **fields) -> DiscountCode:
    """Flushed, not committed."""
    while True:
        code = prefix + "".join(secrets.choice(_LETTERS) for _ in range(6))
        if db.scalar(select(DiscountCode.id).where(DiscountCode.code == code)) is None:
            break
    row = DiscountCode(code=code, **fields)
    db.add(row)
    db.flush()
    return row


def invite_code(db: Session, person: Person) -> DiscountCode:
    """The student's own code, made the first time it is asked for."""
    if person.role != Role.CLIENT or not referral_on(db):
        raise NotFoundError(G.REFERRAL_OFF)
    row = db.scalar(
        select(DiscountCode).where(DiscountCode.referrer_id == person.id)
        .order_by(DiscountCode.id).limit(1)
    )
    if row is None:
        row = _new_code(db, "D", referrer_id=person.id)
        db.commit()
    return row


def invited(db: Session, person_id: int) -> list[SiteRegistration]:
    """The alive orders friends made with this student's codes."""
    return list(db.scalars(
        select(SiteRegistration)
        .join(DiscountCode, DiscountCode.id == SiteRegistration.code_id)
        .where(DiscountCode.referrer_id == person_id, SiteRegistration.order_status.in_(_ALIVE))
        .order_by(SiteRegistration.id.desc())
    ))


def rewards(db: Session, person_id: int) -> list[tuple[DiscountCode, bool]]:
    """The student's own codes with whether each can still be used."""
    today = clock.today()
    return [
        (row, row.active and not _uses(db, row.id)
         and (row.expires_on is None or row.expires_on >= today))
        for row in db.scalars(
            select(DiscountCode).where(DiscountCode.person_id == person_id)
            .order_by(DiscountCode.id.desc())
        )
    ]


def order_link(code: str | None = None) -> str | None:
    """Sign up or in, then the order form with the code already in it."""
    base = get_settings().app_base_url.rstrip("/")
    if not base:
        return None
    return f"{base}/login?order=true" + (f"&code={code}" if code else "")


def reward_referrer(db: Session, order: SiteRegistration) -> DiscountCode | None:
    """A friend's order was paid: whoever invited them gets a one-time code. Once per order."""
    invite = order.code
    if invite is None or invite.referrer is None:
        return None
    percent = min(settings_service.get_int(db, KEY_REFERRAL_REWARD, 10), MAX_PERCENT)
    if percent <= 0 or not referral_on(db):
        return None
    referrer, friend = invite.referrer, order.name
    until = clock.today() + timedelta(days=REWARD_DAYS)
    try:
        row = _new_code(
            db, "J", person_id=referrer.id, percent=percent, max_uses=1, expires_on=until,
            title=G.REWARD_TITLE.format(name=friend)[:150], reward_for=order.source_key,
        )
        db.commit()
    except IntegrityError:  # given already
        db.rollback()
        return None
    crm_service.add_note(
        db, referrer.id, G.REWARD_NOTE.format(friend=friend, code=row.code, percent=percent),
        created_by="referral",
    )
    notifications.notify_person(db, referrer, G.REWARD_TOLD.format(
        friend=friend, percent=percent, code=row.code, until=format_jalali(until)
    ))
    return row
