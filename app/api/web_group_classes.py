"""Group classes and the check-in code on the web."""

from __future__ import annotations

import io
from datetime import date, timedelta

import segno
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.copy import group_class_texts as T
from app.core import clock
from app.core.config import get_settings
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import GroupClass, Person
from app.services import door
from app.services import group_classes as service
from app.services.schedule import weekday_name

admin = APIRouter(prefix="/api/admin", tags=["group classes"],
                  dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me", tags=["group classes"])

AHEAD = 28  # days an athlete sees


class ClassBase(BaseModel):
    id: int
    title: str
    place: str | None
    note: str | None
    iso: str
    date: str
    weekday: str
    start: str
    minutes: int
    capacity: int
    booked: int
    waiting: int
    cancel_hours: int
    cancelled: bool
    started: bool


class MyClass(ClassBase):
    mine: str | None  # BOOKED · WAITING
    queue: int | None  # the athlete's turn in the waiting list
    may_cancel: bool
    came: bool


class Guest(BaseModel):
    person_id: int
    name: str
    came: bool


class ClassView(ClassBase):
    guests: list[Guest]
    queue: list[Guest]


class ClassIn(BaseModel):
    title: str = Field(max_length=200)
    day: date
    start: str = Field(max_length=10, description="18:30")
    minutes: int = 60
    capacity: int
    cancel_hours: int = Field(default=3, description="a place may be given back until then")
    place: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=500)


class ClassNew(ClassIn):
    weeks: int = Field(default=1, description="repeat it on this weekday, up to 26 weeks")


class CameIn(BaseModel):
    came: bool


class Answer(BaseModel):
    message: str
    row: MyClass


class Done(BaseModel):
    ok: bool = True
    message: str


class DoorCode(BaseModel):
    code: str
    left: int  # seconds until it changes
    qr: str  # SVG


class DoorIn(BaseModel):
    code: str = Field(max_length=20)


class ArrivalView(BaseModel):
    title: str
    time: str
    again: bool
    note: str | None


def _base(row: GroupClass) -> dict:
    return {
        **{key: getattr(row, key) for key in (
            "id", "title", "place", "note", "start", "minutes", "capacity", "cancel_hours",
            "cancelled")},
        "iso": row.day.isoformat(), "date": format_jalali(row.day),
        "weekday": weekday_name(row.day), "booked": len(service.booked(row)),
        "waiting": len(service.waiting(row)),
        "started": service.starts_at(row) <= clock.local_now(),
    }


def _mine(row: GroupClass, person_id: int) -> MyClass:
    booking = service.of(row, person_id)
    return MyClass(
        **_base(row), mine=booking.status.value if booking else None,
        queue=service.place_in_queue(row, person_id),
        may_cancel=booking is not None and service.may_cancel(row, booking),
        came=booking is not None and booking.attended_at is not None,
    )


def _view(row: GroupClass) -> ClassView:
    return ClassView(**_base(row), **{
        name: [Guest(person_id=b.person_id, name=b.person.name, came=b.attended_at is not None)
               for b in rows]
        for name, rows in (("guests", service.booked(row)), ("queue", service.waiting(row)))
    })


# --- the athlete ---


@student.get("/group-classes", response_model=list[MyClass], operation_id="me_group_classes",
             summary="کلاس‌های گروهی")
