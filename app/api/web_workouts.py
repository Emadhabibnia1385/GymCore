"""The program builder on the web: the exercise bank, built programs, and their sending.

The coach's routes need an admin. A student reads a program only once it was sent to
them; an exercise's picture is the coach's teaching material, open to any signed-in person.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, current_session, pdf_response, require_admin
from app.copy import workouts_texts as W
from app.core import clock
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import Exercise, ExerciseRecord, Person, Role, WebSession, Workout, WorkoutSection
from app.services import exercises as exercises_service
from app.services import pictures, workout_pdf
from app.services import records as records_service
from app.services import workouts as workouts_service

admin = APIRouter(prefix="/api/admin", tags=["workouts"], dependencies=[Depends(require_admin)])
public = APIRouter(prefix="/api", tags=["workouts"])


class Saved(BaseModel):
    ok: bool = True
    message: str


# --- exercises ---


class ExerciseView(BaseModel):
    id: int
    name: str
    image: int  # the picture's version; 0 means none
    active: bool
    used: int = 0
    moving: bool
    own_start: int  # versions of the coach's own pictures; 0: cut from the moving one
    own_peak: int
    muscles: list[str]
    equipment: list[str]


class ExerciseIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    muscles: list[str] = Field(default=[], max_length=20)
    equipment: list[str] = Field(default=[], max_length=20)


class ExercisePatch(BaseModel):
    name: str | None = Field(default=None, max_length=150)
    active: bool | None = None
    muscles: list[str] | None = Field(default=None, max_length=20)
    equipment: list[str] | None = Field(default=None, max_length=20)


def _exercise(row: Exercise, used: int = 0) -> ExerciseView:
    return ExerciseView(
        id=row.id, name=row.name, image=row.image_version, active=row.active, used=used,
        own_start=row.own_start, own_peak=row.own_peak, moving=row.moving,
        muscles=row.muscles.split(), equipment=row.equipment.split(),
    )


@admin.get("/exercises", response_model=list[ExerciseView], operation_id="exercises_list")
def list_exercises(
    q: str | None = Query(default=None, max_length=60),
    muscle: str | None = Query(default=None, description=", ".join(exercises_service.MUSCLES)),
    equipment: str | None = Query(
        default=None, description=", ".join(exercises_service.EQUIPMENT)
    ),
    limit: int | None = Query(default=None, ge=1, le=5000), db: Session = Depends(get_db),
) -> list[ExerciseView]:
    used = exercises_service.usage(db)
    found = exercises_service.search(db, q or "", muscle, equipment)[:limit]
    return [_exercise(e, used.get(e.id, 0)) for e in found]


@admin.post("/exercises", response_model=ExerciseView, operation_id="exercise_create")
def create_exercise(body: ExerciseIn, db: Session = Depends(get_db)) -> ExerciseView:
    return _exercise(exercises_service.create(db, body.name, body.muscles, body.equipment))


@admin.patch("/exercises/{exercise_id}", response_model=ExerciseView, operation_id="exercise_edit")
def edit_exercise(
    exercise_id: int, body: ExercisePatch, db: Session = Depends(get_db)
) -> ExerciseView:
    return _exercise(exercises_service.update(db, exercise_id, **body.model_dump()))


@admin.delete("/exercises/{exercise_id}", response_model=Saved, operation_id="exercise_delete")
def delete_exercise(exercise_id: int, db: Session = Depends(get_db)) -> Saved:
    exercises_service.delete(db, exercise_id)
    return Saved(message="حرکت حذف شد.")


@admin.post(
    "/exercises/{exercise_id}/image", response_model=ExerciseView, operation_id="exercise_image_set"
)
def set_exercise_image(
    exercise_id: int, file: UploadFile = File(), db: Session = Depends(get_db)
) -> ExerciseView:
    content = file.file.read(pictures.MAX_BYTES + 1)
    return _exercise(exercises_service.set_image(db, exercise_id, content))


End = Literal["start", "peak"]


@admin.post(
    "/exercises/{exercise_id}/ends/{end}", response_model=ExerciseView,
    operation_id="exercise_end_set",
)
def set_exercise_end(
    exercise_id: int, end: End, file: UploadFile = File(), db: Session = Depends(get_db)
) -> ExerciseView:
    content = file.file.read(pictures.MAX_BYTES + 1)
    return _exercise(exercises_service.set_end(db, exercise_id, end, content))


@admin.delete(
    "/exercises/{exercise_id}/ends/{end}", response_model=ExerciseView,
    operation_id="exercise_end_clear",
)
def clear_exercise_end(exercise_id: int, end: End, db: Session = Depends(get_db)) -> ExerciseView:
    return _exercise(exercises_service.clear_end(db, exercise_id, end))


@admin.get("/exercises/{exercise_id}/ends/{end}", operation_id="exercise_end")
def exercise_end(exercise_id: int, end: End, db: Session = Depends(get_db)) -> FileResponse:
    path = exercises_service.ends(exercises_service.get(db, exercise_id)).get(end)
    if path is None:
        raise HTTPException(status_code=404, detail="عکسی نیست")
    return FileResponse(path, media_type="image/webp", headers=_KEPT)


_KEPT = {"Cache-Control": "private, max-age=604800"}


def _image(exercise: Exercise, small: bool = False) -> FileResponse:
    path = exercises_service.path_of(exercise.id)
    if not exercise.image_version or not path.is_file():
        raise HTTPException(status_code=404, detail="عکسی نیست")
    if small:
        path = exercises_service.small_path(exercise)
    return FileResponse(path, media_type="image/webp", headers=_KEPT)


@public.get("/exercises/{exercise_id}/image", operation_id="exercise_image")
def exercise_image(
    exercise_id: int, small: bool = False,
    _: WebSession = Depends(current_session), db: Session = Depends(get_db),
) -> FileResponse:
    exercise = exercises_service.get(db, exercise_id)
    db.close()  # a slow phone must not hold the database while it downloads
    return _image(exercise, small)


# --- workouts ---

_Short = Field(default=None, max_length=60)


class SetLine(BaseModel):
    intensity: str | None = _Short
    sets: str | None = _Short
    reps: str | None = _Short
    weight: str | None = _Short
    tempo: str | None = _Short
    rest: str | None = _Short


class ItemIn(BaseModel):
    id: int | None = None
    section: WorkoutSection
    exercise_id: int | None = None
    pair_id: int | None = None
    name: str | None = Field(default=None, max_length=150)
    amount: str | None = _Short
    pair_amount: str | None = _Short
    speed: str | None = _Short
    one_rm: str | None = _Short
    note: str | None = Field(default=None, max_length=1500)
    sets: list[SetLine] = Field(default_factory=list, max_length=workouts_service.MAX_SETS)


class WorkoutIn(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    program_date: date
    rest_between: str | None = _Short
    note: str | None = Field(default=None, max_length=3000)
    items: list[ItemIn] = Field(default_factory=list, max_length=workouts_service.MAX_ITEMS)


class WorkoutNew(BaseModel):
    person_id: int
    title: str = Field(min_length=1, max_length=150)
    program_date: date | None = None


class CopyIn(BaseModel):
    person_id: int


class ItemOut(BaseModel):
    id: int
    section: WorkoutSection
    exercise: ExerciseView | None
    pair: ExerciseView | None
    name: str | None
    amount: str | None
    pair_amount: str | None
    speed: str | None
    one_rm: str | None
    note: str | None
    sets: list[SetLine]


class DayDone(BaseModel):
    date: str
    iso: str
    done: list[int]


class WorkoutRow(BaseModel):
    id: int
    person_id: int
    person_name: str
    title: str
    date: str
    iso: str
    sent: bool
    items: int


class WorkoutView(WorkoutRow):
    rest_between: str | None
    note: str | None
    item_list: list[ItemOut]
    today: str
    days: list[DayDone]  # what the student ticked, newest day first


class Sent(BaseModel):
    accounts: int
    message: str


def _row(workout: Workout, items: int) -> dict:
    return {
        "id": workout.id, "person_id": workout.person_id, "person_name": workout.person.name,
        "title": workout.title, "date": format_jalali(workout.program_date),
        "iso": workout.program_date.isoformat(), "sent": workouts_service.is_sent(workout),
        "items": items,
    }


def workout_view(db: Session, workout: Workout, worked_out: bool = False) -> WorkoutView:
    """`worked_out` fills in the 1RM and weights the coach left to the student's records;
    the builder gets them empty, so saving never freezes them."""
    known = records_service.Figures(workout) if worked_out else None
    return WorkoutView(
        today=clock.today().isoformat(),
        days=[
            DayDone(date=format_jalali(day), iso=day.isoformat(), done=done)
            for day, done in workouts_service.checks(db, workout).items()
        ],
        **_row(workout, len(workout.items)), rest_between=workout.rest_between, note=workout.note,
        item_list=[
            ItemOut(
                id=i.id, section=i.section, exercise=_exercise(i.exercise) if i.exercise else None,
                pair=_exercise(i.pair) if i.pair else None, name=i.name, amount=i.amount,
                pair_amount=i.pair_amount, speed=i.speed, note=i.note,
                one_rm=known.one_rm(i) if known else i.one_rm,
                sets=[
                    SetLine(**{
                        **{key: getattr(s, key) for key in workouts_service.SET_FIELDS},
                        **({"weight": known.weight(i, s)} if known else {}),
                    })
                    for s in i.sets
                ],
            )
            for i in workout.items
        ],
    )


def _by(session: WebSession) -> str:
    return str(session.telegram_user_id or f"web:{session.person_id}")


@admin.get("/workouts", response_model=list[WorkoutRow], operation_id="workouts_list")
def list_workouts(person_id: int | None = None, db: Session = Depends(get_db)) -> list[WorkoutRow]:
    counts = workouts_service.item_counts(db)
    return [
        WorkoutRow(**_row(w, counts.get(w.id, 0)))
        for w in workouts_service.list_workouts(db, person_id)
    ]


@admin.post("/workouts", response_model=WorkoutView, operation_id="workout_create")
def create_workout(
    body: WorkoutNew, session: WebSession = Depends(require_admin), db: Session = Depends(get_db)
) -> WorkoutView:
    return workout_view(
        db, workouts_service.create(db, body.person_id, body.title, body.program_date, _by(session))
    )


@admin.get("/workouts/{workout_id}", response_model=WorkoutView, operation_id="workout_get")
def get_workout(workout_id: int, db: Session = Depends(get_db)) -> WorkoutView:
    return workout_view(db, workouts_service.get(db, workout_id))


@admin.put("/workouts/{workout_id}", response_model=WorkoutView, operation_id="workout_save")
def save_workout(workout_id: int, body: WorkoutIn, db: Session = Depends(get_db)) -> WorkoutView:
    items = [
        workouts_service.ItemDraft(
            **item.model_dump(exclude={"sets"}), sets=[s.model_dump() for s in item.sets]
        )
        for item in body.items
    ]
    return workout_view(
        db, workouts_service.save(
            db, workout_id, body.title, body.program_date, body.rest_between, body.note, items
        )
    )


@admin.post("/workouts/{workout_id}/copy", response_model=WorkoutView, operation_id="workout_copy")
def copy_workout(
    workout_id: int, body: CopyIn, session: WebSession = Depends(require_admin),
    db: Session = Depends(get_db),
) -> WorkoutView:
    copy = workouts_service.duplicate(db, workout_id, body.person_id, _by(session))
    return workout_view(db, copy)


@admin.post("/workouts/{workout_id}/send", response_model=Sent, operation_id="workout_send")
def send_workout(
    workout_id: int, session: WebSession = Depends(require_admin), db: Session = Depends(get_db)
) -> Sent:
    accounts = workouts_service.send(db, workout_id, _by(session))
    where = (
        "در صفحهٔ ورزشکار قرار گرفت و به پی‌وی او هم فرستاده می‌شود."
        if accounts else
        "در صفحهٔ ورزشکار قرار گرفت؛ او هنوز ربات را استارت نکرده و پیامی نمی‌گیرد."
    )
    return Sent(accounts=accounts, message=f"برنامه {where}")


@admin.post("/workouts/{workout_id}/unsend", response_model=Saved, operation_id="workout_unsend")
def unsend_workout(workout_id: int, db: Session = Depends(get_db)) -> Saved:
    workouts_service.unsend(db, workout_id)
    return Saved(message="برنامه از صفحهٔ ورزشکار برداشته شد.")


@admin.delete("/workouts/{workout_id}", response_model=Saved, operation_id="workout_delete")
def delete_workout(workout_id: int, db: Session = Depends(get_db)) -> Saved:
    workouts_service.delete(db, workout_id)
    return Saved(message="برنامه حذف شد.")


def _pdf(workout: Workout) -> Response:
    return pdf_response(workout_pdf.render(workout), workout_pdf.filename(workout))


@admin.get("/workouts/{workout_id}/pdf", operation_id="workout_pdf")
def workout_file(workout_id: int, db: Session = Depends(get_db)) -> Response:
    return _pdf(workouts_service.get(db, workout_id))


# --- the link on the PDF: the program with its moving pictures, no sign-in ---


class SharedWorkout(BaseModel):
    """What the PDF says and no more: the student is not named here."""

    title: str
    date: str
    rest_between: str | None
    note: str | None
    item_list: list[ItemOut]


def _shared(db: Session, code: str) -> Workout:
    workout = workouts_service.open_by_code(db, code)
    if workout is None:
        raise HTTPException(status_code=404, detail=W.SHARE_GONE)
    return workout


@public.get("/shared/workouts/{code}", response_model=SharedWorkout, operation_id="shared_workout")
def shared_workout(code: str, response: Response, db: Session = Depends(get_db)) -> SharedWorkout:
    response.headers["X-Robots-Tag"] = "noindex"
    response.headers["Cache-Control"] = "no-store"
    view = workout_view(db, _shared(db, code), worked_out=True)
    return SharedWorkout(**view.model_dump(include=set(SharedWorkout.model_fields)))


@public.get("/shared/workouts/{code}/exercises/{exercise_id}/image", operation_id="shared_image")
def shared_image(code: str, exercise_id: int, db: Session = Depends(get_db)) -> FileResponse:
    if exercise_id not in workouts_service.exercise_ids(_shared(db, code)):
        raise HTTPException(status_code=404, detail="عکسی نیست")
    exercise = exercises_service.get(db, exercise_id)
    db.close()  # a slow phone must not hold the database while it downloads
    return _image(exercise)


def _mine(db: Session, workout_id: int, person: Person) -> Workout:
    workout = workouts_service.open_for(db, workout_id, person.id)
    if workout is None:
        raise HTTPException(status_code=404, detail="موردی پیدا نشد")
    return workout


class TickIn(BaseModel):
    item_id: int
    done: bool


@public.put("/me/workouts/{workout_id}/tick", response_model=WorkoutView, operation_id="me_tick")
def tick(
    workout_id: int, body: TickIn, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> WorkoutView:
    workout = _mine(db, workout_id, person)
    workouts_service.tick(db, workout, body.item_id, body.done)
    return workout_view(db, workout, worked_out=True)


@public.get("/me/workouts/{workout_id}/pdf", operation_id="me_workout_pdf")
def my_workout_file(
    workout_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Response:
    return _pdf(_mine(db, workout_id, person))


@public.get("/me/workouts/{workout_id}", response_model=WorkoutView, operation_id="me_workout")
def my_workout(
    workout_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> WorkoutView:
    return workout_view(db, _mine(db, workout_id, person), worked_out=True)


# --- records ---


class RecordIn(BaseModel):
    exercise_id: int
    weight: float
    reps: int
    recorded_on: date | None = None


class RecordView(BaseModel):
    id: int
    exercise_id: int
    exercise: str
    weight: float
    reps: int
    one_rm: float
    date: str
    by_student: bool


def _record(row: ExerciseRecord) -> RecordView:
    return RecordView(
        id=row.id, exercise_id=row.exercise_id, exercise=row.exercise.name, weight=row.weight,
        reps=row.reps, one_rm=round(records_service.one_rm(row.weight, row.reps), 1),
        date=format_jalali(row.recorded_on), by_student=row.by_student,
    )


@admin.get(
    "/students/{person_id}/records", response_model=list[RecordView], operation_id="records_list"
)
def list_records(person_id: int, db: Session = Depends(get_db)) -> list[RecordView]:
    return [_record(r) for r in records_service.history(db, person_id)]


@admin.post(
    "/students/{person_id}/records", response_model=RecordView, operation_id="record_add"
)
def add_record(person_id: int, body: RecordIn, db: Session = Depends(get_db)) -> RecordView:
    person = db.get(Person, person_id)
    if person is None or person.role != Role.CLIENT:
        raise HTTPException(status_code=404, detail="موردی پیدا نشد")
    return _record(records_service.add(db, person_id, **body.model_dump()))


@admin.delete("/records/{record_id}", response_model=Saved, operation_id="record_delete")
def delete_record(record_id: int, db: Session = Depends(get_db)) -> Saved:
    records_service.delete(db, record_id)
    return Saved(message=W.RECORD_DELETED)


@public.get("/me/records", response_model=list[RecordView], operation_id="me_records")
def my_records(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> list[RecordView]:
    return [_record(r) for r in records_service.history(db, person.id)]


@public.post("/me/records", response_model=RecordView, operation_id="me_record_add")
def add_my_record(
    body: RecordIn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> RecordView:
    return _record(records_service.add(db, person.id, **body.model_dump(), by_student=True))
