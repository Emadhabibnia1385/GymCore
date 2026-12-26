"""Daily habits and challenges on the web."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.copy import habit_texts as T
from app.core import clock
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import Challenge, ChallengeMetric, Habit, HabitKind, Person, Role
from app.services import challenges as challenges_service
from app.services import habits as service

admin = APIRouter(prefix="/api/admin", tags=["habits"], dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me", tags=["habits"])

SHOWN_DAYS = 14


class HabitView(BaseModel):
    id: int
    kind: HabitKind
    title: str
    unit: str | None
    target: int
    most: int  # what one day can hold
    by_coach: bool
    today: int
    yesterday: int


class HabitDay(BaseModel):
    iso: str
    date: str
    done: int
    total: int


class Badge(BaseModel):
    days: int
    earned: bool


class Habits(BaseModel):
    on: bool
    habits: list[HabitView]
    days: list[HabitDay]  # the last two weeks, oldest first
    streak: int
    best: int
    badges: list[Badge]


class PresetView(BaseModel):
    kind: HabitKind
    title: str
    unit: str
    target: int
    most: int


class HabitIn(BaseModel):
    kind: HabitKind
    target: int | None = Field(default=None, description="left out: the usual one")
    title: str | None = Field(default=None, max_length=200, description="for CUSTOM only")
    unit: str | None = Field(default=None, max_length=50, description="for CUSTOM only")


class LogIn(BaseModel):
    amount: int = Field(description="the whole day's amount, not what is added")
    day: date | None = Field(default=None, description="today, or yesterday")


class RankView(BaseModel):
    place: int
    name: str
    score: int
    reached: bool
    me: bool


class ChallengeView(BaseModel):
    id: int
    title: str
    description: str | None
    metric: ChallengeMetric
    goal: int | None
    starts: str
    ends: str
    starts_iso: str
    ends_iso: str
    state: str  # coming · running · over
    joined: bool
    members: int
    table: list[RankView]


class ChallengeIn(BaseModel):
    title: str = Field(max_length=200)
    metric: ChallengeMetric
    starts_on: date
    ends_on: date
    goal: int | None = None
    description: str | None = Field(default=None, max_length=500)


class Challenges(BaseModel):
    on: bool
    rows: list[ChallengeView]


class SwitchIn(BaseModel):
    on: bool


class Done(BaseModel):
    ok: bool = True
    message: str


def _habits(db: Session, person_id: int) -> Habits:
    rows, today = service.of_person(db, person_id), clock.today()
    now = service.today_amounts(db, rows, today)
    before = service.today_amounts(db, rows, today - timedelta(days=1))
    days = service.history(db, person_id)
    streak = service.streak(days)
    return Habits(
        on=service.is_on(db),
        habits=[_habit(h, now.get(h.id, 0), before.get(h.id, 0)) for h in rows],
        days=[HabitDay(iso=d.day.isoformat(), date=format_jalali(d.day), done=d.done,
                       total=d.total) for d in days[-SHOWN_DAYS:]],
        streak=streak.now, best=streak.best,
        badges=[Badge(days=n, earned=streak.best >= n) for n in service.BADGES],
    )


def _habit(h: Habit, today: int, yesterday: int) -> HabitView:
    return HabitView(
        id=h.id, kind=h.kind, title=h.title, unit=h.unit, target=h.target, most=service.most(h),
        by_coach=h.by_coach, today=today, yesterday=yesterday,
    )


def _challenge(db: Session, row: Challenge, person_id: int | None) -> ChallengeView:
    """Names are for those who joined, and so agreed to be named beside the others."""
    today = clock.today()
    joined = any(m.person_id == person_id for m in row.members)
    table = challenges_service.table(db, row) if joined or person_id is None else []
    return ChallengeView(
        id=row.id, title=row.title, description=row.description, metric=row.metric,
        goal=row.goal, starts=format_jalali(row.starts_on), ends=format_jalali(row.ends_on),
        starts_iso=row.starts_on.isoformat(), ends_iso=row.ends_on.isoformat(),
        state="coming" if today < row.starts_on else "over" if today > row.ends_on else "running",
        joined=joined, members=len(row.members),
        table=[RankView(place=r.place, name=r.person.name, score=r.score, reached=r.reached,
                        me=r.person.id == person_id) for r in table],
    )


def _open(db: Session) -> None:
    if not service.is_on(db):
        raise HTTPException(status_code=404, detail=T.OFF)


def _student(db: Session, person_id: int) -> Person:
    person = db.get(Person, person_id)
    if person is None or person.role != Role.CLIENT:
        raise HTTPException(status_code=404, detail="ورزشکار پیدا نشد")
    return person


# --- the athlete ---


@student.get("/habits", response_model=Habits, operation_id="me_habits",
             summary="عادت‌های روزانهٔ من")
def my_habits(person: Person = Depends(current_person), db: Session = Depends(get_db)) -> Habits:
    """Today's habits, the last two weeks, and the days in a row."""
    return _habits(db, person.id)


@student.get("/habits/presets", response_model=list[PresetView], operation_id="me_habit_presets",
             summary="عادت‌های آماده")
def presets(_: Person = Depends(current_person)) -> list[PresetView]:
    """Ready habits with a usual target. Food, sleep and energy are asked in the weekly report."""
    return [PresetView(kind=HabitKind(kind), title=title, unit=unit, target=target, most=most)
            for kind, (title, unit, target, most) in T.PRESETS.items()]


