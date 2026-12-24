"""How this coach works a food plan out: the formula, what a new plan starts from, his meals.

Kept as one JSON setting. Until he writes his own, everything is a textbook starting point.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from sqlalchemy.orm import Session

from app.models.setting import KEY_NUTRITION_RULES
from app.services import settings as settings_service


@dataclass(frozen=True)
class Line:
    """BMR = weight × kilos + height × centimetres + age × years + base."""

    weight: float
    height: float
    age: float
    base: float


@dataclass(frozen=True)
class Formula:
    male: Line
    female: Line
    lean_bmr: bool = False  # the weight in the BMR is without the fat
    lean_protein: bool = True  # so is the one protein is counted from


MIFFLIN = Formula(Line(10, 6.25, -5, 5), Line(10, 6.25, -5, -161))


def _meals() -> list[dict]:
    titles = ("صبحانه", "میان‌وعده", "ناهار", "عصرانه", "شام")
    return [{"title": title, "time": None} for title in titles]


@dataclass(frozen=True)
class Rules:
    formula: Formula = MIFFLIN
    training: dict = field(
        default_factory=lambda: {"activity": 1.55, "change": 0, "protein": 1.8, "fat": 25}
    )
    rest: dict = field(
        default_factory=lambda: {"activity": 1.375, "change": 0, "protein": 1.8, "fat": 25}
    )
    meals: list[dict] = field(default_factory=_meals)
    note: str = ""


def read_formula(data: dict) -> Formula:
    return Formula(**{**data, "male": Line(**data["male"]), "female": Line(**data["female"])})


def get(db: Session) -> Rules:
    saved = settings_service.get_value(db, KEY_NUTRITION_RULES)
    if not saved:
        return Rules()
    data = json.loads(saved)
    return Rules(**{**data, "formula": read_formula(data["formula"])})


def save(db: Session, data: dict) -> Rules:
    rules = Rules(**{**data, "formula": read_formula(data["formula"])})
    settings_service.set_value(
        db, KEY_NUTRITION_RULES, json.dumps(asdict(rules), ensure_ascii=False)
    )
    return rules


def reset(db: Session) -> Rules:
    settings_service.set_value(db, KEY_NUTRITION_RULES, "")
    return Rules()
