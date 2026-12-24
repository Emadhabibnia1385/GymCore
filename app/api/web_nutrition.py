"""The coach's calorie and macro calculator, and the plan a student gets out of it."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, pdf_response, require_admin
from app.copy import nutrition_texts as N
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import Food, Gender, NutritionPlan, Person, Platform, Role, WebSession
from app.services import food_lookup, foods, notifications, nutrition, nutrition_pdf

router = APIRouter(prefix="/api/admin", tags=["nutrition"], dependencies=[Depends(require_admin)])
public = APIRouter(prefix="/api/me", tags=["nutrition"])


class DayIn(BaseModel):
    activity: float
    change: float
    protein: float
    fat: float


class NutritionIn(BaseModel):
    gender: Gender
    age: int
    height_cm: float
    weight: float
    body_fat: float | None = None
    training: DayIn
    rest: DayIn | None = None
    note: str | None = Field(default=None, max_length=1000)


class TargetView(BaseModel):
    bmr: int
    calories: int
    protein: int
    carbs: int
    fat: int


class Result(BaseModel):
    training: TargetView
    rest: TargetView | None


_Figure = Field(default=None, ge=0, le=1000)


class FoodUnit(BaseModel):
    """A household measure of one food, and what it weighs."""

    model_config = ConfigDict(from_attributes=True)
    name: str = Field(min_length=1, max_length=30)
    grams: float = Field(gt=0, le=5000)


class FoodIn(BaseModel):
    """Figures are per 100 grams; empty is not known."""

    name: str = Field(min_length=1, max_length=120)
    units: list[FoodUnit] = Field(default=[], max_length=8)  # the usual one first
    kcal: float | None = _Figure
    protein: float | None = _Figure
    carbs: float | None = _Figure
    fat: float | None = _Figure


class FoodView(FoodIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class FoundFood(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    kcal: float | None
    protein: float | None
    carbs: float | None
    fat: float | None


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    amount: float | None = Field(default=None, ge=0, le=5000)
    unit: str | None = Field(default=None, max_length=30)
    unit_grams: float | None = Field(default=None, ge=0, le=5000)
    kcal: float | None = _Figure
    protein: float | None = _Figure
    carbs: float | None = _Figure
    fat: float | None = _Figure


class MealIn(BaseModel):
    title: str = Field(min_length=1, max_length=40)
    time: str | None = Field(default=None, max_length=60)


class DayMeals(BaseModel):
    rest: bool = False
    meals: list[Annotated[list[ItemIn], Field(max_length=20)]]


class Week(BaseModel):
    meals: list[MealIn] = Field(min_length=1, max_length=7)
    days: list[DayMeals]


class WeekIn(BaseModel):
    title: str | None = Field(default=None, max_length=150)
    note: str | None = Field(default=None, max_length=1000)
    week: Week | None


class WeekRow(BaseModel):
    """A written week to start another from."""

    id: int
    name: str
    title: str
    date: str


class PlanView(NutritionIn):
    id: int
    person_id: int
    name: str
    title: str
    week: Week | None
    program_id: int | None  # what «ارسال به تلگرام من» sends
    date: str
    iso: date
    sent: bool
    result: Result


class Saved(BaseModel):
    ok: bool = True
    message: str


def _days(body: NutritionIn) -> tuple[nutrition.Day, nutrition.Day | None]:
    return (
        nutrition.Day(**body.training.model_dump()),
        nutrition.Day(**body.rest.model_dump()) if body.rest else None,
    )


def _body(body: NutritionIn) -> nutrition.Body:
    return nutrition.Body(body.gender, body.age, body.height_cm, body.weight, body.body_fat)


def _result(body: nutrition.Body, training: nutrition.Day, rest: nutrition.Day | None) -> Result:
    first, second = nutrition.targets(body, training, rest)
    return Result(
        training=TargetView(**vars(first)), rest=TargetView(**vars(second)) if second else None
    )


def _view(plan: NutritionPlan) -> PlanView:
    body, (training, rest) = nutrition.body_of(plan), nutrition.days_of(plan)
    return PlanView(
        id=plan.id, person_id=plan.person_id, name=plan.person.name,
        title=nutrition.title_of(plan), week=plan.week, program_id=plan.assignment_id,
        date=format_jalali(plan.made_on), iso=plan.made_on, note=plan.note,
        sent=nutrition.is_sent(plan),
        **vars(body), training=DayIn(**vars(training)), rest=DayIn(**vars(rest)) if rest else None,
        result=_result(body, training, rest),
    )


def _student(db: Session, person_id: int) -> Person:
    person = db.get(Person, person_id)
    if person is None or person.role != Role.CLIENT:
        raise HTTPException(status_code=404, detail="موردی پیدا نشد")
    return person


@router.post("/nutrition/preview", response_model=Result, operation_id="nutrition_preview")
def preview(body: NutritionIn) -> Result:
    """The figures for what is on the form; nothing is stored."""
    return _result(_body(body), *_days(body))


@router.get(
    "/students/{person_id}/nutrition", response_model=list[PlanView], operation_id="nutrition_list"
)
def list_plans(person_id: int, db: Session = Depends(get_db)) -> list[PlanView]:
    return [_view(p) for p in nutrition.plans(db, _student(db, person_id).id)]


@router.post(
    "/students/{person_id}/nutrition", response_model=PlanView, operation_id="nutrition_save"
)
def save_plan(person_id: int, body: NutritionIn, db: Session = Depends(get_db)) -> PlanView:
    return _view(
        nutrition.save(db, _student(db, person_id).id, _body(body), *_days(body), note=body.note)
    )


@router.delete("/nutrition/{plan_id}", response_model=Saved, operation_id="nutrition_delete")
def delete_plan(plan_id: int, db: Session = Depends(get_db)) -> Saved:
    nutrition.delete(db, plan_id)
    return Saved(message=N.DELETED)


@router.get("/foods", response_model=list[FoodView], operation_id="foods_list")
def list_foods(db: Session = Depends(get_db)) -> list[Food]:
    return foods.list_all(db)


@router.get("/foods/lookup", response_model=list[FoundFood], operation_id="food_lookup")
def look_up(q: str = Query(min_length=2, max_length=60)) -> list[food_lookup.Found]:
    """Foods in Mankan's public library, to fill the form for a new one."""
    return food_lookup.search(q.strip())


