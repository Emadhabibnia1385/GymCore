"""Payments on the web: the student sees what is owed and sends a receipt; the coach checks
the transfers that arrived, agrees on the next period's price and reminds who still owes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.copy import payment_texts as P
from app.copy import site_texts as S
from app.core import clock
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import Course, OrderStatus, PaymentReceipt, Person, WebSession
from app.services import courses as courses_service
from app.services import online_payments, pictures
from app.services import payments as payments_service
from app.services import receipts as receipts_service
from app.services import site_registrations as site_service

admin = APIRouter(prefix="/api/admin", tags=["payments"], dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me", tags=["payments"])


def _by(session: WebSession) -> str:
    return str(session.telegram_user_id or f"web:{session.person_id}")


def _day(moment) -> str:
    return format_jalali(clock.local_date(moment))


# --- the student ---


class DebtView(BaseModel):
    course_id: int
    title: str
    start: str
    total: int
    paid: int
    left: int


class NextView(BaseModel):
    course_id: int
    title: str
    amount: int | None  # None: the coach has not named it yet
    ends: str | None


class ReceiptView(BaseModel):
    id: int
    course_id: int | None
    for_next: bool
    title: str
    amount: int
    date: str
    status: str
    status_label: str
    reject_reason: str | None


class PaidView(BaseModel):
    id: int
    title: str
    amount: int
    date: str


class MyPayments(BaseModel):
    card: str | None
    online: bool  # can be paid at the bank
    debts: list[DebtView]
    next: list[NextView]
    receipts: list[ReceiptView]
    paid: list[PaidView]


def _receipt_view(row: PaymentReceipt) -> ReceiptView:
    return ReceiptView(
        id=row.id, course_id=row.course_id, for_next=row.for_next,
        title=receipts_service.title(row), amount=receipts_service.paid_amount(row),
        date=_day(row.created_at), status=row.status.value, status_label=P.STATUS[row.status.value],
        reject_reason=row.reject_reason,
    )


@student.get("/payments", response_model=MyPayments, operation_id="me_payments")
def my_payments(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> MyPayments:
    return MyPayments(
        card=receipts_service.card(db), online=online_payments.is_on(db),
        debts=[DebtView(
            course_id=d.course.id, title=d.course.class_type.title,
            start=format_jalali(d.course.start_date), total=d.total, paid=d.paid, left=d.left,
        ) for d in receipts_service.debts(db, person.id)],
        next=[NextView(
            course_id=c.id, title=c.class_type.title,
            amount=None if c.next_tuition is None else sum(courses_service.next_fees(c)),
            ends=format_jalali(c.end_date) if c.end_date else None,
        ) for c in receipts_service.renewable(db, person.id)],
        receipts=[_receipt_view(r) for r in receipts_service.of_person(db, person.id)],
        paid=[PaidView(
            id=p.id, title=p.course.class_type.title if p.course else (p.note or "—"),
            amount=p.amount, date=format_jalali(p.paid_at),
        ) for p in payments_service.list_payments(db, person_id=person.id)[:50]],
    )


@student.post("/payments/receipts", response_model=MyPayments, operation_id="me_payment_receipt")
def send_receipt(
    course_id: int = Form(), amount: int = Form(), for_next: bool = Form(default=False),
    file: UploadFile = File(), person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> MyPayments:
    content = file.file.read(pictures.MAX_BYTES + 1)
    receipts_service.submit(db, person, course_id, amount, content, for_next)
    return my_payments(person, db)


# --- the coach: transfers to check ---


class DepositRow(BaseModel):
    """One transfer waiting: for a course, or for an order from the site or the panel."""

    kind: str  # course | order
    id: int
    person_id: int | None
    name: str
    title: str
    amount: int
    date: str
    for_next: bool = False
    # What the course says is owed, to compare with what the student wrote.
    expected: int | None = None


class ApproveIn(BaseModel):
    amount: int = Field(gt=0, le=10**12)


class RejectIn(BaseModel):
    reason: str = Field(max_length=300)


class NextPriceIn(BaseModel):
    tuition: int | None = Field(ge=0, le=10**12)
    gym_fee: int = Field(default=0, ge=0, le=10**12)
    tell: bool = True


class Saved(BaseModel):
    ok: bool = True
    message: str


def _expected(db: Session, row: PaymentReceipt) -> int | None:
    if row.course is None:
        return None
    if row.for_next:
        return sum(courses_service.next_fees(row.course))
    return payments_service.course_balance(db, row.course)["outstanding"]


@admin.get("/deposits", response_model=list[DepositRow], operation_id="deposits_waiting")
def deposits(db: Session = Depends(get_db)) -> list[DepositRow]:
    rows = [(r.created_at, DepositRow(
        kind="course", id=r.id, person_id=r.person_id, name=r.person.name,
        title=receipts_service.title(r), amount=r.amount, date=_day(r.created_at),
        for_next=r.for_next, expected=_expected(db, r),
    )) for r in receipts_service.waiting(db)]
    rows += [(o.created_at, DepositRow(
        kind="order", id=o.id, person_id=o.person_id, name=o.name,
        title=o.product or S.PANEL_FORM, amount=o.amount or 0, date=_day(o.created_at),
        expected=o.amount,
    )) for o in site_service.list_rows(db, waiting=True)
        if o.order_status == OrderStatus.RECEIPT_SENT]
    return [row for _, row in sorted(rows, key=lambda pair: pair[0].replace(tzinfo=None))]


class ReviewedRow(ReceiptView):
    person_id: int
    name: str
    reviewed: str | None


@admin.get(
    "/deposits/reviewed", response_model=list[ReviewedRow], operation_id="deposits_reviewed"
)
def reviewed(db: Session = Depends(get_db)) -> list[ReviewedRow]:
    return [ReviewedRow(
        **_receipt_view(r).model_dump(), person_id=r.person_id, name=r.person.name,
        reviewed=_day(r.reviewed_at) if r.reviewed_at else None,
    ) for r in receipts_service.reviewed(db)]


@admin.get("/deposits/{receipt_id}/receipt", operation_id="deposit_receipt")
def deposit_picture(receipt_id: int, db: Session = Depends(get_db)) -> FileResponse:
    return FileResponse(
        receipts_service.path_of(receipts_service.get(db, receipt_id)), media_type="image/webp",
        headers={"Cache-Control": "private, no-cache"},
    )


@admin.post("/deposits/{receipt_id}/approve", response_model=Saved, operation_id="deposit_approve")
def approve(
    receipt_id: int, body: ApproveIn, session: WebSession = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Saved:
    row = receipts_service.approve(db, receipt_id, body.amount, _by(session))
    return Saved(message="واریزی تأیید شد و دورهٔ بعد باز شد." if row.for_next
                 else "واریزی تأیید و ثبت شد.")


@admin.post("/deposits/{receipt_id}/reject", response_model=Saved, operation_id="deposit_reject")
def reject(
    receipt_id: int, body: RejectIn, session: WebSession = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Saved:
    receipts_service.reject(db, receipt_id, body.reason, _by(session))
    return Saved(message="رسید رد شد و دلیلش به ورزشکار گفته شد.")


# --- the coach: the next period and who owes ---


class EndingRow(BaseModel):
    course_id: int
    person_id: int
    student: str
    class_title: str
    days_left: int | None  # a term
    remaining: int | None  # a course of sessions
    tuition: int
    gym_fee: int
    next_tuition: int | None
    next_gym_fee: int | None


@admin.get("/payments/ending", response_model=list[EndingRow], operation_id="payments_ending")
def ending(db: Session = Depends(get_db)) -> list[EndingRow]:
    def row(c: Course) -> EndingRow:
        return EndingRow(
            course_id=c.id, person_id=c.client_id, student=c.client.name,
            class_title=c.class_type.title, days_left=courses_service.days_left(c),
            remaining=None if c.is_term else courses_service.remaining_sessions(db, c),
            tuition=c.tuition or 0, gym_fee=c.gym_fee or 0,
            next_tuition=c.next_tuition, next_gym_fee=c.next_gym_fee,
        )
    return [row(c) for c in receipts_service.ending(db)]


@admin.put(
    "/courses/{course_id}/next-price", response_model=Saved, operation_id="course_next_price"
)
def next_price(
    course_id: int, body: NextPriceIn, session: WebSession = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Saved:
    told = receipts_service.set_next_price(
        db, course_id, body.tuition, body.gym_fee, body.tell, _by(session)
    )
    if told is False:
        return Saved(message=f"مبلغ ثبت شد. {P.NO_BOT}.")
    return Saved(message="مبلغ ثبت شد و به ورزشکار گفته شد." if told else "مبلغ دورهٔ بعد ثبت شد.")


@admin.post("/courses/{course_id}/remind-debt", response_model=Saved, operation_id="debt_remind")
def remind_debt(
    course_id: int, session: WebSession = Depends(require_admin), db: Session = Depends(get_db)
) -> Saved:
    receipts_service.remind_debt(db, course_id, _by(session))
    return Saved(message="یادآوری فرستاده شد.")