def classes(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> list[MyClass]:
    """The next four weeks, with the athlete's own place or turn in each."""
    today = clock.today()
    rows = service.between(db, today, today + timedelta(days=AHEAD))
    return [_mine(r, person.id) for r in rows if not r.cancelled or service.of(r, person.id)]


@student.post("/group-classes/{class_id}/book", response_model=Answer,
              operation_id="me_group_class_book", summary="رزرو کلاس گروهی")
def book(
    class_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Answer:
    """Book a place, or join the waiting list when it is full. It takes no session of a course."""
    row = _mine(service.book(db, class_id, person), person.id)
    return Answer(message=T.QUEUED.format(n=row.queue) if row.queue else T.BOOKED, row=row)


@student.post("/group-classes/{class_id}/cancel", response_model=Answer,
              operation_id="me_group_class_cancel", summary="لغو رزرو کلاس گروهی")
def give_back(
    class_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Answer:
    """Give a place back in time; the first one waiting gets it."""
    row = service.give_back(db, class_id, person.id)
    return Answer(message=T.GAVE_BACK, row=_mine(row, person.id))


@student.post("/door", response_model=list[ArrivalView], operation_id="me_door")
def arrive(
    body: DoorIn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> list[ArrivalView]:
    return [ArrivalView(**vars(a)) for a in door.arrive(db, person, body.code)]


# --- the coach ---


@admin.get("/group-classes", response_model=list[ClassView], operation_id="group_classes_list",
           summary="کلاس‌های گروهی و رزروها")
def list_classes(
    first: date | None = None, last: date | None = None, db: Session = Depends(get_db)
) -> list[ClassView]:
    """Classes between two days (the next four weeks when left out), with who booked and waits."""
    first = first or clock.today()
    last = min(last or first + timedelta(days=AHEAD), first + timedelta(days=100))
    return [_view(r) for r in service.between(db, first, last)]


@admin.post("/group-classes", response_model=Done, operation_id="group_class_create",
            summary="ساخت کلاس گروهی")
def create(body: ClassNew, db: Session = Depends(get_db)) -> Done:
    """One class, or the same one every week for `weeks` weeks."""
    service.create(db, **body.model_dump())
    return Done(message="")


@admin.put("/group-classes/{class_id}", response_model=ClassView, operation_id="group_class_edit",
           summary="ویرایش کلاس گروهی")
def edit(class_id: int, body: ClassIn, db: Session = Depends(get_db)) -> ClassView:
    """Those who booked are told when the time changes; more places go to the waiting list."""
    return _view(service.edit(db, class_id, **body.model_dump()))


@admin.post("/group-classes/{class_id}/call-off", response_model=ClassView,
            operation_id="group_class_call_off", summary="لغو کلاس گروهی")
def call_off(class_id: int, db: Session = Depends(get_db)) -> ClassView:
    """Cancel the class; everyone who booked or waits is told in their bots."""
    return _view(service.call_off(db, class_id))


@admin.delete("/group-classes/{class_id}", response_model=Done, operation_id="group_class_delete",
              summary="حذف کلاس گروهی")
def delete(class_id: int, db: Session = Depends(get_db)) -> Done:
    """Only a class nobody has booked; call it off otherwise."""
    service.delete(db, class_id)
    return Done(message=T.DELETED)


@admin.put("/group-classes/{class_id}/guests/{person_id}", response_model=ClassView,
           operation_id="group_class_came", summary="حضور در کلاس گروهی")
def came(
    class_id: int, person_id: int, body: CameIn, db: Session = Depends(get_db)
) -> ClassView:
    """Record that someone who booked came, or did not."""
    return _view(service.set_attended(db, class_id, person_id, body.came))


@admin.delete("/group-classes/{class_id}/guests/{person_id}", response_model=ClassView,
              operation_id="group_class_guest_remove", summary="لغو رزرو یک ورزشکار")
def remove_guest(class_id: int, person_id: int, db: Session = Depends(get_db)) -> ClassView:
    """Take an athlete out of a class or its waiting list; the next one waiting gets the place."""
    return _view(service.give_back(db, class_id, person_id, by_coach=True))


@admin.get("/door", response_model=DoorCode, operation_id="door_code")
def door_code(db: Session = Depends(get_db)) -> DoorCode:
    code, left = door.current(db)
    base = get_settings().app_base_url.rstrip("/")
    picture = io.BytesIO()
    segno.make(f"{base}/door?code={code}" if base else code, error="m", micro=False).save(
        picture, kind="svg", scale=8, border=2, xmldecl=False, light="#fff", omitsize=True,
    )
    return DoorCode(code=code, left=left, qr=picture.getvalue().decode())
