"""What a student ate, as estimated from a photo or a description. Only the student's own log:
a plan the coach wrote is never touched by it."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.copy import assistant_texts as T
from app.core import clock
from app.core.exceptions import NotFoundError, ValidationError
from app.models import MealEntry
from app.services import nutrition as nutrition_service

FIGURES = ("kcal", "protein", "carbs", "fat")
_MOST_KCAL = 10_000


def add(db: Session, person_id: int, title: str, items: list[dict]) -> MealEntry:
    title = " ".join(title.split())[:120]
    if not title or not 1 <= len(items) <= 20:
        raise ValidationError(T.MEAL_BAD)
    kept = []
    for item in items:
        name = " ".join(str(item.get("name", "")).split())[:120]
        try:
            figures = {key: round(float(item.get(key) or 0), 1) for key in ("grams", *FIGURES)}
        except (TypeError, ValueError):
            raise ValidationError(T.MEAL_BAD) from None
        if not name or not all(0 <= value <= _MOST_KCAL for value in figures.values()):
            raise ValidationError(T.MEAL_BAD)
        kept.append({"name": name, **figures})
    row = MealEntry(
        person_id=person_id, eaten_on=clock.today(), title=title, items=kept,
        **{key: round(sum(item[key] for item in kept), 1) for key in FIGURES},
    )
    db.add(row)
    db.commit()
    return row


def of_day(db: Session, person_id: int, day: date | None = None) -> list[MealEntry]:
    return list(db.scalars(
        select(MealEntry).where(
            MealEntry.person_id == person_id, MealEntry.eaten_on == (day or clock.today())
        ).order_by(MealEntry.id)
    ))


def between(db: Session, person_id: int, first: date, last: date) -> list[MealEntry]:
    return list(db.scalars(
        select(MealEntry).where(
            MealEntry.person_id == person_id, MealEntry.eaten_on.between(first, last)
        ).order_by(MealEntry.eaten_on.desc(), MealEntry.id.desc())
    ))


def totals(rows: list[MealEntry]) -> dict[str, int]:
    return {key: round(sum(getattr(row, key) for row in rows)) for key in FIGURES}


def target(db: Session, person_id: int) -> dict[str, int] | None:
    """The day's figures from the newest plan the coach sent (its training day)."""
    plan = next(
        (p for p in nutrition_service.plans(db, person_id) if nutrition_service.is_sent(p)), None
    )
    if plan is None:
        return None
    day, rest = nutrition_service.days_of(plan)
    result = nutrition_service.targets(
        nutrition_service.body_of(plan), day, rest, nutrition_service.formula_of(plan)
    )[0]
    return {
        "kcal": round(result.calories), "protein": round(result.protein),
        "carbs": round(result.carbs), "fat": round(result.fat),
    }


def delete(db: Session, person_id: int, meal_id: int) -> None:
    row = db.get(MealEntry, meal_id)
    if row is None or row.person_id != person_id:
        raise NotFoundError(T.MEAL_NOT_FOUND)
    db.delete(row)
    db.commit()
