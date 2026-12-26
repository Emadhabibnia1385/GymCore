"""Monthly progress: goals, the student's reports, what the figures say, and AI analyses.

The coach reads and writes any student's; a student sends their own report and reads their own
page. An analysis reaches the student only after the coach sends it.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_body import MeasurementView, Sizes, _measurement
from app.api.web_deps import current_person, require_admin
from app.copy import workouts_texts as W
from app.core import clock
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import CheckIn, Person, ProgressAnalysis, Role
from app.services import body as body_service
from app.services import pictures, progress, progress_ai

admin = APIRouter(prefix="/api/admin", tags=["progress"], dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me", tags=["progress"])


class PlanPoint(BaseModel):
    iso: str
    value: float


class GoalView(BaseModel):
    id: int
    metric: str
    label: str
    start: float
    target: float
    latest: float
    start_date: str
    start_iso: str
    due_date: str
    due_iso: str
    percent: int
    expected: int
    status: progress.GoalStatus
    forecast: str | None
    path: list[PlanPoint]  # the straight line, at the start, each measured day and the due day


class GoalIn(BaseModel):
    metric: str
    target: float
    due_on: date
    start: float | None = Field(default=None, description="empty: the newest measurement")
    start_on: date | None = None


class Scores(BaseModel):
    training: int | None = Field(default=None, ge=1, le=5)
    nutrition: int | None = Field(default=None, ge=1, le=5)
    sleep: int | None = Field(default=None, ge=1, le=5)
    energy: int | None = Field(default=None, ge=1, le=5)
    calm: int | None = Field(default=None, ge=1, le=5, description="5 calm, 1 very stressed")


class Words(BaseModel):
    win: str | None = Field(default=None, max_length=500)
    obstacle: str | None = Field(default=None, max_length=500)
    pain: str | None = Field(default=None, max_length=500)
    question: str | None = Field(default=None, max_length=1000)


class CheckInIn(Words):
    sizes: Sizes
    scores: Scores = Scores()


class CheckInView(Scores, Words):
    id: int
    date: str
    iso: str
    measurement_id: int | None
    reply: str | None
    is_reviewed: bool


class SignalView(BaseModel):
    tone: str
    text: str


class LiftPoint(BaseModel):
    date: str
    value: float


class LiftView(BaseModel):
    exercise: str
    change: float  # percent
    points: list[LiftPoint]


class MonthView(BaseModel):
    label: str
    days: int


class AnalysisView(BaseModel):
    id: int
    date: str
    coach_text: str | None  # never given to the student
    student_text: str
    is_shared: bool


class ProgressPage(BaseModel):
    request: str | None  # what the student asked for, in words
    goals: list[GoalView]
    check_ins: list[CheckInView]  # oldest first
    signals: list[SignalView]
    lifts: list[LiftView]
    months: list[MonthView]
    body_fat: float | None  # estimated from the tape
    last_date: str | None
    due_date: str | None
    is_due: bool
    analyses: list[AnalysisView]  # newest first
    ai_ready: bool


class BoardView(BaseModel):
    person_id: int
    name: str
    last_date: str | None
    is_due: bool
    unread: int
    percent: int | None
    status: progress.GoalStatus | None
    weight: float | None
    weight_change: float | None


class ReplyIn(BaseModel):
    reply: str | None = Field(default=None, max_length=3000)


class ShareIn(BaseModel):
    student_text: str = Field(min_length=1, max_length=3000)


class Saved(BaseModel):
    ok: bool = True
    message: str


def _goal(state: progress.GoalState, rows) -> GoalView:
    goal = state.goal
    days = sorted({goal.start_on, goal.due_on, *(
        m.measured_on for m in rows if goal.start_on < m.measured_on < goal.due_on
    )})
    return GoalView(
        id=goal.id, metric=goal.metric, label=W.FIELDS[goal.metric], start=goal.start_value,
        target=goal.target_value, latest=state.latest,
        start_date=format_jalali(goal.start_on), start_iso=goal.start_on.isoformat(),
        due_date=format_jalali(goal.due_on), due_iso=goal.due_on.isoformat(),
        percent=state.percent, expected=state.expected, status=state.status,
        forecast=format_jalali(state.forecast) if state.forecast else None,
        path=[PlanPoint(iso=d.isoformat(), value=round(progress.planned(goal, d), 2))
              for d in days],
    )


def _check_in(row: CheckIn) -> CheckInView:
    fields = (*Scores.model_fields, *Words.model_fields)
    return CheckInView(
        id=row.id, date=format_jalali(row.day), iso=row.day.isoformat(),
        measurement_id=row.measurement_id, reply=row.reply,
        is_reviewed=row.reviewed_at is not None, **{key: getattr(row, key) for key in fields},
    )


def _analysis(row: ProgressAnalysis, for_coach: bool) -> AnalysisView:
    return AnalysisView(
        id=row.id, date=format_jalali(clock.local_date(row.created_at)),
        coach_text=row.coach_text if for_coach else None, student_text=row.student_text,
        is_shared=row.shared_at is not None,
    )


def _page(db: Session, person: Person, for_coach: bool) -> ProgressPage:
    known = progress.insight(db, person.id)
    profile = body_service.profile(db, person.id)
    return ProgressPage(
        request=profile.goal if profile else None,
        goals=[_goal(state, known.rows) for state in known.states],
        check_ins=[_check_in(row) for row in known.reports],
        signals=[SignalView(tone=s.tone, text=s.text) for s in known.signals],
        lifts=[LiftView(
            exercise=lift.exercise, change=round(lift.change, 1),
            points=[LiftPoint(date=format_jalali(d), value=round(v, 1)) for d, v in lift.points],
        ) for lift in known.lifts],
        months=[MonthView(label=label, days=days) for label, days in known.months],
        body_fat=known.fat,
        last_date=format_jalali(known.last_on) if known.last_on else None,
        due_date=format_jalali(known.due_on) if known.due_on else None,
        is_due=known.due_on is None or known.due_on <= clock.today(),
        analyses=[
            _analysis(row, for_coach)
            for row in progress_ai.analyses(db, person.id, shared_only=not for_coach)
        ],
        ai_ready=for_coach and progress_ai.is_ready(db),
    )


def _student(db: Session, person_id: int) -> Person:
    person = db.get(Person, person_id)
    if person is None or person.role != Role.CLIENT:
        raise HTTPException(status_code=404, detail="موردی پیدا نشد")
    return person


# --- the coach ---


@admin.get(
    "/progress", response_model=list[BoardView], operation_id="progress_board",
    summary="وضعیت پیشرفت همهٔ ورزشکاران",
)
def get_board(db: Session = Depends(get_db)) -> list[BoardView]:
    """Every student in training: last measured, due or not, and how the goals go. Those who
    need the coach come first."""
    return [BoardView(
        person_id=row.person.id, name=row.person.name,
        last_date=format_jalali(row.last_on) if row.last_on else None, is_due=row.is_due,
        unread=row.unread, percent=row.percent, status=row.status, weight=row.weight,
        weight_change=row.weight_change,
    ) for row in progress.board(db)]


@admin.get(
    "/students/{person_id}/progress", response_model=ProgressPage,
    operation_id="student_progress", summary="پیشرفت یک ورزشکار نسبت به هدفش",
)
def get_progress(person_id: int, db: Session = Depends(get_db)) -> ProgressPage:
    """Goals, monthly reports, signals, strength, training days and analyses of one student."""
    return _page(db, _student(db, person_id), for_coach=True)


@admin.post(
    "/students/{person_id}/goals", response_model=Saved, operation_id="goal_add",
    summary="گذاشتن هدف اندازه‌پذیر برای ورزشکار",
)
def add_goal(person_id: int, body: GoalIn, db: Session = Depends(get_db)) -> Saved:
    """One measure (weight, waist, biceps…) to reach by a day. Without a start, the newest
    measurement is the start."""
    progress.save_goal(
        db, _student(db, person_id).id, body.metric, body.target, body.due_on, body.start,
        body.start_on,
    )
    return Saved(message="هدف ثبت شد.")


@admin.put(
    "/goals/{goal_id}", response_model=Saved, operation_id="goal_edit", summary="ویرایش هدف ورزشکار"
)
def edit_goal(goal_id: int, body: GoalIn, db: Session = Depends(get_db)) -> Saved:
    """Replace a goal's measure, start, target and due day."""
    goal = progress.get_goal(db, goal_id)
    progress.save_goal(
        db, goal.person_id, body.metric, body.target, body.due_on, body.start, body.start_on,
        goal.id,
    )
    return Saved(message="هدف ذخیره شد.")


