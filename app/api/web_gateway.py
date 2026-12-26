"""Paying at the bank: the student leaves for it, comes back, and the coach's gateway settings."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.copy import gateway_texts as T
from app.core import clock
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import OnlineFor, OnlinePayment, OnlineStatus, Person
from app.models.setting import KEY_GATEWAY, KEY_GATEWAY_ON
from app.services import online_payments
from app.services import settings as settings_service

admin = APIRouter(prefix="/api/admin", tags=["gateway"], dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me/payments", tags=["gateway"])
public = APIRouter(prefix="/api/pay", tags=["gateway"])


# --- the payer ---


class PayIn(BaseModel):
    purpose: OnlineFor
    id: int = Field(description="the course, or the order")


class PayOut(BaseModel):
    url: str


class ResultView(BaseModel):
    """Seen by whoever holds the address, so nothing in it says who paid."""

    status: OnlineStatus
    amount: int
    reference: str | None
    gateway: str


@student.post("/online", response_model=PayOut, operation_id="me_pay_online")
def pay(
    body: PayIn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> PayOut:
    return PayOut(url=online_payments.begin(db, person, body.purpose, body.id))


@public.api_route("/{token}/return", methods=["GET", "POST"], include_in_schema=False)
def came_back(token: str, db: Session = Depends(get_db)) -> RedirectResponse:
    """Where the bank sends the payer. What the address says is not believed; the gateway is
    asked, and the page they land on tells what it answered."""
    row = online_payments.by_token(db, token)
    online_payments.settle(db, row, back=True)
    return RedirectResponse(
        f"/pay/{row.token}", status_code=303, headers={"Referrer-Policy": "no-referrer"}
    )


@public.get("/{token}", response_model=ResultView, operation_id="pay_result")
def result(token: str, db: Session = Depends(get_db)) -> ResultView:
    row = online_payments.by_token(db, token)
    return ResultView(
        status=row.status, amount=row.amount, reference=row.reference,
        gateway=T.NAMES[row.gateway],
    )


# --- the coach ---


class GatewayView(BaseModel):
    provider: str
    code_end: str  # the last letters of the saved code; the code itself never comes back
    on: bool
    has_address: bool


class GatewayIn(BaseModel):
    provider: Literal["zarinpal", "zibal"]
    code: str = Field(default="", max_length=100)  # empty keeps the saved one


class SwitchIn(BaseModel):
    on: bool


class OnlineRow(BaseModel):
    id: int
    person_id: int
    name: str
    title: str
    amount: int
    date: str
    status: OnlineStatus
    status_label: str
    gateway: str
    reference: str | None
    authority: str | None
    warning: str | None


def _view(db: Session) -> GatewayView:
    return GatewayView(
        provider=settings_service.get_value(db, KEY_GATEWAY),
        code_end=online_payments.code_end(db),
        on=settings_service.get_bool(db, KEY_GATEWAY_ON),
        has_address=online_payments.has_address(),
    )


def _row(row: OnlinePayment) -> OnlineRow:
    return OnlineRow(
        id=row.id, person_id=row.person_id, name=row.person.name, title=row.title,
        amount=row.amount, date=format_jalali(clock.local_date(row.created_at)),
        status=row.status, status_label=T.STATUS[row.status.value],
        gateway=T.NAMES[row.gateway], reference=row.reference, authority=row.authority,
        warning=row.warning,
    )


@admin.get("/gateway", response_model=GatewayView, operation_id="gateway_get")
def gateway(db: Session = Depends(get_db)) -> GatewayView:
    return _view(db)


@admin.put("/gateway", response_model=GatewayView, operation_id="gateway_connect")
def connect(body: GatewayIn, db: Session = Depends(get_db)) -> GatewayView:
    online_payments.connect(db, body.provider, body.code)
    return _view(db)


@admin.put("/gateway/on", response_model=GatewayView, operation_id="gateway_switch")
def switch(body: SwitchIn, db: Session = Depends(get_db)) -> GatewayView:
    online_payments.switch(db, body.on)
    return _view(db)


@admin.delete("/gateway", response_model=GatewayView, operation_id="gateway_disconnect")
def disconnect(db: Session = Depends(get_db)) -> GatewayView:
    online_payments.disconnect(db)
    return _view(db)


@admin.get(
    "/online-payments", response_model=list[OnlineRow], operation_id="online_payments",
    summary="پرداخت‌های آنلاین",
)
def recent(db: Session = Depends(get_db)) -> list[OnlineRow]:
    """The last 50 tries at paying through the gateway, newest first. Only PAID is money."""
    return [_row(row) for row in online_payments.recent(db)]


@admin.post(
    "/online-payments/{payment_id}/check", response_model=OnlineRow,
    operation_id="online_payment_check", summary="پرسیدن وضعیت پرداخت از درگاه",
)
def ask_again(payment_id: int, db: Session = Depends(get_db)) -> OnlineRow:
    """Asks the gateway about one now; books the money when it was paid."""
    return _row(online_payments.ask_again(db, payment_id))
