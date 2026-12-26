"""Paying at the bank, beside the coach's card.

The amount is always worked out here. A payer who comes back is only a hint to ask the gateway;
its answer moves a row STARTED → VERIFIED, and booking moves it VERIFIED → PAID. Both steps can be
repeated: the worker finishes what a closed browser or a crash left behind (`follow_up`), and the
`Payment` carries `created_by="online:<id>"`, so one row never becomes two payments.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.copy import gateway_texts as T
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import (
    ConflictError,
    NotFoundError,
    UnavailableError,
    ValidationError,
)
from app.core.secret_box import open_sealed, seal
from app.models import (
    Course,
    OnlineFor,
    OnlinePayment,
    OnlineStatus,
    OrderStatus,
    Payment,
    PaymentKind,
    PaymentReceipt,
    Person,
    ReceiptStatus,
    SiteRegistration,
)
from app.models.setting import (
    KEY_GATEWAY,
    KEY_GATEWAY_CODE,
    KEY_GATEWAY_ON,
    KEY_GYM_NAME,
)
from app.services import courses as courses_service
from app.services import gateways, notifications, receipts
from app.services import payments as payments_service
from app.services import settings as settings_service
from app.services import site_registrations as site_service

logger = logging.getLogger(__name__)

_SECRET = "gateway"
_ASK_AFTER = timedelta(minutes=3)  # the payer may still be typing at the bank
_GIVE_UP = timedelta(minutes=45)  # a bank page lives far shorter
_UNCLEAR = timedelta(days=1)
_OPEN = (OnlineStatus.STARTED, OnlineStatus.FAILED, OnlineStatus.UNKNOWN)
_PAYABLE = (OrderStatus.PENDING, OrderStatus.REJECTED)


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


# --- the coach's gateway ---


def _code(db: Session) -> str:
    return open_sealed(settings_service.get_value(db, KEY_GATEWAY_CODE), _SECRET)


def config(db: Session) -> gateways.Config | None:
    provider, code = settings_service.get_value(db, KEY_GATEWAY), _code(db)
    return gateways.Config(provider, code) if provider in gateways.PROVIDERS and code else None


def code_end(db: Session) -> str:
    """The last four letters: enough to know which code it is."""
    return _code(db)[-4:]


def has_address() -> bool:
    return get_settings().app_base_url.startswith("https://")


def is_on(db: Session) -> bool:
    return (
        settings_service.get_bool(db, KEY_GATEWAY_ON) and has_address() and config(db) is not None
    )


def _return_url(token: str) -> str:
    return f"{get_settings().app_base_url.rstrip('/')}/api/pay/{token}/return"


def connect(db: Session, provider: str, code: str) -> None:
    """Keep the code once the gateway itself has accepted it: a payment is opened and left there,
    so no money moves. Saved switched off, unless the same gateway was on already."""
    if not has_address():
        raise ConflictError(T.NEEDS_ADDRESS)
    if not code.strip() and settings_service.get_value(db, KEY_GATEWAY) == provider:
        code = _code(db)
    code = gateways.check_merchant(provider, code)
    gateways.start(gateways.Config(provider, code), 10_000, _return_url("check"), "GymCore")
    if settings_service.get_value(db, KEY_GATEWAY) != provider:
        settings_service.set_value(db, KEY_GATEWAY_ON, "0")
    settings_service.set_value(db, KEY_GATEWAY, provider)
    settings_service.set_value(db, KEY_GATEWAY_CODE, seal(code, _SECRET))


def switch(db: Session, on: bool) -> None:
    if on and config(db) is None:
        raise ConflictError(T.NEEDS_CODE)
    if on and not has_address():
        raise ConflictError(T.NEEDS_ADDRESS)
    settings_service.set_value(db, KEY_GATEWAY_ON, "1" if on else "0")


def disconnect(db: Session) -> None:
    """Payments on their way are asked about once more first; after this nobody can ask."""
    follow_up(db, _now() + _ASK_AFTER)
    for key in (KEY_GATEWAY_ON, KEY_GATEWAY, KEY_GATEWAY_CODE):
        settings_service.set_value(db, key, "0" if key == KEY_GATEWAY_ON else "")


# --- starting ---


def _what_for(
    db: Session, person: Person, purpose: OnlineFor, target_id: int
) -> tuple[int, str]:
    """(amount, title), or why this cannot be paid."""
    if purpose == OnlineFor.ORDER:
        order = db.get(SiteRegistration, target_id)
        if order is None or order.person_id != person.id or not order.confirmed:
            raise NotFoundError(T.NOT_YOURS)
        if order.order_status == OrderStatus.RECEIPT_SENT:
            raise ConflictError(T.RECEIPT_WAITING)
        if order.order_status not in _PAYABLE or not order.amount:
            raise ConflictError(T.ALREADY_PAID)
        return order.amount, order.product or "—"
    course = db.get(Course, target_id)
    if course is None or course.client_id != person.id:
        raise NotFoundError(T.NOT_YOURS)
    for_next = purpose == OnlineFor.NEXT
    if db.scalar(select(PaymentReceipt.id).where(
        PaymentReceipt.course_id == course.id, PaymentReceipt.for_next.is_(for_next),
        PaymentReceipt.status == ReceiptStatus.WAITING,
    ).limit(1)):
        raise ConflictError(T.RECEIPT_WAITING)
    if for_next:
        if course.next_tuition is None or course not in receipts.renewable(db, person.id):
            raise ConflictError(T.ALREADY_PAID)
        return sum(courses_service.next_fees(course)), receipts.next_title(course)
    left = payments_service.course_balance(db, course)["outstanding"]
    if not left:
        raise ConflictError(T.ALREADY_PAID)
    return left, course.class_type.title


def _same_target(purpose: OnlineFor, target_id: int):
    column = OnlinePayment.order_id if purpose == OnlineFor.ORDER else OnlinePayment.course_id
    return OnlinePayment.purpose == purpose, column == target_id


def begin(db: Session, person: Person, purpose: OnlineFor, target_id: int) -> str:
    """The bank's address to send this person to."""
    found = config(db)
    if not is_on(db) or found is None:
        raise ConflictError(T.OFF)
    _what_for(db, person, purpose, target_id)  # theirs, before anything of it is touched
    # They may have paid a minute ago and lost the way back: ask before taking it twice.
    for row in db.scalars(select(OnlinePayment).where(
        *_same_target(purpose, target_id), OnlinePayment.person_id == person.id,
        OnlinePayment.status.in_((OnlineStatus.STARTED, OnlineStatus.VERIFIED)),
    )).all():
        if settle(db, row).status in (OnlineStatus.PAID, OnlineStatus.VERIFIED):
            raise ConflictError(T.ALREADY_PAID)
    amount, title = _what_for(db, person, purpose, target_id)
    row = OnlinePayment(
        person_id=person.id, purpose=purpose, title=title[:300], amount=amount,
        gateway=found.provider, status=OnlineStatus.STARTED,
        order_id=target_id if purpose == OnlineFor.ORDER else None,
        course_id=None if purpose == OnlineFor.ORDER else target_id,
    )
    db.add(row)
    db.commit()
    try:
        started = gateways.start(
            found, amount, _return_url(row.token),
            T.ABOUT.format(gym=settings_service.get_value(db, KEY_GYM_NAME), title=title),
            person.phone,
        )
    except (UnavailableError, ValidationError):
        row.status = OnlineStatus.FAILED
        db.commit()
        raise
    row.authority = started.authority
    db.commit()
    return started.url


