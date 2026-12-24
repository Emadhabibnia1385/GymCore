"""Daily calories: Mifflin-St Jeor, an activity factor, and a general macro split.

An estimate to start from, not a diet. Halves round up, as people expect; Python's own
`round` would send 158.5 to 158.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.models import Gender

ACTIVITY = {
    "sedentary": 1.2, "light": 1.375, "moderate": 1.55, "high": 1.725, "very_high": 1.9,
}
GOALS = ("loss", "maintain", "gain")
STEPS = (275, 550, 1100)  # about 0.25, 0.5 and 1 kg a week
FLOOR = {Gender.MALE: 1500, Gender.FEMALE: 1200}  # never suggest eating less than this
_PROTEIN_PER_KG = {"loss": 1.8, "maintain": 1.6, "gain": 1.8}
_FAT_SHARE = 0.25


@dataclass
class Calories:
    bmr: int
    maintain: int
    loss: list[int | None]  # gentle, normal, fast; None when it would not be a loss
    gain: list[int]
    target: int
    protein: int
    carbs: int
    fat: int


def _whole(value: float) -> int:
    return math.floor(value + 0.5)


def _five(value: float) -> int:
    return _whole(value / 5) * 5


def calculate(
    gender: Gender, age: int, height_cm: float, weight: float, activity: str, goal: str
) -> Calories:
    bmr = 10 * weight + 6.25 * height_cm - 5 * age + (5 if gender == Gender.MALE else -161)
    need = bmr * ACTIVITY[activity]
    maintain = _five(need)
    cuts = [max(_five(need - step), FLOOR[gender]) for step in STEPS]
    loss = [cut if cut < maintain else None for cut in cuts]
    gain = [_five(need + step) for step in STEPS]
    # With no safe cut left, losing weight is a talk with the coach: count for maintaining.
    target = {"loss": loss[1] or maintain, "maintain": maintain, "gain": gain[0]}[goal]
    protein = _whole(weight * _PROTEIN_PER_KG[goal])
    fat = _whole(target * _FAT_SHARE / 9)
    carbs = max(_whole((target - protein * 4 - fat * 9) / 4), 0)
    return Calories(_five(bmr), maintain, loss, gain, target, protein, carbs, fat)
