"""The amounts of a written day, moved until it meets its calories and its macros.

The same arithmetic as web/src/features/nutrition/scale.ts, which does it while the coach
types: first every known amount by one share, then by single steps, one food up or two foods at
once (more chicken, less rice), while the day gets nearer. Foods never change; free words and
foods without calories stay as they are.
"""

from __future__ import annotations

import math
from copy import deepcopy
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.services.meals import day_sums, item_sums

if TYPE_CHECKING:
    from app.services.nutrition import Target

_LEAST, _MOST = 0.4, 2.5  # how far one food may go from its even share
_KCAL_PER_GRAM = 10  # ten kilocalories off weigh as much as one gram off
_STRAY = 2  # what doubling a food costs, in squared grams: spreads a change over several foods
_NEAR = 3  # closer than this, in grams, is on target
_MACROS = ("protein", "carbs", "fat")


@dataclass
class _Line:
    item: dict
    even: float
    step: float
    low: float
    high: float
    per: tuple[float, ...]  # what one unit of it adds, in the space of `_off`

    def stray(self, amount: float) -> float:
        return _STRAY * ((amount - self.even) / self.even) ** 2


def _point(sums: dict[str, float]) -> tuple[float, ...]:
    return (sums["kcal"] / _KCAL_PER_GRAM, *(sums[macro] for macro in _MACROS))


def _off(day: dict, target: Target) -> list[float]:
    aim = (target.calories / _KCAL_PER_GRAM, target.protein, target.carbs, target.fat)
    return [have - want for have, want in zip(_point(day_sums(day)), aim, strict=True)]


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def _lines(day: dict, share: float) -> list[_Line]:
    lines = []
    for item in (item for meal in day["meals"] for item in meal):
        if not item.get("amount") or item_sums(item)["kcal"] <= 0:
            continue
        step = 5 if item["unit_grams"] == 1 else 0.5
        even = item["amount"] * share
        item["amount"] = max(step, math.floor(even / step + 0.5) * step)
        lines.append(_Line(
            item, even, step, max(step, even * _LEAST), max(item["amount"], even * _MOST),
            _point(item_sums({**item, "amount": 1})),
        ))
    return lines


def _best_move(lines: list[_Line], off: list[float]) -> list[tuple[_Line, float]]:
    """The step, or the two steps, that bring the day nearest; nothing when none is worth it."""
    moves = []
    for line in lines:
        now = line.item["amount"]
        for by in (line.step, -line.step):
            if line.low <= now + by <= line.high:
                change = [value * by for value in line.per]
                cost = line.stray(now + by) - line.stray(now)
                gain = -2 * _dot(off, change) - _dot(change, change) - cost
                moves.append((gain, line, by, change))
    # Two steps together gain what each one gains, less how much they pull the same way.
    best, best_gain = [], 0.01
    for at, (gain, line, by, change) in enumerate(moves):
        if gain > best_gain:
            best, best_gain = [(line, by)], gain
        for other_gain, other, other_by, other_change in moves[at + 1:]:
            if other is line:
                continue
            both = gain + other_gain - 2 * _dot(change, other_change)
            if both > best_gain:
                best, best_gain = [(line, by), (other, other_by)], both
    return best


def fit_day(day: dict, target: Target) -> dict:
    day = deepcopy(day)
    kcal = day_sums(day)["kcal"]
    if kcal <= 0 or target.calories <= 0:
        return day
    lines = _lines(day, target.calories / kcal)
    while moves := _best_move(lines, _off(day, target)):
        for line, by in moves:
            line.item["amount"] += by
    return day


def off_target(day: dict, target: Target) -> dict[str, int]:
    """What is still off, in whole grams: more than zero is too much."""
    sums = day_sums(day)
    off = {macro: math.floor(sums[macro] - getattr(target, macro) + 0.5) for macro in _MACROS}
    return {macro: grams for macro, grams in off.items() if abs(grams) > _NEAR}
