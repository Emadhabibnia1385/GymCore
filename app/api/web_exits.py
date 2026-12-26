"""Why a student stops: they say it, the coach answers, the reasons add up (services/exits.py)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.copy import exit_texts as X
from app.core import clock
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import Course, ExitKind, ExitReason, Person, WebSession
from app.services import exits as exits_service

admin = APIRouter(prefix="/api/admin", tags=["exits"], dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me", tags=["exits"])


class Option(BaseModel):
    value: str
    label: str


class ExitIn(BaseModel):
    course_id: int
    reason: ExitReason
    note: str | None = Field(default=None, max_length=500)


class Saved(BaseModel):
    ok: bool = True
    message: str


# --- the student ---


class Question(BaseModel):
    """`kind` is null when there is nothing to ask about this course."""

    kind: ExitKind | None
    course_id: int | None = None
    title: str | None = None
    reasons: list[Option] = []


def _question(db: Session, course: Course | None) -> Question:
    kind = exits_service.question(db, course) if course else None
    if kind is None:
        return Question(kind=None)
    return Question(
        kind=kind, course_id=course.id, title=course.class_type.title,
        reasons=[Option(value=k, label=v) for k, v in X.REASONS.items()],
    )


@student.get(
    "/exits/question", response_model=Question, operation_id="me_exit_question",
    summary="آیا ورزشکار می‌تواند دربارهٔ لغو یا تمدید نکردن دوره چیزی بگوید",
)
def my_question(
    course_id: int | None = None, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Question:
    """Whether a running course can be asked to stop, or an ended one has a question waiting.
    Without a course: the last ended one that was not renewed."""
    if course_id is None:
        return _question(db, exits_service.to_ask(db, person.id))
    course = db.get(Course, course_id)
    return _question(db, course if course and course.client_id == person.id else None)


@student.post(
    "/exits", response_model=Saved, operation_id="me_exit_answer",
    summary="درخواست لغو دوره یا گفتن دلیل تمدید نکردن",
)
def my_answer(
    body: ExitIn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Saved:
    """Tells the coach why. A request to cancel closes nothing: the coach decides."""
    row = exits_service.answer(db, person, body.course_id, body.reason, body.note)
    return Saved(message=X.THANKS_CANCEL if row.kind == ExitKind.CANCEL else X.THANKS_WHY)


# --- the coach ---


class RequestView(BaseModel):
    id: int
    course_id: int
    person_id: int
    student: str
    class_title: str
    reason_label: str
    note: str | None
    date: str
    # If the course stopped today.
    paid: int
    used: int
    refund: int
    owed: int


class ReasonView(BaseModel):
    key: str
    label: str
    count: int


class SaidView(BaseModel):
    id: int
    student: str
    class_title: str
    reason_label: str
    note: str
    date: str


class Exits(BaseModel):
    days: int
    total: int
    stayed: int
    requests: list[RequestView]
    reasons: list[ReasonView]
    said: list[SaidView]
    options: list[Option]


@admin.get(
    "/exits", response_model=Exits, operation_id="exits_summary",
    summary="درخواست‌های لغو باز و تحلیل دلیل رفتن ورزشکارها",
)
def exits(
    days: int = Query(default=365, ge=30, le=1500), db: Session = Depends(get_db)
) -> Exits:
    """Open requests to cancel, with what a settlement would be today, and the reasons of
    those who left."""
    found = exits_service.summary(db, days)
    requests = []
    for row in exits_service.open_requests(db):
        money = exits_service.settlement(db, row.course)
        requests.append(RequestView(
            id=row.id, course_id=row.course_id, person_id=row.person_id, student=row.person.name,
            class_title=row.course.class_type.title,
            reason_label=X.COACH_REASONS[row.reason.value], note=row.note,
            date=format_jalali(clock.local_date(row.created_at)), paid=money.paid,
            used=money.used, refund=money.refund, owed=money.owed,
        ))
    return Exits(
        days=days, total=found.total, stayed=found.stayed, requests=requests,
        reasons=[ReasonView(key=r.reason.value, label=X.COACH_REASONS[r.reason.value],
                            count=r.count) for r in found.reasons],
        said=[SaidView(
            id=r.id, student=r.person.name,
            class_title=r.course.class_type.title if r.course else "—",
            reason_label=X.COACH_REASONS[r.reason.value], note=r.note or "",
            date=format_jalali(clock.local_date(r.created_at)),
        ) for r in found.said],
        options=[Option(value=k, label=v) for k, v in X.COACH_REASONS.items()],
    )


@admin.post(
    "/exits", response_model=Saved, operation_id="exit_record",
    summary="ثبت دلیل رفتن ورزشکار از طرف مربی",
)
def record(
    body: ExitIn, session: WebSession = Depends(require_admin), db: Session = Depends(get_db)
) -> Saved:
    """The coach's own answer; the student's word, if there is one, still counts first."""
    by = str(session.telegram_user_id or f"web:{session.person_id}")
    exits_service.record_by_coach(db, body.course_id, body.reason, body.note, by)
    return Saved(message=X.SAVED_COACH)


@admin.post(
    "/exits/{exit_id}/stayed", response_model=Saved, operation_id="exit_stayed",
    summary="ورزشکاری که درخواست لغو داده بود ماند",
)
def stayed(exit_id: int, db: Session = Depends(get_db)) -> Saved:
    """Closes the request and its follow-up; the course goes on as it was."""
    exits_service.mark_stayed(db, exit_id)
    return Saved(message="ثبت شد؛ دوره ادامه دارد.")