@admin.delete(
    "/goals/{goal_id}", response_model=Saved, operation_id="goal_delete", summary="حذف هدف ورزشکار"
)
def delete_goal(goal_id: int, db: Session = Depends(get_db)) -> Saved:
    """Remove a goal; the measurements stay."""
    progress.delete_goal(db, goal_id)
    return Saved(message="هدف حذف شد.")


@admin.post(
    "/check-ins/{check_in_id}/review", response_model=Saved, operation_id="check_in_review",
    summary="دیدن گزارش ماهانه و پاسخ به ورزشکار",
)
def review_check_in(
    check_in_id: int, body: ReplyIn, db: Session = Depends(get_db)
) -> Saved:
    """Mark a report as seen; with a reply, the student gets it in their bot and panel."""
    row = progress.review(db, check_in_id, body.reply)
    return Saved(message="پاسخ ثبت شد." if row.reply else "گزارش دیده شد.")


@admin.post(
    "/students/{person_id}/analyses", response_model=AnalysisView, operation_id="analysis_write",
    summary="تحلیل پیشرفت ورزشکار با هوش مصنوعی",
)
def write_analysis(person_id: int, db: Session = Depends(get_db)) -> AnalysisView:
    """Ask the AI for an analysis of the figures: one text for the coach, one for the student.
    The student sees nothing until it is sent."""
    return _analysis(progress_ai.analyse(db, _student(db, person_id).id), for_coach=True)


