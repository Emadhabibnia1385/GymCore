"""The coach's food bank. Plans copy a food's figures, so changing or deleting one here
never rewrites a plan that is already written."""

from __future__ import annotations

import logging
from datetime import date

from sqlalchemy import delete as sql_delete
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.copy import nutrition_texts as N
from app.core.exceptions import ConflictError, NotFoundError
from app.models import Food
from app.models.setting import KEY_FOLLOW_FOODS, KEY_FOOD_LIBRARY
from app.services import food_lookup, settings

logger = logging.getLogger(__name__)

FIGURES = ("kcal", "protein", "carbs", "fat")

_LAST_IN_BANK = 2071  # the newest page of the library that migrations/seed/foods.csv holds
_GAP = 5  # pages missing in a row before the end is believed
_AT_ONCE = 40


def list_all(db: Session) -> list[Food]:
    return list(db.scalars(select(Food).order_by(Food.name)))


def search(db: Session, words: str) -> list[Food]:
    """Foods whose name has every one of these words, the shortest names first; no words, all."""
    wanted = [_letters(word) for word in words.split()]
    if not wanted:
        return list_all(db)
    found = [f for f in list_all(db) if all(word in _letters(f.name) for word in wanted)]
    return sorted(found, key=lambda food: len(food.name))


def _letters(text: str) -> str:
    return text.lower().replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")


def _named(db: Session, name: str) -> Food | None:
    return db.scalar(select(Food).where(func.lower(Food.name) == name.lower()))


def save(db: Session, food_id: int | None, name: str, **figures: object) -> Food:
    name = " ".join(name.split())
    food = get(db, food_id) if food_id is not None else Food()
    same = _named(db, name)
    if same is not None and same is not food:
        raise ConflictError(N.FOOD_EXISTS)
    food.name = name
    for key, value in figures.items():
        setattr(food, key, value)
    db.add(food)
    db.commit()
    return food


def get(db: Session, food_id: int) -> Food:
    food = db.get(Food, food_id)
    if food is None:
        raise NotFoundError(N.FOOD_NOT_FOUND)
    return food


def delete(db: Session, food_id: int) -> None:
    db.delete(get(db, food_id))
    db.commit()


def clear(db: Session) -> None:
    """An empty bank for a coach who brings his own foods; the library stops adding to it."""
    db.execute(sql_delete(Food))
    settings.set_value(db, KEY_FOLLOW_FOODS, "0")
    db.commit()


def _sound(food: food_lookup.Found) -> bool:
    """Not everything the library says can be true of 100 grams of food."""
    macros = (food.protein or 0) + (food.carbs or 0) + (food.fat or 0)
    return food.kcal is not None and food.kcal <= 905 and macros <= 103 and "حرام" not in food.name


def follow_library(db: Session, today: date) -> int:
    """Add what Mankan has added since the last look, at most once a day; how many came in.

    Only pages after the last one read are opened, so a food the coach deleted stays deleted,
    and a name he already has is left as he wrote it."""
    if not settings.get_bool(db, KEY_FOLLOW_FOODS, True):
        return 0
    last_text, _, seen_on = settings.get_value(db, KEY_FOOD_LIBRARY).partition(":")
    if seen_on == today.isoformat():
        return 0
    last = int(last_text) if last_text else _LAST_IN_BANK
    # Marked first: when the site is down, tomorrow is soon enough to ask again.
    settings.set_value(db, KEY_FOOD_LIBRARY, f"{last}:{today.isoformat()}")
    db.commit()
    found, missing, page = [], 0, last
    while missing < _GAP and len(found) < _AT_ONCE:
        page += 1
        one = food_lookup.read(page)
        missing = 0 if one else missing + 1
        if one:
            found.append(one)
    added = 0
    for food, units in found:
        if not _sound(food):
            continue
        try:
            save(db, None, food.name, units=[{"name": u.name, "grams": u.grams} for u in units],
                 **{key: getattr(food, key) for key in FIGURES})
            added += 1
        except ConflictError:
            logger.info("library food %s is already in the bank", food.id)
    if found:
        settings.set_value(db, KEY_FOOD_LIBRARY, f"{found[-1][0].id}:{today.isoformat()}")
        db.commit()
    return added
