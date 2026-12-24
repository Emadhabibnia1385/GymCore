"""A student's payments: what is owed, the transfer they send a picture of, the coach's answer.

The student pays the coach's card outside the panel and sends the picture here. Nothing counts
as paid until the coach approves it; that writes one immutable `Payment`, and for the next
period also opens the course, in one transaction.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.copy import payment_texts as P
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.jalali import format_jalali
from app.models import (
    Course,
    CourseStatus,
    Notification,
    NotificationKind,
    PaymentKind,
    PaymentReceipt,
    Person,
    ReceiptStatus,
)
from app.models.setting import KEY_CARD_NUMBER, KEY_LOW_SESSION_THRESHOLD
from app.notifications import service as ledger
from app.services import courses as courses_service
from app.services import notifications, pictures
from app.services import payments as payments_service
from app.services import settings as settings_service

ENDING_DAYS = 7  # a term this close to its end is about to need a price
MAX_AMOUNT = 10**12


# --- what there is to pay ---


@dataclass(frozen=True)
class Debt:
    course: Course
    total: int
    paid: int
    left: int


def debts(db: Session, person_id: int) -> list[Debt]:
    found = []
    for course in courses_service.list_courses(db, client_id=person_id):
        balance = payments_service.course_balance(db, course)
        if balance["outstanding"]:
            found.append(
                Debt(course, balance["total_due"], balance["paid"], balance["outstanding"])
            )
    return found


def _newer(db: Session, course: Course) -> Course | None:
    """The course of the same class opened after this one: this one has been renewed already."""
    return db.scalar(
        select(Course).where(
            Course.client_id == course.client_id, Course.id > course.id,
            Course.class_type_id == course.class_type_id,
        ).order_by(Course.id.desc()).limit(1)
    )


def is_ending(db: Session, course: Course) -> bool:
    """Time to agree on the next period: a running course near its end."""
    if course.status != CourseStatus.ACTIVE:
        return False
    if course.is_term:
        return courses_service.days_left(course) <= ENDING_DAYS
    threshold = settings_service.get_int(db, KEY_LOW_SESSION_THRESHOLD, 2)
    return courses_service.remaining_sessions(db, course) <= threshold


def ending(db: Session) -> list[Course]:
    """Running courses near their end, those without a price for the next period first."""
    rows = [c for c in courses_service.list_courses(db, status=CourseStatus.ACTIVE)
            if is_ending(db, c)]
    return sorted(rows, key=lambda c: (c.next_tuition is not None, c.client.name))


def renewable(db: Session, person_id: int) -> list[Course]:
    """Courses whose next period the student can pay for or is waiting to hear the price of:
    any with a price; without one, those ending, or the last one when nothing runs any more."""
    rows = courses_service.list_courses(db, client_id=person_id)
    running = any(c.status == CourseStatus.ACTIVE for c in rows)
    last = max((c.id for c in rows), default=None)
    return [
        course for course in rows
        if course.status != CourseStatus.PAUSED and _newer(db, course) is None
        and (course.next_tuition is not None or is_ending(db, course)
             or (not running and course.id == last))
    ]


def card(db: Session) -> str | None:
    return settings_service.get_value(db, KEY_CARD_NUMBER) or None


# --- the receipt ---


def _folder() -> Path:
    return get_settings().upload_dir / "receipts"


def path_of(row: PaymentReceipt) -> Path:
    path = _folder() / row.file
    if not path.is_file():
        raise NotFoundError(P.FILE_MISSING)
    return path


def files(db: Session, person_id: int) -> list[Path]:
    """For when the student is deleted."""
    rows = db.scalars(select(PaymentReceipt.file).where(PaymentReceipt.person_id == person_id))
    return [_folder() / name for name in rows]


def title(row: PaymentReceipt) -> str:
    name = row.course.class_type.title if row.course else "—"
    return f"{name} · {P.NEXT_PERIOD}" if row.for_next else name


def get(db: Session, receipt_id: int) -> PaymentReceipt:
    row = db.get(PaymentReceipt, receipt_id)
    if row is None:
        raise NotFoundError(P.NOT_FOUND)
    return row


def of_person(db: Session, person_id: int) -> list[PaymentReceipt]:
    return list(db.scalars(
        select(PaymentReceipt).where(PaymentReceipt.person_id == person_id)
        .order_by(PaymentReceipt.id.desc()).limit(50)
    ))


def waiting(db: Session) -> list[PaymentReceipt]:
    """Oldest first: whoever paid first is answered first."""
    return list(db.scalars(
        select(PaymentReceipt).where(PaymentReceipt.status == ReceiptStatus.WAITING)
        .order_by(PaymentReceipt.id)
    ))


def reviewed(db: Session, limit: int = 50) -> list[PaymentReceipt]:
    """The coach's answers, newest first."""
    return list(db.scalars(
        select(PaymentReceipt).where(PaymentReceipt.status != ReceiptStatus.WAITING)
        .order_by(PaymentReceipt.reviewed_at.desc(), PaymentReceipt.id.desc()).limit(limit)
    ))


