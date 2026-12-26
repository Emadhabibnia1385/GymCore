"""The coach's calorie and macro calculator, and the plan a student gets out of it."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, pdf_response, require_admin
from app.copy import nutrition_texts as N
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import Food, Gender, NutritionPlan, Person, Platform, Role, WebSession
from app.services import (
    food_lookup,
    food_table,
    foods,
    meal_fit,
    meals,
    notifications,
    nutrition,
    nutrition_pdf,
    nutrition_rules,
)

router = APIRouter(prefix="/api/admin", tags=["nutrition"], dependencies=[Depends(require_admin)])
public = APIRouter(prefix="/api/me", tags=["nutrition"])


class DayIn(BaseModel):
    activity: float = Field(description="multiplies the BMR, 1 to 2.5")
    change: float = Field(description="percent of calories: -20 to lose weight, 10 to gain")
    protein: float = Field(description="grams per kilo; of lean mass, unless the rules differ")
    fat: float = Field(description="percent of the calories, 10 to 60")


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


class ItemGiven(ItemIn):
    """A line as it is sent in: a food of the bank by its id, or everything in words."""

    name: str = Field(default="", max_length=200)
    food_id: int | None = Field(default=None, description="fills in the name and the figures")

    @model_validator(mode="after")
    def _is_something(self) -> ItemGiven:
        if self.food_id is None and not self.name.strip():
            raise ValueError("name or food_id is needed")
        return self


class MealIn(BaseModel):
    title: str = Field(min_length=1, max_length=40)
    time: str | None = Field(default=None, max_length=60)


class DayMeals(BaseModel):
    rest: bool = False
    meals: list[Annotated[list[ItemIn], Field(max_length=20)]]


class Week(BaseModel):
    meals: list[MealIn] = Field(min_length=1, max_length=7)
    days: list[DayMeals]


class DayGiven(DayMeals):
    meals: list[Annotated[list[ItemGiven], Field(max_length=20)]] = Field(
        description="one list of foods for each meal of the week, in order"
    )


class WeekGiven(Week):
    days: list[DayGiven] = Field(description="seven days, from Saturday")


class WeekIn(BaseModel):
    title: str | None = Field(default=None, max_length=150)
    note: str | None = Field(default=None, max_length=1000)
    week: WeekGiven | None


class WeekRow(BaseModel):
    """A written week to start another from."""

    id: int
    name: str
    title: str
    date: str


class DaySums(BaseModel):
    """What a written day adds up to, and how far it is from its target in grams."""

    kcal: int
    protein: int
    carbs: int
    fat: int
    off: dict[str, int]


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
    sums: list[DaySums] | None  # day by day, like the week


class LineIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    weight: float = Field(ge=-100, le=100)
    height: float = Field(ge=-100, le=100)
    age: float = Field(ge=-100, le=100)
    base: float = Field(ge=-5000, le=5000)


class FormulaIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    male: LineIn
    female: LineIn
    lean_bmr: bool = False
    lean_protein: bool = True


class RulesIn(BaseModel):
    """The coach's own way: the formula, and what a new plan and a new week start from."""

    model_config = ConfigDict(from_attributes=True)
    formula: FormulaIn
    training: DayIn
    rest: DayIn
    meals: list[MealIn] = Field(min_length=1, max_length=7)
    note: str = Field(default="", max_length=1000)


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


def _result(
    body: nutrition.Body, training: nutrition.Day, rest: nutrition.Day | None,
    formula: nutrition_rules.Formula,
) -> Result:
    first, second = nutrition.targets(body, training, rest, formula)
    return Result(
        training=TargetView(**vars(first)), rest=TargetView(**vars(second)) if second else None
    )


def _sums(plan: NutritionPlan, day: dict) -> DaySums:
    return DaySums(
        **{key: round(value) for key, value in meals.day_sums(day).items()},
        off=meal_fit.off_target(day, nutrition.day_target(plan, day)),
    )


