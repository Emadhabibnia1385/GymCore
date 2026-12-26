"""Body profile, measurements and progress photos.

The coach reads and writes any student's; a student reads their own. A photo is never on a
public URL and is not cached by anything but the browser that was allowed to see it.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import BodyMeasurement, Gender, Person, Role
from app.services import body as body_service
from app.services import pictures

admin = APIRouter(prefix="/api/admin", tags=["body"], dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me", tags=["body"])


class ProfileIn(BaseModel):
    gender: Gender | None = None
    birth_date: date | None = None
    height_cm: float | None = None
    job: str | None = Field(default=None, max_length=150)
    goal: str | None = Field(default=None, max_length=300)
    injuries: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=3000)


class ProfileView(ProfileIn):
    age: int | None = None


class Sizes(BaseModel):
    weight: float | None = None
    chest: float | None = None
    waist: float | None = None
    abdomen: float | None = None
    hip: float | None = None
    thigh: float | None = None
    calf: float | None = None
    biceps: float | None = None
    wrist: float | None = None
    neck: float | None = None
    shoulder: float | None = None
    forearm: float | None = None
    body_fat: float | None = None


class MeasurementIn(Sizes):
    measured_on: date


class PhotoView(BaseModel):
    slot: int
    version: str  # changes with the file, so a browser refetches


class MeasurementView(Sizes):
    id: int
    date: str
    iso: str
    photos: list[PhotoView]
    by_student: bool = False


class Progress(BaseModel):
    name: str
    profile: ProfileView
    measurements: list[MeasurementView]  # oldest first


class Saved(BaseModel):
    ok: bool = True
    message: str


def _measurement(row: BodyMeasurement) -> MeasurementView:
    return MeasurementView(
        id=row.id, date=format_jalali(row.measured_on), iso=row.measured_on.isoformat(),
        by_student=row.by_student,
        photos=[PhotoView(slot=p.slot, version=p.file[:8]) for p in row.photos],
        **{key: getattr(row, key) for key in body_service.SIZES},
    )


def _progress(db: Session, person: Person) -> Progress:
    person_id = person.id
    row = body_service.profile(db, person_id)
    fields = {key: getattr(row, key, None) for key in ProfileIn.model_fields}
    return Progress(
        name=person.name,
        profile=ProfileView(**fields, age=body_service.age(fields["birth_date"])),
        measurements=[_measurement(m) for m in body_service.measurements(db, person_id)],
    )


def _photo(row: BodyMeasurement, slot: int) -> FileResponse:
    return FileResponse(
        body_service.path_of(body_service.find_photo(row, slot)), media_type="image/webp",
        headers={"Cache-Control": "private, no-cache"},
    )


def _student(db: Session, person_id: int) -> Person:
    person = db.get(Person, person_id)
    if person is None or person.role != Role.CLIENT:
        raise HTTPException(status_code=404, detail="موردی پیدا نشد")
    return person


@admin.get("/students/{person_id}/body", response_model=Progress, operation_id="body_get")
def get_body(person_id: int, db: Session = Depends(get_db)) -> Progress:
    return _progress(db, _student(db, person_id))


@admin.put("/students/{person_id}/body", response_model=Progress, operation_id="body_save")
def save_body(person_id: int, body: ProfileIn, db: Session = Depends(get_db)) -> Progress:
    person = _student(db, person_id)
    body_service.save_profile(db, person.id, **body.model_dump())
    return _progress(db, person)


@admin.post(
    "/students/{person_id}/measurements", response_model=MeasurementView,
    operation_id="measurement_add",
)
def add_measurement(
    person_id: int, body: MeasurementIn, db: Session = Depends(get_db)
) -> MeasurementView:
    sizes = body.model_dump(exclude={"measured_on"})
    return _measurement(
        body_service.save_measurement(db, _student(db, person_id).id, body.measured_on, sizes)
    )


@admin.put(
    "/measurements/{measurement_id}", response_model=MeasurementView,
    operation_id="measurement_edit",
)
def edit_measurement(
    measurement_id: int, body: MeasurementIn, db: Session = Depends(get_db)
) -> MeasurementView:
    row = body_service.get(db, measurement_id)
    sizes = body.model_dump(exclude={"measured_on"})
    return _measurement(
        body_service.save_measurement(db, row.person_id, body.measured_on, sizes, row.id)
    )


@admin.delete(
    "/measurements/{measurement_id}", response_model=Saved, operation_id="measurement_delete"
)
def delete_measurement(measurement_id: int, db: Session = Depends(get_db)) -> Saved:
    body_service.delete_measurement(db, measurement_id)
    return Saved(message="اندازه‌گیری حذف شد.")


@admin.get("/measurements/{measurement_id}/photos/{slot}", operation_id="body_photo")
def body_photo(measurement_id: int, slot: int, db: Session = Depends(get_db)) -> FileResponse:
    return _photo(body_service.get(db, measurement_id), slot)


@admin.post(
    "/measurements/{measurement_id}/photos/{slot}", response_model=MeasurementView,
    operation_id="body_photo_set",
)
def set_body_photo(
    measurement_id: int, slot: int, file: UploadFile = File(), db: Session = Depends(get_db)
) -> MeasurementView:
    content = file.file.read(pictures.MAX_BYTES + 1)
    return _measurement(body_service.set_photo(db, measurement_id, slot, content))


@admin.delete(
    "/measurements/{measurement_id}/photos/{slot}", response_model=MeasurementView,
    operation_id="body_photo_remove",
)
def remove_body_photo(
    measurement_id: int, slot: int, db: Session = Depends(get_db)
) -> MeasurementView:
    return _measurement(body_service.remove_photo(db, measurement_id, slot))


@student.get("/body", response_model=Progress, operation_id="me_body")
def my_body(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Progress:
    return _progress(db, person)


@student.get("/measurements/{measurement_id}/photos/{slot}", operation_id="me_body_photo")
def my_body_photo(
    measurement_id: int, slot: int,
    person: Person = Depends(current_person), db: Session = Depends(get_db),
) -> FileResponse:
    row = db.get(BodyMeasurement, measurement_id)
    if row is None or row.person_id != person.id:
        raise HTTPException(status_code=404, detail="موردی پیدا نشد")
    return _photo(row, slot)