@student.post("/habits", response_model=Habits, operation_id="me_habit_add",
              summary="افزودن عادت")
def add_mine(
    body: HabitIn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Habits:
    """Add a ready habit, or one of their own (CUSTOM, with a title)."""
    _open(db)
    service.add(db, person, **body.model_dump())
    return _habits(db, person.id)


@student.put("/habits/{habit_id}/log", response_model=Habits, operation_id="me_habit_log",
             summary="ثبت عادت امروز")
def log(
    habit_id: int, body: LogIn, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Habits:
    """Write the day's whole amount; again replaces it."""
    _open(db)
    service.log(db, person.id, habit_id, body.amount, body.day)
    return _habits(db, person.id)


@student.delete("/habits/{habit_id}", response_model=Habits, operation_id="me_habit_remove",
                summary="برداشتن عادت")
def remove_mine(
    habit_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Habits:
    """Put one of their own habits away; its past days still count."""
    service.remove(db, person.id, habit_id)
    return _habits(db, person.id)


@student.get("/challenges", response_model=Challenges, operation_id="me_challenges",
             summary="چالش‌ها")
def my_challenges(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Challenges:
    """Open challenges, with the table of those the athlete takes part in."""
    on = service.is_on(db)
    rows = challenges_service.for_athletes(db, person.id) if on else []
    return Challenges(on=on, rows=[_challenge(db, c, person.id) for c in rows])


@student.post("/challenges/{challenge_id}/join", response_model=Challenges,
              operation_id="me_challenge_join", summary="شرکت در چالش")
def join(
    challenge_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Challenges:
    """Take part. Their name and score are then seen by the others who take part."""
    _open(db)
    challenges_service.join(db, challenge_id, _student(db, person.id))
    return my_challenges(person, db)


@student.post("/challenges/{challenge_id}/leave", response_model=Challenges,
              operation_id="me_challenge_leave", summary="انصراف از چالش")
def leave(
    challenge_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Challenges:
    """Leave a challenge, and its table."""
    challenges_service.leave(db, challenge_id, person.id)
    return my_challenges(person, db)


# --- the coach ---


@admin.put("/habits/switch", response_model=Done, operation_id="habits_switch",
           summary="روشن و خاموش کردن عادت و چالش")
def switch(body: SwitchIn, db: Session = Depends(get_db)) -> Done:
    """Show habits and challenges to athletes, or hide them. Nothing is deleted."""
    service.set_on(db, body.on)
    return Done(message="")


@admin.get("/students/{person_id}/habits", response_model=Habits, operation_id="student_habits",
           summary="عادت‌های یک ورزشکار")
def of_student(person_id: int, db: Session = Depends(get_db)) -> Habits:
    """An athlete's habits, today's amounts and the last two weeks."""
    return _habits(db, _student(db, person_id).id)


@admin.post("/students/{person_id}/habits", response_model=Habits, operation_id="student_habit_add",
            summary="گذاشتن عادت برای ورزشکار")
def assign(person_id: int, body: HabitIn, db: Session = Depends(get_db)) -> Habits:
    """Give an athlete a habit; they are told in their bots and cannot remove it themselves."""
    _open(db)
    service.add(db, _student(db, person_id), **body.model_dump(), by_coach=True)
    return _habits(db, person_id)


@admin.delete("/students/{person_id}/habits/{habit_id}", response_model=Habits,
              operation_id="student_habit_remove", summary="برداشتن عادت ورزشکار")
def unassign(person_id: int, habit_id: int, db: Session = Depends(get_db)) -> Habits:
    """Put an athlete's habit away; its past days still count."""
    service.remove(db, person_id, habit_id, by_coach=True)
    return _habits(db, person_id)


@admin.get("/challenges", response_model=Challenges, operation_id="challenges_list",
           summary="چالش‌ها و جدول‌هایشان")
def challenges(db: Session = Depends(get_db)) -> Challenges:
    """Every challenge with its table, the newest first."""
    return Challenges(
        on=service.is_on(db),
        rows=[_challenge(db, c, None) for c in challenges_service.list_all(db)],
    )


@admin.post("/challenges", response_model=Challenges, operation_id="challenge_create",
            summary="ساخت چالش")
def create(body: ChallengeIn, db: Session = Depends(get_db)) -> Challenges:
    """Scores come from recorded training days, steps or full habit days. Joining is a choice."""
    challenges_service.save(db, **body.model_dump())
    return challenges(db)


@admin.put("/challenges/{challenge_id}", response_model=Challenges, operation_id="challenge_edit",
           summary="ویرایش چالش")
def edit(challenge_id: int, body: ChallengeIn, db: Session = Depends(get_db)) -> Challenges:
    """Once it has started with members, what is scored and its first day are fixed."""
    challenges_service.save(db, **body.model_dump(), challenge_id=challenge_id)
    return challenges(db)


@admin.delete("/challenges/{challenge_id}", response_model=Done, operation_id="challenge_delete",
              summary="حذف چالش")
def delete(challenge_id: int, db: Session = Depends(get_db)) -> Done:
    """Delete a challenge and its members' places in it; what they trained stays."""
    challenges_service.remove(db, challenge_id)
    return Done(message=T.CHALLENGE_DELETED)
