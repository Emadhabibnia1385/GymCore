"""What a coach writes once and uses for many, on the web: automatic messages and templates."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import require_admin
from app.copy import sequence_texts as S
from app.copy import template_texts as T
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import Person, ProgramTemplate
from app.services import program_templates, sequences

router = APIRouter(prefix="/api/admin", tags=["selling"], dependencies=[Depends(require_admin)])


class Said(BaseModel):
    message: str


# --- automatic messages ---


class StepView(BaseModel):
    id: str
    day: int
    text: str
    preview: str  # as a student called S.SAMPLE_NAME would read it


class SequenceView(BaseModel):
    trigger: str
    title: str
    hint: str
    active: bool
    since: str | None
    sent: int
    steps: list[StepView]


class StepIn(BaseModel):
    id: str | None = Field(default=None, max_length=20)
    day: int = Field(description="days after the event; 0 is the same day")
    text: str = Field(max_length=1500, description="may hold {نام}, {دوره} and {لینک}")


class StepsIn(BaseModel):
    steps: list[StepIn]


class SwitchIn(BaseModel):
    on: bool


def _date(day: date | None) -> str | None:
    return format_jalali(day) if day else None


def _sequence(row: sequences.Sequence) -> SequenceView:
    return SequenceView(
        trigger=row.trigger, title=S.TITLES[row.trigger], hint=S.HINTS[row.trigger],
        active=row.active, since=_date(row.active_since) if row.active else None, sent=row.sent,
        steps=[StepView(**step, preview=sequences.render(
            row.trigger, step["text"], S.SAMPLE_NAME, S.SAMPLE_COURSE)) for step in row.steps],
    )


@router.get(
    "/sequences", response_model=list[SequenceView], operation_id="sequences_list",
    summary="پیام‌های خودکار",
)
def list_sequences(db: Session = Depends(get_db)) -> list[SequenceView]:
    """The three automatic message sequences: WELCOME (first course), ORDER (unpaid order) and
    ENDED (not renewed), with their steps, whether each is on, and how many went in 30 days."""
    return [_sequence(sequences.get(db, trigger)) for trigger in sequences.TRIGGERS]


@router.put(
    "/sequences/{trigger}", response_model=SequenceView, operation_id="sequence_save",
    summary="نوشتن مرحله‌های پیام خودکار",
)
def save_sequence(
    trigger: str, body: StepsIn, db: Session = Depends(get_db)
) -> SequenceView:
    """Replaces every step. Send each old step's `id` back, or whoever got it may get it again."""
    return _sequence(sequences.save(db, trigger, [(s.id, s.day, s.text) for s in body.steps]))


@router.put(
    "/sequences/{trigger}/on", response_model=SequenceView, operation_id="sequence_switch",
    summary="روشن یا خاموش کردن پیام خودکار",
)
def switch_sequence(
    trigger: str, body: SwitchIn, db: Session = Depends(get_db)
) -> SequenceView:
    """On: students are written to by themselves, for what happens from today on. Ask the coach
    first."""
    return _sequence(sequences.switch(db, trigger, body.on))


# --- program templates ---


class DayView(BaseModel):
    title: str
    items: int
    exercises: list[str]


class TemplateView(BaseModel):
    id: int
    title: str
    note: str | None
    days: list[DayView]


class TemplateNew(BaseModel):
    workout_id: int
    title: str = Field(max_length=150)
    note: str | None = Field(default=None, max_length=1000)


class TemplateEdit(BaseModel):
    title: str = Field(max_length=150)
    note: str | None = Field(default=None, max_length=1000)


class DayNew(BaseModel):
    workout_id: int


class UseIn(BaseModel):
    person_id: int


class UsedView(BaseModel):
    message: str
    workout_ids: list[int]


def _template(row: ProgramTemplate) -> TemplateView:
    return TemplateView(id=row.id, title=row.title, note=row.note, days=[
        DayView(title=day["title"], items=len(day["items"]), exercises=[
            item["exercise"]["name"] if item["exercise"] else item["name"] or ""
            for item in day["items"]
        ]) for day in row.days
    ])


@router.get(
    "/program-templates", response_model=list[TemplateView], operation_id="templates_list",
    summary="قالب‌های برنامه",
)
def list_templates(db: Session = Depends(get_db)) -> list[TemplateView]:
    """Programs without a student, each of one or more days, ready to be used for anybody."""
    return [_template(row) for row in program_templates.list_all(db)]


@router.post(
    "/program-templates", response_model=TemplateView, status_code=201,
    operation_id="template_create", summary="ساختن قالب از یک برنامه",
)
def create_template(body: TemplateNew, db: Session = Depends(get_db)) -> TemplateView:
    """From a workout already built. Its weights and 1RMs are left out: they are one student's."""
    return _template(program_templates.save_new(db, body.workout_id, body.title, body.note))


@router.post(
    "/program-templates/samples", response_model=list[TemplateView],
    operation_id="templates_add_samples", summary="افزودن قالب‌های نمونه",
)
def add_samples(db: Session = Depends(get_db)) -> list[TemplateView]:
    """Adds the ready-made templates the coach does not have yet."""
    program_templates.add_samples(db)
    return list_templates(db)


@router.patch(
    "/program-templates/{template_id}", response_model=TemplateView, operation_id="template_edit",
    summary="ویرایش نام قالب",
)
def edit_template(
    template_id: int, body: TemplateEdit, db: Session = Depends(get_db)
) -> TemplateView:
    """The title and the coach's note of whom it suits."""
    return _template(program_templates.edit(db, template_id, body.title, body.note))


@router.delete(
    "/program-templates/{template_id}", response_model=Said, operation_id="template_delete",
    summary="حذف قالب",
)
def delete_template(template_id: int, db: Session = Depends(get_db)) -> Said:
    """Programs made from it stay."""
    program_templates.delete(db, template_id)
    return Said(message=T.DELETED)


@router.post(
    "/program-templates/{template_id}/days", response_model=TemplateView,
    operation_id="template_add_day", summary="افزودن یک روز به قالب",
)
def add_day(template_id: int, body: DayNew, db: Session = Depends(get_db)) -> TemplateView:
    """Adds a built workout to the template as its next day."""
    return _template(program_templates.add_day(db, template_id, body.workout_id))


@router.delete(
    "/program-templates/{template_id}/days/{index}", response_model=TemplateView,
    operation_id="template_remove_day", summary="حذف یک روز از قالب",
)
def remove_day(template_id: int, index: int, db: Session = Depends(get_db)) -> TemplateView:
    """`index` counts from 0. The only day cannot be removed; delete the template instead."""
    return _template(program_templates.remove_day(db, template_id, index))


@router.post(
    "/program-templates/{template_id}/use", response_model=UsedView, operation_id="template_use",
    summary="ساختن برنامه از روی قالب",
)
def use_template(template_id: int, body: UseIn, db: Session = Depends(get_db)) -> UsedView:
    """One draft workout for each day, for this student. The student sees nothing until each is
    sent with `workout_send`; read their injuries and goal first and write the weights."""
    used = program_templates.use(db, template_id, body.person_id)
    message = T.USED.format(n=len(used.drafts), name=db.get(Person, body.person_id).name)
    if used.missing:
        message += T.MISSING.format(names="، ".join(used.missing))
    return UsedView(message=message, workout_ids=[draft.id for draft in used.drafts])