@admin.post(
    "/analyses/{analysis_id}/share", response_model=Saved, operation_id="analysis_share",
    summary="فرستادن تحلیل برای ورزشکار",
)
def share_analysis(analysis_id: int, body: ShareIn, db: Session = Depends(get_db)) -> Saved:
    """Give the student their part of an analysis, in the coach's final words."""
    progress_ai.share(db, analysis_id, body.student_text)
    return Saved(message="تحلیل برای ورزشکار فرستاده شد.")


@admin.delete(
    "/analyses/{analysis_id}", response_model=Saved, operation_id="analysis_delete",
    summary="حذف تحلیل پیشرفت",
)
def delete_analysis(analysis_id: int, db: Session = Depends(get_db)) -> Saved:
    """Remove an analysis, from the student's page too."""
    progress_ai.delete(db, analysis_id)
    return Saved(message="تحلیل حذف شد.")


# --- the student ---


@student.get(
    "/progress", response_model=ProgressPage, operation_id="me_progress",
    summary="پیشرفت من نسبت به هدفم",
)
def my_progress(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> ProgressPage:
    """The signed-in student's own goals, reports, signals and the analyses sent to them."""
    return _page(db, person, for_coach=False)


@student.post(
    "/check-ins", response_model=CheckInView, operation_id="me_check_in",
    summary="ثبت گزارش ماهانهٔ من",
)
def send_check_in(
    body: CheckInIn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> CheckInView:
    """Today's sizes, five scores from 1 to 5 and a few words. Sent again the same day, it
    replaces the first one until the coach has seen it."""
    return _check_in(progress.submit(
        db, person, body.sizes.model_dump(), body.scores.model_dump(),
        win=body.win, obstacle=body.obstacle, pain=body.pain, question=body.question,
    ))


@student.post(
    "/measurements/{measurement_id}/photos/{slot}", response_model=MeasurementView,
    operation_id="me_body_photo_set", summary="افزودن عکس به گزارش ماهانه",
)
def add_my_photo(
    measurement_id: int, slot: int, file: UploadFile = File(),
    person: Person = Depends(current_person), db: Session = Depends(get_db),
) -> MeasurementView:
    """A photo for the student's own report, until the coach has seen it."""
    progress.own_open_measurement(db, person.id, measurement_id)
    content = file.file.read(pictures.MAX_BYTES + 1)
    return _measurement(body_service.set_photo(db, measurement_id, slot, content))
