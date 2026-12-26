"""The coach's calorie and macro calculator.

    BMR       the coach's own formula; Mifflin-St Jeor until he writes one:
              10 × weight + 6.25 × height − 5 × age, + 5 for a man, − 161 for a woman
    calories  BMR × activity × (1 + change)
    protein   lean mass × grams per kilo (the whole weight while body fat is not known, or if he
              counts that way)
    fat       its share of the calories ÷ 9
    carbs     what is left of the calories ÷ 4

The coach sets activity, change, protein and fat, for a training day and, if he wants, for
a rest day. The figures are never stored: they are computed from what he typed, with the formula
of that day, which the plan keeps. His formula and starting values: services/nutrition_rules.py.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.copy import nutrition_texts as N
from app.core import clock
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.jalali import format_jalali
from app.models import Gender, NutritionPlan, Platform
from app.services import meal_fit, meals, notifications, nutrition_pdf, nutrition_rules
from app.services import plans as plans_service
from app.services.nutrition_rules import MIFFLIN, Formula
from app.services.schedule import WEEKDAY_NAMES

TYPE_KEY = "nutrition"  # the program type sent plans are filed under


@dataclass(frozen=True)
class Body:
    gender: Gender
    age: int
    height_cm: float
    weight: float
    body_fat: float | None = None


@dataclass(frozen=True)
class Day:
    """What the coach decides for one kind of day."""

    activity: float
    change: float
    protein: float
    fat: float


@dataclass(frozen=True)
class Target:
    bmr: int
    calories: int
    protein: int
    carbs: int
    fat: int


_BODY_LIMITS = {
    "age": (5, 110), "height_cm": (100, 230), "weight": (25, 300), "body_fat": (2, 70),
}
_DAY_LIMITS = {
    "activity": (1, 2.5), "change": (-60, 60), "protein": (0.5, 4), "fat": (10, 60),
}


def _check(source: object, limits: dict[str, tuple[float, float]]) -> None:
    for name, (low, high) in limits.items():
        value = getattr(source, name)
        if value is not None and not low <= value <= high:
            raise ValidationError(N.RANGE.format(field=N.FIELDS[name], low=low, high=high))


def target(body: Body, day: Day, formula: Formula = MIFFLIN) -> Target:
    lean = body.weight * (1 - (body.body_fat or 0) / 100)
    line = formula.male if body.gender == Gender.MALE else formula.female
    bmr = (line.weight * (lean if formula.lean_bmr else body.weight)
           + line.height * body.height_cm + line.age * body.age + line.base)
    if bmr <= 0:
        raise ValidationError(N.BAD_FORMULA)
    calories = bmr * day.activity * (1 + day.change / 100)
    protein = (lean if formula.lean_protein else body.weight) * day.protein
    fat = calories * day.fat / 100 / 9
    carbs = (calories - protein * 4 - fat * 9) / 4
    if carbs < 0:
        raise ValidationError(N.NO_ROOM)
    return Target(*(round(v) for v in (bmr, calories, protein, carbs, fat)))


def targets(
    body: Body, training: Day, rest: Day | None, formula: Formula = MIFFLIN
) -> tuple[Target, Target | None]:
    return target(body, training, formula), target(body, rest, formula) if rest else None


def check_day(day: Day) -> None:
    _check(day, _DAY_LIMITS)


def check(body: Body, training: Day, rest: Day | None) -> None:
    """What the coach types now; a plan already written is never measured again."""
    _check(body, _BODY_LIMITS)
    check_day(training)
    if rest is not None:
        check_day(rest)


def formula_of(plan: NutritionPlan) -> Formula:
    return nutrition_rules.read_formula(plan.formula) if plan.formula else MIFFLIN


def body_of(plan: NutritionPlan) -> Body:
    return Body(plan.gender, plan.age, plan.height_cm, plan.weight, plan.body_fat)


def days_of(plan: NutritionPlan) -> tuple[Day, Day | None]:
    training = Day(plan.activity, plan.change, plan.protein, plan.fat)
    if plan.rest_activity is None:
        return training, None
    return training, Day(plan.rest_activity, plan.rest_change, plan.rest_protein, plan.rest_fat)


def plans(db: Session, person_id: int) -> list[NutritionPlan]:
    """Newest first."""
    return list(db.scalars(
        select(NutritionPlan).where(NutritionPlan.person_id == person_id)
        .order_by(NutritionPlan.made_on.desc(), NutritionPlan.id.desc())
    ))


def save(
    db: Session, person_id: int, body: Body, training: Day, rest: Day | None,
    note: str | None = None, made_on: date | None = None,
) -> NutritionPlan:
    check(body, training, rest)
    formula = nutrition_rules.get(db).formula
    targets(body, training, rest, formula)  # refuses what cannot be computed
    plan = NutritionPlan(
        person_id=person_id, made_on=made_on or clock.today(), note=(note or "").strip() or None,
        formula=None if formula == MIFFLIN else asdict(formula),
        **vars(body), **vars(training),
        **({f"rest_{key}": value for key, value in vars(rest).items()} if rest else {}),
    )
    db.add(plan)
    db.commit()
    return plan


def delete(db: Session, plan_id: int) -> None:
    plan = get(db, plan_id)
    if is_sent(plan):
        raise ConflictError(N.SENT_CANNOT_DELETE)
    db.delete(plan)
    db.commit()


# --- what the student gets ---


def get(db: Session, plan_id: int) -> NutritionPlan:
    plan = db.get(NutritionPlan, plan_id)
    if plan is None:
        raise NotFoundError(N.NOT_FOUND)
    return plan


def title_of(plan: NutritionPlan) -> str:
    return plan.title or N.TITLE


def save_week(
    db: Session, plan_id: int, title: str | None, note: str | None, week: dict | None
) -> NutritionPlan:
    """The week is replaced whole. A sent plan changes for its student at once."""
    plan = get(db, plan_id)
    if week is not None:
        meals.check(week)
    plan.title = (title or "").strip() or None
    plan.note = (note or "").strip() or None
    plan.week = None if meals.is_empty(week) else week
    if plan.assignment is not None:
        plan.assignment.title = title_of(plan)
    db.commit()
    return plan


def day_target(plan: NutritionPlan, day: dict) -> Target:
    training, rest = targets(body_of(plan), *days_of(plan), formula_of(plan))
    return rest if rest is not None and day.get("rest") else training


def fit_week(db: Session, plan_id: int) -> NutritionPlan:
    """The same foods in the amounts that meet each day's target."""
    plan = get(db, plan_id)
    if plan.week is None:
        raise ConflictError(N.NO_WEEK)
    plan.week = {
        **plan.week,
        "days": [meal_fit.fit_day(day, day_target(plan, day)) for day in plan.week["days"]],
    }
    db.commit()
    return plan