def paid_amount(row: PaymentReceipt) -> int:
    """What the coach confirmed, or what the student wrote."""
    return row.payment.amount if row.payment else row.amount


def submit(
    db: Session, person: Person, course_id: int, amount: int, content: bytes,
    for_next: bool = False,
) -> PaymentReceipt:
    course = db.get(Course, course_id)
    if course is None or course.client_id != person.id:
        raise NotFoundError(P.NOT_YOURS)
    if not 0 < amount <= MAX_AMOUNT:
        raise ValidationError(P.AMOUNT)
    if for_next:
        if course.next_tuition is None or course not in renewable(db, person.id):
            raise ConflictError(P.NO_NEXT_PRICE)
    elif not payments_service.course_balance(db, course)["outstanding"]:
        raise ConflictError(P.NOTHING_OWED)
    if db.scalar(select(PaymentReceipt.id).where(
        PaymentReceipt.course_id == course.id, PaymentReceipt.for_next.is_(for_next),
        PaymentReceipt.status == ReceiptStatus.WAITING,
    ).limit(1)):
        raise ConflictError(P.ALREADY_WAITING)
    name = f"{uuid.uuid4().hex}.webp"
    pictures.save(content, _folder() / name, 1600)
    row = PaymentReceipt(
        person_id=person.id, course_id=course.id, for_next=for_next, amount=amount, file=name
    )
    db.add(row)
    db.commit()
    notifications.notify_owner(
        P.ARRIVED.format(name=person.name, title=title(row), amount=amount)
    )
    return row


def _claim(db: Session, row: PaymentReceipt, status: ReceiptStatus, by: str, **more) -> None:
    """Moves it out of the queue once, whoever presses first; not committed."""
    moved = db.execute(
        update(PaymentReceipt)
        .where(PaymentReceipt.id == row.id, PaymentReceipt.status == ReceiptStatus.WAITING)
        .values(status=status, reviewed_by=by,
                reviewed_at=datetime.now(UTC).replace(tzinfo=None), **more)
        .execution_options(synchronize_session=False)
    )
    if moved.rowcount != 1:
        db.rollback()
        raise ConflictError(P.REVIEWED)


def _open_next(db: Session, old: Course) -> Course:
    """The period this money buys: opened now, unless the coach already did. Sessions still
    unused were paid for, so they move along."""
    newer = _newer(db, old)
    if newer is not None:
        return newer
    tuition, gym_fee = courses_service.next_fees(old)
    return courses_service.renew(
        db, old.id, sessions_total=old.sessions_total, tuition=tuition, gym_fee=gym_fee,
        start_date=clock.today(), commit=False,
    )


def approve(db: Session, receipt_id: int, amount: int, by: str) -> PaymentReceipt:
    """The money arrived: one payment on its course; one for the next period opens it."""
    row = get(db, receipt_id)
    if not 0 < amount <= MAX_AMOUNT:
        raise ValidationError(P.AMOUNT)
    label, course, opened = title(row), row.course, None
    _claim(db, row, ReceiptStatus.APPROVED, by, reject_reason=None)
    try:
        if course is not None and row.for_next:
            course = opened = _open_next(db, course)
        payment = payments_service.record(
            db, row.person_id, amount, PaymentKind.TUITION if course else PaymentKind.OTHER,
            clock.today(), course_id=course.id if course else None, method=P.METHOD,
            note=label[:500], created_by=by, commit=False,
        )
        db.execute(
            update(PaymentReceipt).where(PaymentReceipt.id == row.id)
            .values(payment_id=payment.id).execution_options(synchronize_session=False)
        )
        db.commit()
    except BaseException:
        db.rollback()
        raise
    db.refresh(row)
    text = P.APPROVED.format(title=label, amount=amount)
    if opened is not None:
        text += P.RENEWED.format(start=format_jalali(opened.start_date))
    notifications.notify_person(db, row.person, text)
    return row


