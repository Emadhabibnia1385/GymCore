"""The coach's SMS panel, what was sent with it, and a student's own word about it."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.copy import sms_texts as T
from app.core import clock
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import Person, SmsStatus
from app.models.setting import KEY_SMS_LINE, KEY_SMS_ON, KEY_SMS_PROVIDER
from app.services import settings as settings_service
from app.services import sms

admin = APIRouter(prefix="/api/admin/sms", tags=["sms"], dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me/sms", tags=["sms"])


class SmsRow(BaseModel):
    id: int
    person_id: int
    name: str
    text: str
    parts: int
    date: str
    status: SmsStatus
    status_label: str
    error: str | None


class SmsView(BaseModel):
    provider: str
    key_end: str
    line: str
    on: bool
    daily: int
    today: int  # counted as the panel charges
    problem: str | None
    rows: list[SmsRow]


class ConnectIn(BaseModel):
    provider: Literal["kavenegar", "smsir"]
    key: str = Field(default="", max_length=300)  # empty keeps the saved one
    line: str = Field(max_length=30)


class SwitchIn(BaseModel):
    on: bool
    daily: int


class PhoneIn(BaseModel):
    phone: str = Field(max_length=40)


class Said(BaseModel):
    message: str


def _view(db: Session) -> SmsView:
    return SmsView(
        provider=settings_service.get_value(db, KEY_SMS_PROVIDER), key_end=sms.key_end(db),
        line=settings_service.get_value(db, KEY_SMS_LINE),
        on=settings_service.get_bool(db, KEY_SMS_ON), daily=sms.daily(db),
        today=sms.sent_today(db), problem=sms.problem(db),
        rows=[SmsRow(
            id=r.id, person_id=r.person_id, name=r.person.name, text=r.text, parts=r.parts,
            date=format_jalali(clock.local_date(r.created_at)), status=r.status,
            status_label=T.STATUS[r.status.value], error=r.error,
        ) for r in sms.recent(db)],
    )


@admin.get("", response_model=SmsView, operation_id="sms_get")
def read(db: Session = Depends(get_db)) -> SmsView:
    return _view(db)


@admin.put("", response_model=Said, operation_id="sms_connect")
def connect(body: ConnectIn, db: Session = Depends(get_db)) -> Said:
    return Said(message=T.CONNECTED.format(
        credit=sms.connect(db, body.provider, body.key, body.line)
    ))


@admin.put("/on", response_model=SmsView, operation_id="sms_switch")
def switch(body: SwitchIn, db: Session = Depends(get_db)) -> SmsView:
    sms.switch(db, body.on, body.daily)
    return _view(db)


@admin.post("/test", response_model=Said, operation_id="sms_test")
def test(body: PhoneIn, db: Session = Depends(get_db)) -> Said:
    sms.send_test(db, body.phone)
    return Said(message=T.TESTED)


@admin.delete("", response_model=SmsView, operation_id="sms_disconnect")
def disconnect(db: Session = Depends(get_db)) -> SmsView:
    sms.disconnect(db)
    return _view(db)


# --- the student ---


class SwitchOwn(BaseModel):
    on: bool


class SmsChoice(BaseModel):
    available: bool  # nothing to choose where the coach sends none
    on: bool


@student.get(
    "", response_model=SmsChoice, operation_id="me_sms", summary="پیامک می‌گیرم یا نه"
)
def choice(person: Person = Depends(current_person), db: Session = Depends(get_db)) -> SmsChoice:
    """Text messages go only to a student who has no bot."""
    return SmsChoice(available=sms.is_on(db), on=not person.no_sms)


@student.put(
    "", response_model=SmsChoice, operation_id="me_sms_save", summary="روشن یا خاموش کردن پیامک"
)
def save_choice(
    body: SwitchOwn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> SmsChoice:
    """Off: no text message is sent to this student."""
    person.no_sms = not body.on
    db.commit()
    return choice(person, db)