def with_week(db: Session, limit: int = 200) -> list[NutritionPlan]:
    """Every plan that has a week, newest first: something to start the next one from."""
    rows = db.scalars(select(NutritionPlan).order_by(NutritionPlan.id.desc()))
    return [plan for plan in rows if plan.week is not None][:limit]


def is_sent(plan: NutritionPlan) -> bool:
    return plan.assignment is not None and plan.assignment.active


def open_for(db: Session, plan_id: int, person_id: int) -> NutritionPlan | None:
    """The plan, if it was sent to this student and not taken back."""
    plan = db.get(NutritionPlan, plan_id)
    if plan is None or plan.person_id != person_id or not is_sent(plan):
        return None
    return plan


def send(db: Session, plan_id: int, created_by: str | None = None) -> int:
    """Put the plan in the student's list and its PDF in their chats.

    Returns how many bot accounts it goes to; none means the panel only.
    """
    plan = get(db, plan_id)
    if plan.assignment is None:
        kind = plans_service.get_type_by_key(db, TYPE_KEY) or plans_service.create_type(
            db, N.PLAN_TYPE, key=TYPE_KEY
        )
        plan.assignment = plans_service.create_assignment(
            db, person_id=plan.person_id, plan_type_id=kind.id, title=title_of(plan),
            created_by=created_by, notify=False,
        )
    plan.assignment.active = True
    db.commit()
    accounts = len(notifications.person_targets(plan.person))
    if accounts:
        notifications.notify_person_file(
            plan.person, pdf(plan), nutrition_pdf.filename(plan), caption(plan),
            instead=as_messages(plan),
        )
    return accounts


def send_copy(db: Session, plan_id: int, targets: list[tuple[Platform, str]]) -> None:
    """The file to the coach's own chats: to look at or pass on. The student sees nothing."""
    if not targets:
        raise ValidationError(N.NO_CHAT)
    plan = get(db, plan_id)
    notifications.send_file(
        targets, pdf(plan), nutrition_pdf.filename(plan), caption(plan), instead=as_messages(plan)
    )


def unsend(db: Session, plan_id: int) -> NutritionPlan:
    """Take it back from the student's list; it stays with the coach."""
    plan = get(db, plan_id)
    if plan.assignment is not None:
        plan.assignment.active = False
        db.commit()
    return plan


def _named_days(plan: NutritionPlan) -> list[tuple[str, Day, Target]]:
    (training, rest), body, formula = days_of(plan), body_of(plan), formula_of(plan)
    if rest is None:
        return [(N.DAY_EVERY, training, target(body, training, formula))]
    return [(N.DAY_TRAINING, training, target(body, training, formula)),
            (N.DAY_REST, rest, target(body, rest, formula))]


def pdf(plan: NutritionPlan) -> bytes:
    return nutrition_pdf.render(plan, _named_days(plan))


def caption(plan: NutritionPlan) -> str:
    return N.CAPTION.format(title=title_of(plan), date=format_jalali(plan.made_on))


def as_messages(plan: NutritionPlan) -> list[str]:
    """The same plan in words, for a chat that refuses the file: the figures, then each day."""
    lines = [caption(plan)]
    for title, _, result in _named_days(plan):
        lines += ["", f"{title}:"]
        for name, value, unit in (
            (N.CALORIES, result.calories, N.KCAL), (N.PROTEIN, result.protein, N.GRAM),
            (N.CARBS, result.carbs, N.GRAM), (N.FAT, result.fat, N.GRAM),
        ):
            lines.append(N.MESSAGE_LINE.format(name=name, value=f"{value:,}", unit=unit))
    if plan.note:
        lines += ["", N.MESSAGE_NOTE.format(note=plan.note)]
    return ["\n".join(lines), *_day_messages(plan)]


def _day_messages(plan: NutritionPlan) -> list[str]:
    if plan.week is None:
        return []
    messages = []
    for name, day in zip(WEEKDAY_NAMES, plan.week["days"], strict=True):
        lines = [N.MESSAGE_DAY.format(day=name)]
        for meal, items in zip(plan.week["meals"], day["meals"], strict=True):
            if items:
                text = " + ".join(nutrition_pdf.item_text(item) for item in items)
                lines.append(N.MESSAGE_MEAL.format(meal=meal["title"], items=text))
        if len(lines) > 1:
            messages.append("\n".join(lines)[:4000])
    return messages