def _view(plan: NutritionPlan) -> PlanView:
    body, (training, rest) = nutrition.body_of(plan), nutrition.days_of(plan)
    return PlanView(
        id=plan.id, person_id=plan.person_id, name=plan.person.name,
        title=nutrition.title_of(plan), week=plan.week, program_id=plan.assignment_id,
        date=format_jalali(plan.made_on), iso=plan.made_on, note=plan.note,
        sent=nutrition.is_sent(plan),
        **vars(body), training=DayIn(**vars(training)), rest=DayIn(**vars(rest)) if rest else None,
        result=_result(body, training, rest, nutrition.formula_of(plan)),
        sums=[_sums(plan, day) for day in plan.week["days"]] if plan.week else None,
    )


def _student(db: Session, person_id: int) -> Person:
    person = db.get(Person, person_id)
    if person is None or person.role != Role.CLIENT:
        raise HTTPException(status_code=404, detail="موردی پیدا نشد")
    return person


@router.post("/nutrition/preview", response_model=Result, operation_id="nutrition_preview")
def preview(body: NutritionIn, db: Session = Depends(get_db)) -> Result:
    """The figures for what is on the form; nothing is stored."""
    nutrition.check(_body(body), *_days(body))
    return _result(_body(body), *_days(body), nutrition_rules.get(db).formula)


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


@router.get("/nutrition-rules", response_model=RulesIn, operation_id="nutrition_rules")
def get_rules(db: Session = Depends(get_db)) -> RulesIn:
    return RulesIn.model_validate(nutrition_rules.get(db))


@router.put("/nutrition-rules", response_model=RulesIn, operation_id="nutrition_rules_save")
def save_rules(body: RulesIn, db: Session = Depends(get_db)) -> RulesIn:
    nutrition.check_day(nutrition.Day(**body.training.model_dump()))
    nutrition.check_day(nutrition.Day(**body.rest.model_dump()))
    return RulesIn.model_validate(nutrition_rules.save(db, body.model_dump()))


@router.delete("/nutrition-rules", response_model=RulesIn, operation_id="nutrition_rules_reset")
def reset_rules(db: Session = Depends(get_db)) -> RulesIn:
    return RulesIn.model_validate(nutrition_rules.reset(db))


@router.get("/foods/table", operation_id="foods_table")
def foods_table(db: Session = Depends(get_db)) -> Response:
    """The whole bank as a CSV: a backup, and the pattern for the coach's own table."""
    return Response(
        food_table.write(db), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="gymcore-foods.csv"'},
    )


@router.post("/foods/table", response_model=Saved, operation_id="foods_table_import")
def import_foods(file: UploadFile = File(), db: Session = Depends(get_db)) -> Saved:
    content = file.file.read(food_table.MAX_BYTES + 1)
    if len(content) > food_table.MAX_BYTES:
        raise HTTPException(status_code=413, detail=N.TABLE_BAD)
    done = food_table.read(db, content)
    text = N.TABLE_DONE.format(added=done.added, changed=done.changed)
    if done.skipped:
        text += N.TABLE_SKIPPED.format(n=done.skipped, row=done.first_bad)
    return Saved(message=text)


@router.delete("/foods", response_model=Saved, operation_id="foods_clear")
def clear_foods(db: Session = Depends(get_db)) -> Saved:
    foods.clear(db)
    return Saved(message=N.FOODS_CLEARED)


@router.get("/foods", response_model=list[FoodView], operation_id="foods_list")
def list_foods(
    q: str | None = Query(default=None, max_length=60), db: Session = Depends(get_db),
    limit: int | None = Query(default=None, ge=1, le=5000),
) -> list[Food]:
    return foods.search(db, q or "")[:limit]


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
    if week is not None:
        meals.from_bank(db, week)
    return _view(nutrition.save_week(db, plan_id, body.title, body.note, week))


@router.post(
    "/nutrition/{plan_id}/fit", response_model=PlanView, operation_id="nutrition_week_fit"
)
def fit_week(plan_id: int, db: Session = Depends(get_db)) -> PlanView:
    return _view(nutrition.fit_week(db, plan_id))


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