# --- finishing ---


def by_token(db: Session, token: str) -> OnlinePayment:
    row = db.scalar(select(OnlinePayment).where(OnlinePayment.token == token))
    if row is None:
        raise NotFoundError(T.NOT_YOURS)
    return row


def settle(db: Session, row: OnlinePayment, back: bool = False) -> OnlinePayment:
    """Ask the gateway and book the money, as far as it goes now. Never raises for a gateway that
    does not answer or a booking that fails: the row stays where it is and is tried again.

    `back`: the payer has left the bank, so a clear «not paid» is final now.
    """
    if row.status in _OPEN and row.authority:
        found = config(db)
        if found is None or found.provider != row.gateway:
            return row
        try:
            answer = gateways.verify(found, row.authority, row.amount)
        except UnavailableError:
            return row
        if answer.paid:
            db.execute(
                update(OnlinePayment)
                .where(OnlinePayment.id == row.id, OnlinePayment.status.in_(_OPEN))
                .values(status=OnlineStatus.VERIFIED, reference=answer.reference[:64] or None,
                        card=answer.card[:32] or None, paid_at=_now())
                .execution_options(synchronize_session=False)
            )
            db.commit()
            db.refresh(row)
        elif row.status == OnlineStatus.STARTED and (
            back or _aware(row.created_at) < _now() - _GIVE_UP
        ):
            row.status = OnlineStatus.FAILED
            db.commit()
    if row.status == OnlineStatus.VERIFIED:
        try:
            _book(db, row)
        except Exception:  # the money is in the bank and marked so; the worker tries again
            db.rollback()
            logger.exception("online payment %s is verified but not booked yet", row.id)
        db.refresh(row)
    return row


def _booked(db: Session, row: OnlinePayment) -> Payment | None:
    return db.scalar(
        select(Payment).where(Payment.created_by == f"online:{row.id}")
        .order_by(Payment.id).limit(1)
    )


