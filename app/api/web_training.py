"""The live workout on the web: the athlete logs each set, the coach reads what was really done."""

from __future__ import annotations

from datetime import UTC

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.api.web_workouts import WorkoutView, workout_view
from app.copy import training_texts as T
from app.core import clock
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import Person, TrainingSession
from app.services import training as service
from app.services import workouts as workouts_service

admin = APIRouter(prefix="/api/admin", tags=["training"], dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me", tags=["training"])


class SetView(BaseModel):
    id: int
    item_id: int | None
    exercise_id: int
    name: str
    set_no: int
    weight: float | None  # kg; null is body weight
    reps: int
    is_record: bool


class SlotView(BaseModel):
    no: int
    reps: str | None
    weight: str | None
    kilos: list[float | None]
    rest: int | None  # seconds


class LastSet(BaseModel):
    weight: float | None
    reps: int


class LastView(BaseModel):
    date: str
    sets: list[LastSet]


class TotalsView(BaseModel):
    minutes: int
    sets: int
    exercises: int
    volume: float  # kg
    records: int


class Progress(BaseModel):
    """What one more set changes on the screen."""

    sets: list[SetView]
    totals: TotalsView
    done: list[int]  # items ticked today


class Live(Progress):
    id: int
    started: str  # ISO, UTC
    workout: WorkoutView
    plan: dict[int, list[SlotView]]
    last: dict[int, LastView]  # by exercise


class TrainingRow(BaseModel):
    id: int
    title: str
    date: str
    iso: str
    effort: int | None
    note: str | None
    totals: TotalsView


class TrainingDetail(TrainingRow):
    sets: list[SetView]


class Open(BaseModel):
    id: int | None
    workout_id: int | None = None
    title: str | None = None


class StartIn(BaseModel):
    workout_id: int


class SetIn(BaseModel):
    item_id: int
    exercise_id: int
    set_no: int = Field(ge=1)
    reps: int
    weight: float | None = Field(default=None, description="kg; leave out for body weight")


class FinishIn(BaseModel):
    effort: int | None = Field(default=None, description="how hard it felt, 1 to 10")
    note: str | None = Field(default=None, max_length=500)


class Done(BaseModel):
    ok: bool = True
    message: str


def _sets(row: TrainingSession) -> list[SetView]:
    return [SetView.model_validate(s, from_attributes=True) for s in row.sets]


def _totals(row: TrainingSession) -> TotalsView:
    return TotalsView(**vars(service.totals(row)))


def _progress(db: Session, row: TrainingSession) -> dict:
    done = workouts_service.checks(db, row.workout) if row.workout else {}
    return {"sets": _sets(row), "totals": _totals(row), "done": done.get(clock.today(), [])}


def _live(db: Session, row: TrainingSession) -> Live:
    started = row.started_at if row.started_at.tzinfo else row.started_at.replace(tzinfo=UTC)
    return Live(
        id=row.id, started=started.isoformat(), **_progress(db, row),
        workout=workout_view(db, row.workout, worked_out=True),
        plan={
            item: [SlotView(**vars(slot)) for slot in slots]
            for item, slots in service.plan(row.workout).items()
        },
        last={
            exercise: LastView(date=format_jalali(last.day),
                               sets=[LastSet(weight=s.weight, reps=s.reps) for s in last.sets])
            for exercise, last in service.last_time(db, row).items()
        },
    )


def _row(row: TrainingSession) -> dict:
    return {
        "id": row.id, "title": row.title, "date": format_jalali(row.day),
        "iso": row.day.isoformat(), "effort": row.effort, "note": row.note,
        "totals": _totals(row),
    }


def _detail(row: TrainingSession) -> TrainingDetail:
    return TrainingDetail(**_row(row), sets=_sets(row))


@student.get("/training/open", response_model=Open, operation_id="me_training_open",
             summary="تمرین نیمه‌تمام من")
def open_training(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Open:
    """The workout that was started and not finished yet, if there is one."""
    row = service.open_one(db, person.id)
    return Open(id=row.id, workout_id=row.workout_id, title=row.title) if row else Open(id=None)


@student.post("/training", response_model=Live, operation_id="me_training_start",
              summary="شروع تمرین زنده")
def start(
    body: StartIn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Live:
    """Start training one of the programs, or go back to it when it is already running."""
    return _live(db, service.start(db, person, body.workout_id))


@student.get("/training", response_model=list[TrainingRow], operation_id="me_trainings",
             summary="تمرین‌های انجام‌شدهٔ من")
def mine(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> list[TrainingRow]:
    """Finished workouts, newest first."""
    return [TrainingRow(**_row(r)) for r in service.of_person(db, person.id)]


@student.get("/training/{training_id}", response_model=TrainingDetail,
             operation_id="me_training", summary="یک تمرین من با همهٔ ست‌ها")
def one(
    training_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> TrainingDetail:
    """Every set of one workout, with its totals."""
    return _detail(service.get(db, training_id, person.id))


@student.put("/training/{training_id}/sets", response_model=Progress,
             operation_id="me_training_set", summary="ثبت یک ست")
def log_set(
    training_id: int, body: SetIn, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Progress:
    """Log one set. The same item, exercise and set number again corrects it."""
    row = service.get(db, training_id, person.id)
    service.log_set(db, row, **body.model_dump())
    return Progress(**_progress(db, row))


@student.delete("/training/{training_id}/sets/{set_id}", response_model=Progress,
                operation_id="me_training_set_delete", summary="حذف یک ست")
def delete_set(
    training_id: int, set_id: int, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Progress:
    """Take back a set logged by mistake, while the workout is open."""
    row = service.get(db, training_id, person.id)
    service.remove_set(db, row, set_id)
    return Progress(**_progress(db, row))


@student.post("/training/{training_id}/finish", response_model=TrainingDetail,
              operation_id="me_training_finish", summary="پایان تمرین")
def finish(
    training_id: int, body: FinishIn, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> TrainingDetail:
    """Close the workout; a new best of an exercise becomes a personal record."""
    row = service.get(db, training_id, person.id)
    return _detail(service.finish(db, row, body.effort, body.note))


@student.delete("/training/{training_id}", response_model=Done,
                operation_id="me_training_discard", summary="کنار گذاشتن تمرین نیمه‌تمام")
def discard(
    training_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Done:
    """Throw away a running workout and its sets. A finished one stays."""
    service.discard(db, service.get(db, training_id, person.id))
    return Done(message=T.DISCARDED)


@admin.get("/students/{person_id}/training", response_model=list[TrainingDetail],
           operation_id="student_trainings", summary="تمرین‌های انجام‌شدهٔ یک ورزشکار")
def of_student(person_id: int, db: Session = Depends(get_db)) -> list[TrainingDetail]:
    """What the athlete really lifted, set by set, newest workout first (up to 30)."""
    return [_detail(r) for r in service.of_person(db, person_id, limit=30)]
