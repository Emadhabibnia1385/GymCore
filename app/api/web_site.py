"""Forms from the coach's website, the orders in them, and their receipts.

`POST /api/site/registrations` is called by the website's server with a key, never by a
browser. The format is documented in docs/site-forms.md.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, File, Header, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.copy import site_texts as S
from app.core import clock
from app.core.config import get_settings
from app.core.jalali import format_jalali, parse_jalali
from app.db.session import get_db
from app.models import Person, Platform, SiteRegistration, WebSession
from app.models.setting import KEY_CARD_NUMBER
from app.services import bot_names, online_payments, pictures, site_connection, web_accounts
from app.services import settings as settings_service
from app.services import site_registrations as site_service
from app.services.courses import MAX_TERM_DAYS

submissions = web_accounts.Window(limit=60, seconds=60 * 60)


def require_site(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> None:
    if not site_connection.is_open(db):
        raise HTTPException(status_code=503, detail="no site key is set")
    if not site_connection.fits(db, authorization.removeprefix("Bearer ")):
        raise HTTPException(status_code=401, detail="bad key")


site = APIRouter(prefix="/api/site", tags=["site"], dependencies=[Depends(require_site)])
admin = APIRouter(prefix="/api/admin", tags=["site"], dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me", tags=["site"])


# --- what a website sends ---


class PersonIn(BaseModel):
    name: str | None = Field(default=None, max_length=300)
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=200)
    gender: Literal["MALE", "FEMALE"] | None = None
    birth_date: date | None = None
    height_cm: float | None = None
    job: str | None = Field(default=None, max_length=150)
    goal: str | None = Field(default=None, max_length=300)

    @field_validator("birth_date", mode="before")
    @classmethod
    def _jalali(cls, value: object) -> object:
        """A year under 1500 is a Jalali one. A date that doesn't exist is dropped: one bad
        answer must not lose the whole form."""
        try:
            text = str(value or "")
            if text[:4].isdigit() and int(text[:4]) < 1500:
                return parse_jalali(text)
            return date.fromisoformat(text)
        except ValueError:
            return None


class AnswerIn(BaseModel):
    label: str = Field(max_length=300)
    value: str | list[str]


class FileIn(BaseModel):
    label: str = Field(max_length=300)
    url: str = Field(max_length=2000, pattern=r"^https://")


class OrderIn(BaseModel):
    product: str | None = Field(default=None, max_length=300)
    amount: int = Field(ge=0, le=10_000_000_000)
    coupon: str | None = Field(default=None, max_length=100)
    payment_method: str | None = Field(default=None, max_length=200)


class RegistrationIn(BaseModel):
    version: Literal[1]
    mode: Literal["live", "retry", "import"] = "live"
    intent: Literal["LEAD", "SIGNUP", "RENEWAL"]
    form_title: str | None = Field(default=None, max_length=300)
    submitted_at: datetime | None = None
    person: PersonIn
    measurement: dict[str, float | None] = {}
    answers: list[AnswerIn] = Field(default=[], max_length=200)
    files: list[FileIn] = Field(default=[], max_length=10)
    order: OrderIn | None = None


class RegistrationOut(BaseModel):
    status: str
    username: str | None = None
    password: str | None = None
    login_url: str | None = None
    telegram_url: str | None = None
    bale_url: str | None = None


@site.post("/registrations", response_model=RegistrationOut, operation_id="site_registration")
def receive(
    body: RegistrationIn,
    idempotency_key: str = Header(min_length=3, max_length=200),
    db: Session = Depends(get_db),
):
    if body.mode != "import":
        if submissions.blocked("site"):
            raise HTTPException(status_code=429, detail=S.THROTTLED)
        submissions.hit("site")
    done = site_service.submit(db, idempotency_key, body.model_dump(mode="json"))
    if done.status == site_service.RECEIVED:
        return RegistrationOut(status=done.status)
    settings = get_settings()
    start = f"?start={site_service.START_PREFIX}{done.token}" if done.token else ""
    telegram, bale = bot_names.of(Platform.TELEGRAM), bot_names.of(Platform.BALE)
    base = settings.app_base_url.rstrip("/")
    out = RegistrationOut(
        status=done.status, username=done.username, password=done.password,
        login_url=f"{base}/login" if base else None,
        telegram_url=f"https://t.me/{telegram}{start}" if telegram else None,
        bale_url=f"https://ble.ir/{bale}{start}" if bale else None,
    )
    return JSONResponse(
        out.model_dump(), status_code=201 if done.status == site_service.CREATED else 200,
        headers={"Cache-Control": "no-store"},
    )


# --- connecting the website ---


class Connection(BaseModel):
    panel_url: str
    ready: bool  # there is a key
    fixed: bool  # the key is in the server's .env, so it is not changed here
    last_form: str | None


class NewKey(BaseModel):
    key: str


@admin.get("/site-connection", response_model=Connection, operation_id="site_connection")
def connection(db: Session = Depends(get_db)) -> Connection:
    last = site_connection.last_form(db)
    return Connection(
        panel_url=get_settings().app_base_url.rstrip("/"), ready=site_connection.is_open(db),
        fixed=bool(get_settings().site_api_key), last_form=_day(last) if last else None,
    )


@admin.post("/site-connection/key", response_model=NewKey, operation_id="site_new_key")
def new_key(response: Response, db: Session = Depends(get_db)) -> NewKey:
    """Shown this once: only its hash is kept. The one before stops working."""
    response.headers["Cache-Control"] = "no-store"
    return NewKey(key=site_connection.new_key(db))


@admin.delete("/site-connection/key", status_code=204, operation_id="site_remove_key")
def remove_key(db: Session = Depends(get_db)) -> None:
    site_connection.remove_key(db)


@admin.get("/site-connection/plugin", operation_id="site_plugin")
def plugin() -> Response:
    return Response(
        site_connection.plugin_zip(), media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="gymcore-forms.zip"'},
    )


# --- the coach ---


class RegistrationRow(BaseModel):
    id: int
    name: str
    phone: str | None
    form: str | None
    date: str
    person_id: int | None
    confirmed: bool
    imported: bool
    product: str | None
    amount: int | None
    order_status: str | None
    order_label: str | None


class RegistrationDetail(RegistrationRow):
    person_name: str | None
    email: str | None
    answers: list[AnswerIn]
    files: list[FileIn]
    coupon: str | None
    payment_method: str | None
    has_receipt: bool
    reject_reason: str | None
    package_id: int | None
    days: int | None
    made_person: bool


class PersonPick(BaseModel):
    person_id: int


class ApproveIn(BaseModel):
    amount: int = Field(gt=0, le=10_000_000_000)
    package_id: int | None = None
    days: int | None = Field(default=None, ge=1, le=MAX_TERM_DAYS)


class RejectIn(BaseModel):
    reason: str = Field(max_length=300)


def _day(row: SiteRegistration) -> str:
    return format_jalali(clock.local_date(row.submitted_at or row.created_at))


def _row(row: SiteRegistration) -> dict:
    status = row.order_status.value if row.order_status else None
    return {
        "id": row.id, "name": row.name, "phone": row.claimed_phone, "form": row.form_title,
        "date": _day(row), "person_id": row.person_id,
        "confirmed": row.confirmed, "imported": row.mode == "import", "product": row.product,
        "amount": row.amount, "order_status": status,
        "order_label": S.ORDER_STATUS[status] if status else None,
    }


def _detail(db: Session, row: SiteRegistration) -> RegistrationDetail:
    data = json.loads(row.payload)
    order = data.get("order") or {}
    person = site_service.match(db, row)
    return RegistrationDetail(
        **_row(row), person_name=person.name if person else None,
        email=data["person"].get("email"), answers=data["answers"], files=data["files"],
        coupon=order.get("coupon"), payment_method=order.get("payment_method"),
        has_receipt=bool(row.receipt_file), reject_reason=row.reject_reason,
        package_id=row.package_id or site_service.suggested_package(db, row),
        days=site_service.suggested_days(db, row), made_person=row.made_person,
    )


@admin.get(
    "/site-registrations", response_model=list[RegistrationRow], operation_id="site_list"
)
def list_registrations(waiting: bool = False, db: Session = Depends(get_db)):
    return [_row(row) for row in site_service.list_rows(db, waiting)]


@admin.get(
    "/site-registrations/{registration_id}", response_model=RegistrationDetail,
    operation_id="site_get",
)
def get_registration(registration_id: int, db: Session = Depends(get_db)):
    return _detail(db, site_service.get(db, registration_id))


@admin.post(
    "/site-registrations/{registration_id}/accept", response_model=RegistrationDetail,
    operation_id="site_accept",
)
def accept(
    registration_id: int, body: PersonPick | None = None, db: Session = Depends(get_db)
):
    return _detail(db, site_service.accept(db, registration_id, body.person_id if body else None))


@admin.post(
    "/site-registrations/{registration_id}/join", response_model=RegistrationDetail,
    operation_id="site_join",
)
def join(registration_id: int, body: PersonPick, db: Session = Depends(get_db)):
    """The account this form made is really a student the coach already has."""
    return _detail(db, site_service.join(db, registration_id, body.person_id))


@admin.post(
    "/site-registrations/{registration_id}/approve", response_model=RegistrationDetail,
    operation_id="site_approve",
)
def approve(
    registration_id: int, body: ApproveIn, session: WebSession = Depends(require_admin),
    db: Session = Depends(get_db),
):
    by = f"web:{session.person_id}"
    return _detail(db, site_service.approve(
        db, registration_id, body.amount, body.package_id, by, days=body.days
    ))


@admin.post(
    "/site-registrations/{registration_id}/reject", response_model=RegistrationDetail,
    operation_id="site_reject",
)
def reject(
    registration_id: int, body: RejectIn, session: WebSession = Depends(require_admin),
    db: Session = Depends(get_db),
):
    by = f"web:{session.person_id}"
    return _detail(db, site_service.reject(db, registration_id, body.reason, by))


def _receipt(row: SiteRegistration) -> FileResponse:
    return FileResponse(
        site_service.receipt_path(row), media_type="image/webp",
        headers={"Cache-Control": "private, no-cache"},
    )


@admin.get("/site-registrations/{registration_id}/receipt", operation_id="site_receipt")
def receipt(registration_id: int, db: Session = Depends(get_db)) -> FileResponse:
    return _receipt(site_service.get(db, registration_id))


# --- the student ---


class OrderView(BaseModel):
    id: int
    product: str | None
    amount: int
    date: str
    status: str
    status_label: str
    reject_reason: str | None


class Orders(BaseModel):
    card: str | None
    online: bool = False  # can be paid at the bank
    rows: list[OrderView]


@student.get("/orders", response_model=Orders, operation_id="me_orders")
def my_orders(person: Person = Depends(current_person), db: Session = Depends(get_db)) -> Orders:
    rows = site_service.orders_of(db, person.id)
    return Orders(
        card=settings_service.get_value(db, KEY_CARD_NUMBER) or None if rows else None,
        online=online_payments.is_on(db),
        rows=[OrderView(
            id=row.id, product=row.product, amount=row.amount or 0,
            date=_day(row),
            status=row.order_status.value, status_label=S.ORDER_STATUS[row.order_status.value],
            reject_reason=row.reject_reason,
        ) for row in rows],
    )


@student.post("/orders/{order_id}/receipt", response_model=Orders, operation_id="me_receipt")
def send_receipt(
    order_id: int, file: UploadFile = File(), person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Orders:
    content = file.file.read(pictures.MAX_BYTES + 1)
    site_service.send_receipt(db, order_id, person.id, content)
    return my_orders(person, db)