def _book(db: Session, row: OnlinePayment) -> None:
    by = f"online:{row.id}"
    opened = None
    warning = None
    payment = _booked(db, row)
    if payment is None and row.purpose == OnlineFor.ORDER:
        payment, warning = _book_order(db, row, by)
    # Whoever moves the row writes the payment, in the same transaction.
    moved = db.execute(
        update(OnlinePayment)
        .where(OnlinePayment.id == row.id, OnlinePayment.status == OnlineStatus.VERIFIED)
        .values(status=OnlineStatus.PAID)
        .execution_options(synchronize_session=False)
    )
    if moved.rowcount != 1:
        db.rollback()
        return
    if payment is None:
        course = row.course if row.purpose != OnlineFor.ORDER else None
        if row.purpose != OnlineFor.ORDER and course is None:
            warning = T.WHY_GONE
        elif row.purpose == OnlineFor.NEXT:
            course = opened = receipts.open_next(db, course)
        if course is not None and opened is None:
            left = payments_service.course_balance(db, course)["outstanding"]
            warning = T.WHY_EXTRA if row.amount > left else None
        payment = payments_service.record(
            db, row.person_id, row.amount, PaymentKind.TUITION if course else PaymentKind.OTHER,
            clock.local_date(row.paid_at) if row.paid_at else clock.today(),
            course_id=course.id if course else None,
            method=T.METHOD.format(name=T.NAMES[row.gateway]),
            note=f"{row.title} · {row.reference or row.authority}"[:500], created_by=by,
            commit=False,
        )
    db.execute(
        update(OnlinePayment).where(OnlinePayment.id == row.id)
        .values(payment_id=payment.id, warning=warning)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    db.refresh(row)
    _tell(db, row, opened)


def _book_order(
    db: Session, row: OnlinePayment, by: str
) -> tuple[Payment | None, str | None]:
    """The order is approved as the coach would: its course and package open at once. When it is
    not open any more the money still goes on the student's account, and the coach decides."""
    order = row.order
    if order is None:
        return None, T.WHY_CLOSED
    package = site_service.sendable_package(db, order)
    try:
        site_service.approve(
            db, order.id, row.amount, package, by, days=site_service.suggested_days(db, order),
            method=T.METHOD.format(name=T.NAMES[row.gateway]),
        )
    except (ConflictError, NotFoundError):
        found = _booked(db, row)  # by the same payment, finished a moment ago elsewhere
        return found, None if found else T.WHY_CLOSED
    return _booked(db, row), None


def _tell(db: Session, row: OnlinePayment, opened: Course | None) -> None:
    ref = row.reference or row.authority or "—"
    text = T.PAID.format(title=row.title, amount=row.amount, ref=ref)
    if opened is not None:
        text += receipts.renewed_line(opened)
    notifications.notify_person(db, row.person, text, by_sms=True)
    owner = T.OWNER_PAID.format(name=row.person.name, title=row.title, amount=row.amount, ref=ref)
    if row.warning:
        owner += T.OWNER_LOOK.format(why=row.warning)
    notifications.notify_owner(owner)


def follow_up(db: Session, now: datetime | None = None) -> int:
    """For the worker, every minute: payments whose payer never came back. Returns how many were
    booked."""
    now = now or _now()
    booked = 0
    for row in db.scalars(
        select(OnlinePayment)
        .where(OnlinePayment.status.in_((OnlineStatus.STARTED, OnlineStatus.VERIFIED)))
        .order_by(OnlinePayment.id).limit(50)
    ).all():
        age = now - _aware(row.created_at)
        if row.status == OnlineStatus.STARTED and age < _ASK_AFTER:
            continue
        if settle(db, row).status == OnlineStatus.PAID:
            booked += 1
        elif row.status == OnlineStatus.STARTED and age > _UNCLEAR:
            row.status = OnlineStatus.UNKNOWN if row.authority else OnlineStatus.FAILED
            db.commit()
            if row.status == OnlineStatus.UNKNOWN:
                notifications.notify_owner(T.OWNER_UNKNOWN.format(
                    name=row.person.name, title=row.title, amount=row.amount,
                    gateway=T.NAMES[row.gateway], authority=row.authority,
                ))
    return booked


def recent(db: Session, limit: int = 50) -> list[OnlinePayment]:
    return list(db.scalars(
        select(OnlinePayment).order_by(OnlinePayment.id.desc()).limit(limit)
    ))


def ask_again(db: Session, payment_id: int) -> OnlinePayment:
    """The coach asks the gateway about one now."""
    row = db.get(OnlinePayment, payment_id)
    if row is None:
        raise NotFoundError(T.NOT_YOURS)
    return settle(db, row)