def reject(db: Session, receipt_id: int, reason: str, by: str) -> PaymentReceipt:
    row = get(db, receipt_id)
    reason = (reason or "").strip()[:300]
    if not reason:
        raise ValidationError(P.REASON)
    _claim(db, row, ReceiptStatus.REJECTED, by, reject_reason=reason)
    db.commit()
    db.refresh(row)
    notifications.notify_person(
        db, row.person, P.REJECTED.format(title=title(row), amount=row.amount, reason=reason)
    )
    return row


# --- telling the student ---


def _how_to_pay(db: Session) -> str:
    number, base = card(db), get_settings().app_base_url.rstrip("/")
    text = (P.CARD.format(card=number) if number else "\n") + P.SEND_RECEIPT
    return f"{text}\n{base}/payments" if base else text


def _tell(db: Session, person: Person, text: str, key: str | None, by: str) -> bool:
    """Through the ledger, so it is retried and never sent twice. False when `key` was used."""
    sent = ledger.queue(
        db, person.id, NotificationKind.PAYMENT_REMINDER, text, idempotency_key=key, created_by=by
    )
    if sent is not None:
        ledger.deliver(db, sent)
    return sent is not None


def remind_debt(db: Session, course_id: int, by: str) -> None:
    """At most once a day for a course."""
    course = courses_service.get(db, course_id)
    left = payments_service.course_balance(db, course)["outstanding"]
    if not left:
        raise ConflictError(P.NOTHING_OWED)
    if not notifications.person_targets(course.client):
        raise ConflictError(P.NO_BOT)
    text = P.OWES.format(name=course.client.name, title=course.class_type.title, amount=left)
    key = f"debt:{course.id}:{clock.today().isoformat()}"
    if not _tell(db, course.client, text + _how_to_pay(db), key, by):
        raise ConflictError(P.TOLD_TODAY)


def last_reminded(db: Session, course_id: int) -> datetime | None:
    return db.scalar(
        select(func.max(Notification.created_at))
        .where(Notification.idempotency_key.like(f"debt:{course_id}:%"))
    )


def _next_price_text(db: Session, course: Course) -> str:
    text = P.NEXT_PRICE.format(
        name=course.client.name, title=course.class_type.title,
        amount=sum(courses_service.next_fees(course)),
    )
    if course.end_date and course.status == CourseStatus.ACTIVE:
        text += P.ENDS_ON.format(date=format_jalali(course.end_date))
    return text + _how_to_pay(db)


def set_next_price(
    db: Session, course_id: int, tuition: int | None, gym_fee: int, tell: bool, by: str
) -> bool | None:
    """Agree on the next period's price. True: the student was told; False: they can't be
    reached; None: nobody asked to tell them."""
    course = courses_service.set_next_fees(db, course_id, tuition, gym_fee)
    if not tell or tuition is None:
        return None
    if not notifications.person_targets(course.client):
        return False
    text = _next_price_text(db, course)
    # Told near the end: the automatic reminder has nothing to add.
    key = _next_key(course) if is_ending(db, course) else None
    if not _tell(db, course.client, text, key, by):
        _tell(db, course.client, text, None, by)  # the coach asked for it again
    return True


def _next_key(course: Course) -> str:
    return f"next:{course.id}:{sum(courses_service.next_fees(course))}"


def remind_ending(db: Session) -> int:
    """Once for each ending course that has a price for its next period: the price again."""
    queued = 0
    for course in ending(db):
        if course.next_tuition is None:
            continue
        queued += ledger.queue(
            db, course.client_id, NotificationKind.PAYMENT_REMINDER, _next_price_text(db, course),
            idempotency_key=_next_key(course),
        ) is not None
    return queued
