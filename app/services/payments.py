"""Payment recording — history is IMMUTABLE.

There is deliberately no update or delete. Corrections are recorded as new
payments with negative amounts.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.copy import finance_texts as F
from app.core.exceptions import ValidationError
from app.core.jalali import format_jalali
from app.models import Course, Payment, PaymentKind
from app.services import courses as courses_service
from app.services import notifications
from app.services import persons as persons_service

MAX_AMOUNT = 10**12  # toman; more than this is a typing mistake

_KIND_LABELS = {
    PaymentKind.TUITION: "شهریه",
    PaymentKind.GYM_FEE: "ورودی باشگاه",
    PaymentKind.OTHER: "سایر",
}


def kind_label(kind: PaymentKind) -> str:
    return _KIND_LABELS[kind]


def list_payments(
    db: Session, person_id: int | None = None, course_id: int | None = None,
    start: date | None = None, end: date | None = None, limit: int | None = None,
) -> list[Payment]:
    stmt = select(Payment).order_by(Payment.paid_at.desc(), Payment.id.desc())
    if person_id is not None:
        stmt = stmt.where(Payment.person_id == person_id)
    if course_id is not None:
        stmt = stmt.where(Payment.course_id == course_id)
    if start is not None:
        stmt = stmt.where(Payment.paid_at >= start)
    if end is not None:
        stmt = stmt.where(Payment.paid_at <= end)
    if limit is not None:
        stmt = stmt.limit(limit)
    return list(db.scalars(stmt))


def check_amount(amount: int) -> None:
    if amount == 0:
        raise ValidationError("مبلغ پرداخت نمی‌تواند صفر باشد")
    if abs(amount) > MAX_AMOUNT:
        raise ValidationError(F.AMOUNT_TOO_LARGE)


def twin(
    db: Session, person_id: int, amount: int, kind: PaymentKind, paid_at: date,
    course_id: int | None,
) -> Payment | None:
    """The very same payment, written down within the last hour."""
    return db.scalar(
        select(Payment).where(
            Payment.person_id == person_id, Payment.amount == amount, Payment.kind == kind,
            Payment.paid_at == paid_at, Payment.course_id.is_not_distinct_from(course_id),
            Payment.created_at > datetime.now(UTC) - timedelta(hours=1),
        ).limit(1)
    )


def total_paid(db: Session, course_id: int) -> int:
    return (
        db.scalar(
            select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.course_id == course_id
            )
        )
        or 0
    )


def total_paid_person(db: Session, person_id: int) -> int:
    return (
        db.scalar(
            select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.person_id == person_id
            )
        )
        or 0
    )


def outstanding_courses(db: Session) -> list[tuple[Course, int]]:
    """Every course still owed money, largest debt first — the to-collect list."""
    owing = []
    for course in db.scalars(select(Course)):
        outstanding = course_balance(db, course)["outstanding"]
        if outstanding > 0:
            owing.append((course, outstanding))
    owing.sort(key=lambda row: row[1], reverse=True)
    return owing


def course_balance(db: Session, course: Course) -> dict:
    """Financial summary for a course: total due, paid, and outstanding."""
    total_due = (course.tuition or 0) + (course.gym_fee or 0)
    paid = total_paid(db, course.id)
    return {
        "tuition": course.tuition or 0,
        "gym_fee": course.gym_fee or 0,
        "total_due": total_due,
        "paid": paid,
        "outstanding": max(total_due - paid, 0),
    }


def record(
    db: Session,
    person_id: int,
    amount: int,
    kind: PaymentKind,
    paid_at: date,
    course_id: int | None = None,
    method: str | None = None,
    note: str | None = None,
    created_by: str | None = None,
    notify: bool = True,
    commit: bool = True,
) -> Payment:
    """Without `commit` it is only flushed, for a caller that stores more with it; that
    caller tells the student itself."""
    person = persons_service.get(db, person_id)
    check_amount(amount)
    if course_id is not None:
        course = courses_service.get(db, course_id)
        if course.client_id != person.id:
            raise ValidationError("این دوره متعلق به این شخص نیست")

    payment = Payment(
        person_id=person_id,
        course_id=course_id,
        amount=amount,
        kind=kind,
        method=method,
        paid_at=paid_at,
        note=note,
        created_by=created_by,
    )
    db.add(payment)
    if not commit:
        db.flush()
        return payment
    db.commit()
    db.refresh(payment)

    if notify and amount > 0:
        notifications.notify_person(
            db,
            person,
            "پرداختت با سپاس ثبت شد ✅\n"
            f"مبلغ: {amount:,} تومان\n"
            f"بابت: {kind_label(kind)}\n"
            f"تاریخ: {format_jalali(paid_at)}",
        )
    return payment