@router.get("/foods/lookup/{food_id}", response_model=list[FoodUnit], operation_id="food_units")
def look_up_units(food_id: int) -> list[food_lookup.Unit]:
    return food_lookup.units(food_id)


@router.post("/foods", response_model=FoodView, operation_id="food_create")
def create_food(body: FoodIn, db: Session = Depends(get_db)) -> Food:
    return foods.save(db, None, **body.model_dump())


@router.put("/foods/{food_id}", response_model=FoodView, operation_id="food_edit")
def edit_food(food_id: int, body: FoodIn, db: Session = Depends(get_db)) -> Food:
    return foods.save(db, food_id, **body.model_dump())


@router.delete("/foods/{food_id}", response_model=Saved, operation_id="food_delete")
def delete_food(food_id: int, db: Session = Depends(get_db)) -> Saved:
    foods.delete(db, food_id)
    return Saved(message=N.FOOD_DELETED)


@router.get("/nutrition/weeks", response_model=list[WeekRow], operation_id="nutrition_weeks")
def list_weeks(db: Session = Depends(get_db)) -> list[WeekRow]:
    return [
        WeekRow(id=p.id, name=p.person.name, title=nutrition.title_of(p),
                date=format_jalali(p.made_on))
        for p in nutrition.with_week(db)
    ]


@router.get("/nutrition/{plan_id}", response_model=PlanView, operation_id="nutrition_get")
def get_plan(plan_id: int, db: Session = Depends(get_db)) -> PlanView:
    return _view(nutrition.get(db, plan_id))


@router.put("/nutrition/{plan_id}/week", response_model=PlanView, operation_id="nutrition_week")
def save_week(plan_id: int, body: WeekIn, db: Session = Depends(get_db)) -> PlanView:
    week = body.week.model_dump() if body.week else None
    return _view(nutrition.save_week(db, plan_id, body.title, body.note, week))


def _by(session: WebSession) -> str:
    return str(session.telegram_user_id or f"web:{session.person_id}")


@router.post("/nutrition/{plan_id}/send", response_model=Saved, operation_id="nutrition_send")
def send_plan(
    plan_id: int, session: WebSession = Depends(require_admin), db: Session = Depends(get_db)
) -> Saved:
    accounts = nutrition.send(db, plan_id, _by(session))
    return Saved(message=N.SENT if accounts else N.SENT_PANEL)


@router.post("/nutrition/{plan_id}/send-me", response_model=Saved, operation_id="nutrition_send_me")
def send_me(
    plan_id: int, session: WebSession = Depends(require_admin), db: Session = Depends(get_db)
) -> Saved:
    """The coach's own copy, in whichever bot they use."""
    person = db.get(Person, session.person_id)
    targets = notifications.person_targets(person) if person else []
    if session.telegram_user_id:
        mine = (Platform.TELEGRAM, str(session.telegram_user_id))
        targets += [mine] if mine not in targets else []
    nutrition.send_copy(db, plan_id, targets)
    return Saved(message=N.SENT_TO_ME)


@router.post("/nutrition/{plan_id}/unsend", response_model=Saved, operation_id="nutrition_unsend")
def unsend_plan(plan_id: int, db: Session = Depends(get_db)) -> Saved:
    nutrition.unsend(db, plan_id)
    return Saved(message=N.UNSENT)


@router.get("/nutrition/{plan_id}/pdf", operation_id="nutrition_pdf")
def plan_file(plan_id: int, download: bool = False, db: Session = Depends(get_db)) -> Response:
    plan = nutrition.get(db, plan_id)
    return pdf_response(nutrition.pdf(plan), nutrition_pdf.filename(plan), download)


def _mine(db: Session, plan_id: int, person: Person) -> NutritionPlan:
    plan = nutrition.open_for(db, plan_id, person.id)
    if plan is None:
        raise HTTPException(status_code=404, detail="موردی پیدا نشد")
    return plan


@public.get("/nutrition/{plan_id}", response_model=PlanView, operation_id="me_nutrition")
def my_plan(
    plan_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> PlanView:
    return _view(_mine(db, plan_id, person))


@public.get("/nutrition/{plan_id}/pdf", operation_id="me_nutrition_pdf")
def my_plan_file(
    plan_id: int, download: bool = False, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Response:
    plan = _mine(db, plan_id, person)
    return pdf_response(nutrition.pdf(plan), nutrition_pdf.filename(plan), download)
