"""Weekly check-ins on the web: the student writes one, the coach reads and answers."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.core.jalali import format_jalali, format_jalali_short
from app.db.session import get_db
from app.models import CheckIn, Person, WebSession
from app.services import check_ins as service

admin = APIRouter(
    prefix="/api/admin", tags=["check-ins"], dependencies=[Depends(require_admin)]
)
student = APIRouter(prefix="/api/me", tags=["check-ins"])


class Scores(BaseModel):
    training: int = Field(ge=1, le=5)
    food: int = Field(ge=1, le=5)
    sleep: int = Field(ge=1, le=5)
    energy: int = Field(ge=1, le=5)
    stress: int = Field(ge=1, le=5, description="5 is a lot of stress")


class CheckInIn(Scores):
    weight: float | None = Field(default=None, ge=20, le=400)
    note: str | None = Field(default=None, max_length=2000)


class CheckInView(CheckInIn):
    id: int
    week: str
    reply: str | None


class CheckInRow(CheckInView):
    person_id: int
    student: str
    weight_change: float | None
    low: bool


class MissingRow(BaseModel):
    person_id: int
    student: str
    phone: str | None


class Board(BaseModel):
    on: bool
    week: str
    waiting: list[CheckInRow]
    answered: list[CheckInRow]
    missing: list[MissingRow]


class ReplyIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class MyCheckIns(BaseModel):
    on: bool
    week: str
    current: CheckInView | None
    history: list[CheckInView]


def _view(row: CheckIn) -> dict:
    return {
        **{key: getattr(row, key) for key in (*service.SCORES, "id", "weight", "note", "reply")},
        "week": format_jalali_short(row.week),
    }


def _rows(db: Session, rows: list[CheckIn]) -> list[CheckInRow]:
    before = service.before(db, rows)
    return [
        CheckInRow(
            **_view(row), person_id=row.person_id, student=row.person.name,
            low=service.is_low(row),
            weight_change=round(row.weight - before[row.id], 1)
            if row.weight is not None and row.id in before else None,
        )
        for row in rows
    ]


@admin.get(
    "/check-ins", response_model=Board, operation_id="checkins_board",
    summary="چک‌این‌های هفتگی: منتظر جواب، جواب‌داده و نفرستاده",
)
def board(db: Session = Depends(get_db)) -> Board:
    """What waits for the coach's answer, what was answered lately, and which online students
    have not written this week."""
    return Board(
        on=service.is_on(db), week=format_jalali(service.week_of()),
        waiting=_rows(db, service.waiting(db)), answered=_rows(db, service.answered(db)),
        missing=[MissingRow(person_id=p.id, student=p.name, phone=p.phone)
                 for p in service.missing(db)] if service.is_on(db) else [],
    )


@admin.post(
    "/check-ins/{check_in_id}/reply", response_model=Board, operation_id="checkin_reply",
    summary="جواب مربی به چک‌این شاگرد",
)
def reply(
    check_in_id: int, body: ReplyIn, session: WebSession = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Board:
    """The student reads it in the panel and in their bots. Answering again replaces the words."""
    service.reply(db, check_in_id, body.text, f"web:{session.person_id}")
    return board(db)


@admin.get(
    "/students/{person_id}/check-ins", response_model=list[CheckInRow],
    operation_id="student_checkins", summary="چک‌این‌های یک شاگرد",
)
def of_student(person_id: int, db: Session = Depends(get_db)) -> list[CheckInRow]:
    """Newest first, up to half a year."""
    return _rows(db, service.of_person(db, person_id))


@student.get(
    "/check-ins", response_model=MyCheckIns, operation_id="me_checkins",
    summary="چک‌این‌های من و جواب مربی",
)
def mine(person: Person = Depends(current_person), db: Session = Depends(get_db)) -> MyCheckIns:
    """This week's check-in, when there is one, and the weeks before it."""
    week = service.week_of()
    rows = service.of_person(db, person.id)
    current = next((row for row in rows if row.week == week), None)
    return MyCheckIns(
        on=service.is_on(db), week=format_jalali(week),
        current=CheckInView(**_view(current)) if current else None,
        history=[CheckInView(**_view(row)) for row in rows if row is not current],
    )


@student.post(
    "/check-ins", response_model=MyCheckIns, operation_id="me_checkin_send",
    summary="ثبت چک‌این این هفته",
)
def send(
    body: CheckInIn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> MyCheckIns:
    """One for each week; until the coach answers, sending again changes it. A weight is also
    added to the student's body measurements."""
    service.submit(
        db, person, {key: getattr(body, key) for key in service.SCORES}, body.weight, body.note
    )
    return mine(person, db)
