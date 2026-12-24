"""Mankan's public food library: look one food up, and read what they add.

The site has no API, so its pages are read as they are served, by the owner's agreement with
Mankan. The library as it stood is in migrations/seed/foods.csv; after that the worker reads the
new pages once a day (`foods.follow_library`). When a page changes shape nothing is found, and
the coach types the figures himself.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from html import unescape

import httpx

from app.copy import nutrition_texts as N
from app.core.exceptions import UnavailableError
from app.services import food_units

logger = logging.getLogger(__name__)

_BASE = "https://www.mankan.me/mag/lib/"
_FIGURES = {"کربوهیدرات": "carbs", "پروتئین": "protein", "چربی": "fat"}
_BOX = re.compile(
    r"read_one\.php\?id=(\d+)'(.*?)(?=<!-- Search Result Box -->|</section>|\Z)", re.S
)
_NAME = re.compile(r"<h1>(.*?)</h1>", re.S)
_KCAL = re.compile(r"class='cal'>\s*([\d.]+)")
_FIGURE = re.compile(r"(\w+):\s*<span class='amount'>\s*([\d.]+)")
_TITLE = re.compile(r"class='read-one'.*?<h1>(.*?)</h1>", re.S)
_AMOUNT = re.compile(r"id='main-(calory|protein|carbo|fat)-amount'>\s*([\d.]+)")
_UNITS = re.compile(r"<select id='rate-select'.*?</select>", re.S)
_UNIT = re.compile(r"<option[^>]*value='([\d.]+)'>(.*?)<", re.S)


@dataclass(frozen=True)
class Found:
    """Figures are per 100 grams."""

    id: int
    name: str
    kcal: float | None
    protein: float | None
    carbs: float | None
    fat: float | None


@dataclass(frozen=True)
class Unit:
    name: str
    grams: float


def _page(path: str, params: dict[str, object]) -> str:
    try:
        response = httpx.get(_BASE + path, params=params, timeout=8)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("food lookup failed: %s", type(exc).__name__)
        raise UnavailableError(N.LOOKUP_DOWN) from exc
    return response.text


def _words(text: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", text)).split())


def search(text: str) -> list[Found]:
    """The first page of what matches, best first."""
    found = []
    for food_id, box in _BOX.findall(_page("search.php", {"keyword": text})):
        name, kcal = _NAME.search(box), _KCAL.search(box)
        if name is None:
            continue
        figures = {
            _FIGURES[label]: float(value)
            for label, value in _FIGURE.findall(box) if label in _FIGURES
        }
        found.append(Found(
            id=int(food_id), name=_words(name[1])[:120], kcal=float(kcal[1]) if kcal else None,
            **{key: figures.get(key) for key in _FIGURES.values()},
        ))
    return found


def _units(page: str) -> list[Unit]:
    listed = _UNITS.search(page)
    named: dict[str, float] = {}
    for grams, name in _UNIT.findall(listed[0]) if listed else []:
        name = food_units.plain(_words(name))
        if name and float(grams) > 0:  # weights drop out: grams are always there
            named.setdefault(name, float(grams))
    return [Unit(name, grams) for name, grams in named.items()][:8]


def units(food_id: int) -> list[Unit]:
    """What one glass, one piece… of it weighs."""
    return _units(_page("read_one.php", {"id": food_id}))


def read(food_id: int) -> tuple[Found, list[Unit]] | None:
    """One food with its units; None when the library has no such page."""
    page = _page("read_one.php", {"id": food_id})
    name = _TITLE.search(page)
    if name is None or not _words(name[1]):
        return None
    amounts = {key: float(value) for key, value in _AMOUNT.findall(page)}
    return Found(
        id=food_id, name=_words(name[1])[:120], kcal=amounts.get("calory"),
        protein=amounts.get("protein"), carbs=amounts.get("carbo"), fat=amounts.get("fat"),
    ), _units(page)
