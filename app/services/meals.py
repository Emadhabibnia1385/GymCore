"""The week of a nutrition plan, and the sums over it.

    {"meals": [{"title": "صبحانه", "time": "تا قبل از ساعت ۹"}, …],
     "days":  [{"rest": false, "meals": [[item, …], …]}, … seven, شنبه first]}

An item is {"name", "amount", "unit", "unit_grams", "kcal", "protein", "carbs", "fat"}: the
figures are per 100 grams, copied from the food bank. Words alone («وعدهٔ آزاد») carry only a
name. web/src/features/nutrition/week.ts does the same sums while the coach types.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.copy import nutrition_texts as N
from app.core.exceptions import ValidationError
from app.services import foods
from app.services.foods import FIGURES

DAYS = 7


def check(week: dict) -> None:
    meals = len(week["meals"])
    if len(week["days"]) != DAYS or any(len(d["meals"]) != meals for d in week["days"]):
        raise ValidationError(N.WEEK_SHAPE)


def from_bank(db: Session, week: dict) -> None:
    """Lines that name a food by its `food_id` get its name, unit and figures from the bank."""
    for item in (item for day in week["days"] for meal in day["meals"] for item in meal):
        food_id = item.pop("food_id", None)
        if food_id is None:
            continue
        food = foods.get(db, food_id)
        grams = {unit["name"]: unit["grams"] for unit in food.units} | {N.GRAM: 1}
        unit = item["unit"] or next(iter(grams))
        if unit not in grams:
            raise ValidationError(
                N.UNKNOWN_UNIT.format(unit=unit, food=food.name, units="، ".join(grams))
            )
        amount = item["amount"]
        if amount is None:
            amount = 100 if unit == N.GRAM else 1
        item |= {"name": food.name, "amount": amount, "unit": unit, "unit_grams": grams[unit],
                 **{key: getattr(food, key) for key in FIGURES}}


def item_sums(item: dict) -> dict[str, float]:
    grams = (item.get("amount") or 0) * (item.get("unit_grams") or 0)
    return {key: (item.get(key) or 0) * grams / 100 for key in FIGURES}


def day_sums(day: dict) -> dict[str, float]:
    sums = [item_sums(item) for meal in day["meals"] for item in meal]
    return {key: sum(one[key] for one in sums) for key in FIGURES}


def is_empty(week: dict | None) -> bool:
    return week is None or not any(meal for day in week["days"] for meal in day["meals"])


def shopping(week: dict) -> list[tuple[str, float, str]]:
    """What the week needs, food by food: (name, amount, unit), the most used first."""
    totals: dict[tuple[str, str], list[float]] = {}
    for day in week["days"]:
        for meal in day["meals"]:
            for item in meal:
                if item.get("amount"):
                    totals.setdefault((item["name"], item.get("unit") or ""), []).append(
                        item["amount"]
                    )
    rows = sorted(totals.items(), key=lambda row: (-len(row[1]), row[0]))
    return [(name, round(sum(amounts), 2), unit) for (name, unit), amounts in rows]
