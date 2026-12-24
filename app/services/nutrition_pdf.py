"""A nutrition plan as a branded document on the training program's sheet.

    1. the target: a ring of calories per kind of day, its three macros beside it
    2. the week at a glance: each day's calories against the target, and the shopping list
    3. the week itself: seven days by the day's meals, and the coach's notes

Without a week only the first page is drawn.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.copy import nutrition_texts as N
from app.models import NutritionPlan
from app.services import branding, meals
from app.services.pdf_sheet import (
    BLACK,
    BOTTOM,
    FULL_W,
    INK,
    LINE,
    MARGIN,
    MUTED,
    PAGE_W,
    PERSIAN,
    SOFT,
    WHITE,
    BrandSheet,
    long_day,
    pdf_filename,
)
from app.services.schedule import WEEKDAY_NAMES

if TYPE_CHECKING:
    from app.services.nutrition import Day, Target

# Three hues a colour-blind reader can tell apart; web/src/index.css has the same ones.
_MACROS = (
    ("protein", N.PROTEIN, 4, (0, 184, 148)),
    ("carbs", N.CARBS, 4, (37, 125, 224)),
    ("fat", N.FAT, 9, (244, 114, 48)),
)
_MARGIN_GRAMS = 10  # the coach's own margin around every figure
_GAP = 6.0
_TRACK = (232, 236, 226)


def number(value: float) -> str:
    text = f"{value:,.2f}".rstrip("0").rstrip(".")
    return text.translate(PERSIAN).replace(",", "٬").replace(".", "٫")


def change_words(change: float) -> str:
    if change == 0:
        return N.PDF_CHANGE_NONE
    words = N.PDF_CHANGE_DOWN if change < 0 else N.PDF_CHANGE_UP
    return words.format(n=number(abs(change)))


def filename(plan: NutritionPlan) -> str:
    return pdf_filename(plan.person.name, plan.title or N.TITLE, plan.made_on)


NBSP = "\u00a0"


def item_text(item: dict) -> str:
    """«سینه مرغ ۷۰ گرم»; words alone stay as they are."""
    if not item.get("amount"):
        return item["name"]
    amount = f"{number(item['amount'])} {item.get('unit') or ''}".strip()
    return f"{item['name']} {amount.replace(' ', NBSP)}"  # «۴ ق غ» never breaks over two lines


class _Sheet(BrandSheet):
    def day(self, title: str, day: Day, target: Target, x: float, width: float, h: float) -> None:
        """One kind of day: the ring on the right, the macros in a column on its left."""
        y = self.y
        self.set_draw_color(*LINE)
        self.set_line_width(0.3)
        self.rect(x, y, width, h, style="D", round_corners=True, corner_radius=4)
        self.set_fill_color(*BLACK)
        self.rect(x + width - 62, y + 6, 56, 12, style="F", round_corners=True, corner_radius=3)
        self.words(title, x + width - 62, y + 6, 56, 12, 16, self.accent, "B", "C")
        facts = f"{N.PDF_ACTIVITY.format(activity=number(day.activity))} · "
        self.words(facts + change_words(day.change), x + 8, y + 6, width - 76, 12, 11.5, MUTED,
                   align="L")
        ring = min(h - 34, width * 0.46)
        top = y + 22 + (h - 30 - ring) / 2
        self._ring(target, x + width - 9 - ring, top, ring)
        cards_w = width - ring - 27
        each = (h - 30 - 2 * _GAP) / 3
        for n, (key, name, kcal, color) in enumerate(_MACROS):
            self._macro(name, getattr(target, key), kcal, target, color, x + 9,
                        y + 23 + n * (each + _GAP), cards_w, each)

    def _ring(self, target: Target, x: float, y: float, size: float) -> None:
        energy = [getattr(target, key) * kcal for key, _, kcal, _ in _MACROS]
        gap, start = 2.4, 90.0
        for value, (*_, color) in zip(energy, _MACROS, strict=True):
            sweep = 360 * value / (sum(energy) or 1)
            if sweep > gap:
                self.set_fill_color(*color)
                self.solid_arc(x, y, size, start - sweep + gap / 2, start - gap / 2, style="F")
            start -= sweep
        hole = size * 0.72
        inset = (size - hole) / 2
        self.set_fill_color(*WHITE)
        self.ellipse(x + inset, y + inset, hole, hole, style="F")
        middle = y + size / 2
        self.words(number(target.calories), x + inset, middle - size * 0.13, hole, size * 0.18,
                   size * 0.42, INK, align="C", family="VazirBlack")
        self.words(N.PDF_KCAL_DAY, x + inset, middle + size * 0.08, hole, size * 0.08,
                   size * 0.13, MUTED, align="C")

    def _macro(
        self, name: str, grams: int, kcal: int, target: Target, color: tuple,
        x: float, y: float, w: float, h: float,
    ) -> None:
        self.set_fill_color(*SOFT)
        self.rect(x, y, w, h, style="F", round_corners=True, corner_radius=3)
        self.set_fill_color(*color)
        self.rect(x + w - 2, y + 4, 2, h - 8, style="F")
        share = grams * kcal / target.calories if target.calories else 0
        half, right = (w - 16) / 2, x + w - 8
        middle = y + (h - 6) / 2  # of what stands over the bar
        self.words(name, right - half, middle - 8, half, 8, 17, INK, "B")
        text = N.PDF_SHARE.format(percent=number(round(share * 100)), kcal=number(grams * kcal))
        self.words(text, right - 1.12 * half, middle + 1.5, 1.12 * half, 6, 11, MUTED)
        self.words(f"{number(grams)} {N.GRAM}", x + 6, middle - 9.5, half, 11, 25, INK,
                   align="L", family="VazirBlack")
        low, high = number(max(0, grams - _MARGIN_GRAMS)), number(grams + _MARGIN_GRAMS)
        self.words(N.PDF_RANGE.format(low=low, high=high), x + 6, middle + 1.5, 0.86 * half, 6,
                   11, MUTED, align="L")
        bar_y, bar_w = y + h - 7.5, w - 15
        self.set_fill_color(*_TRACK)
        self.rect(x + 6, bar_y, bar_w, 2.6, style="F", round_corners=True, corner_radius=1.3)
        filled = max(2.7, bar_w * min(1, share))
        self.set_fill_color(*color)
        self.rect(x + 6 + bar_w - filled, bar_y, filled, 2.6, style="F", round_corners=True,
                  corner_radius=1.3)

    def panel(self, title: str, lines: list[str], x: float, y: float, w: float) -> None:
        h = _panel_height(lines)
        self.set_fill_color(*SOFT)
        self.rect(x, y, w, h, style="F", round_corners=True, corner_radius=3)
        self.set_fill_color(*self.accent)
        self.rect(x + w - 1.6, y + 4, 1.6, h - 8, style="F")
        self.words(title, x + 7, y + 3.5, w - 14, 7, 13, INK, "B")
        for n, line in enumerate(lines):
            self.words(line, x + 7, y + 12.5 + n * _LINE_H, w - 14, _LINE_H, _TEXT, INK)

    # --- the week at a glance ---

    def glance(self, week: dict, targets: list[Target]) -> None:
        sums = [meals.day_sums(day) for day in week["days"]]
        top, chart_h = self.y, 0.0
        if any(day["kcal"] for day in sums):
            chart_h = 118.0
            tiles_w = 124.0
            self._week_chart(sums, targets, MARGIN + tiles_w + _GAP, top,
                             FULL_W - tiles_w - _GAP, chart_h)
            self._averages(sums, MARGIN, top, tiles_w, chart_h)
            chart_h += _GAP
        if rows := meals.shopping(week):
            self._shopping(rows, top + chart_h)

    def _titled(self, title: str, hint: str, x: float, y: float, w: float, h: float) -> None:
        self.set_draw_color(*LINE)
        self.set_line_width(0.3)
        self.rect(x, y, w, h, style="D", round_corners=True, corner_radius=4)
        self.words(title, x + w - 130, y + 5, 122, 8, 16, INK, "B")
        self.words(hint, x + 8, y + 5, w - 140, 8, 10.5, MUTED, align="L")

    def _week_chart(
        self, sums: list[dict], targets: list[Target], x: float, y: float, w: float, h: float
    ) -> None:
        self._titled(N.PDF_GLANCE, N.PDF_GLANCE_HINT, x, y, w, h)
        base, room = y + h - 16, h - 48
        tallest = max(*(d["kcal"] for d in sums), *(t.calories for t in targets))
        slot, bar = (w - 16) / meals.DAYS, 17.0
        self.set_fill_color(*INK)
        self.rect(x + 8, base, w - 16, 0.4, style="F")
        for n, (day, target) in enumerate(zip(sums, targets, strict=True)):
            middle = x + w - 8 - slot * (n + 0.5)  # شنبه stands on the right
            self._bar(day, middle - bar / 2, base, bar, room / tallest)
            goal = base - target.calories * room / tallest
            self.set_draw_color(*INK)
            self.set_line_width(0.5)
            self.set_dash_pattern(dash=1.6, gap=1.2)
            self.line(middle - bar / 2 - 3.5, goal, middle + bar / 2 + 3.5, goal)
            self.set_dash_pattern()
            top = min(goal, base - day["kcal"] * room / tallest)
            self.words(number(round(day["kcal"])), middle - slot / 2, top - 8, slot, 7, 14, INK,
                       "B", "C")
            self.words(WEEKDAY_NAMES[n], middle - slot / 2, base + 2.5, slot, 8, 12.5, INK, "B",
                       "C")
        left = x + w - 8  # the legend, under the title
        for _, name, _, color in _MACROS:
            self.set_fill_color(*color)
            self.rect(left - 4, y + 17, 4, 4, style="F", round_corners=True, corner_radius=1)
            self.words(name, left - 34, y + 15.5, 29, 7, 11, MUTED)
            left -= 38

    def _bar(self, day: dict, x: float, base: float, w: float, scale: float) -> None:
        """The day's calories, split by what they come from."""
        energy = [day[key] * kcal for key, _, kcal, _ in _MACROS]
        for value, (*_, color) in zip(energy, _MACROS, strict=True):
            height = day["kcal"] * scale * value / (sum(energy) or 1)
            if height > 0.6:
                self.set_fill_color(*color)
                self.rect(x, base - height, w, height - 0.6, style="F")
            base -= height

    def _averages(self, sums: list[dict], x: float, y: float, w: float, h: float) -> None:
        tiles = [("kcal", N.CALORIES, N.KCAL, self.accent)]
        tiles += [(key, name, N.GRAM, color) for key, name, _, color in _MACROS]
        gap = 4.0
        each = (h - 3 * gap) / 4
        for n, (key, name, unit, color) in enumerate(tiles):
            top = y + n * (each + gap)
            self.set_fill_color(*SOFT)
            self.rect(x, top, w, each, style="F", round_corners=True, corner_radius=3)
            self.set_fill_color(*color)
            self.rect(x + w - 2, top + 4, 2, each - 8, style="F")
            self.words(name, x + w / 2, top + each / 2 - 8, w / 2 - 8, 8, 15, INK, "B")
            self.words(N.PDF_AVERAGE, x + w / 2, top + each / 2 + 0.5, w / 2 - 8, 6, 10.5, MUTED)
            value = number(round(sum(day[key] for day in sums) / meals.DAYS))
            self.words(f"{value} {unit}", x + 6, top, w / 2 - 6, each, 19, INK, align="L",
                       family="VazirBlack")

    def _shopping(self, rows: list[tuple[str, float, str]], y: float) -> None:
        h, columns = BOTTOM - y, 5
        self._titled(N.PDF_SHOPPING, N.PDF_SHOPPING_HINT, MARGIN, y, FULL_W, h)
        lines = -(-len(rows) // columns)
        line_h = min(12.0, (h - 22) / lines)
        width = (FULL_W - 16 - 8 * (columns - 1)) / columns
        size = min(13.0, line_h * 1.6)
        for n, (name, amount, unit) in enumerate(rows):
            x = MARGIN + FULL_W - 8 - width - (n // lines) * (width + 8)
            top = y + 17 + (n % lines) * line_h
            if n % lines:
                self.set_draw_color(*LINE)
                self.set_line_width(0.2)
                self.line(x, top, x + width, top)
            self.words(name, x + width * 0.36, top, width * 0.64, line_h, size, INK)
            self.words(f"{number(amount)} {unit}", x, top, width * 0.36, line_h, size, INK, "B",
                       "L")

    # --- the week itself ---

    def week(self, week: dict, notes: list[str], size: float) -> None:
        """Seven rows, one column per meal, the day on the right."""
        self.size = size
        kinds = any(day["rest"] for day in week["days"])
        width = (FULL_W - _DAY_W) / len(week["meals"])
        cells = [
            [self.lines(" + ".join(item_text(i) for i in meal), width - 5, size) if meal else []
             for meal in day["meals"]]
            for day in week["days"]
        ]
        self._meal_heads(week, width)
        need = [max(_ROW_MIN, max(map(len, row)) * size * _LEADING + 4) for row in cells]
        note_h = 13 + len(notes) * size * _LEADING if notes else 0
        spare = BOTTOM - self.y - sum(need) - note_h - (3 if notes else 0)
        grow = max(0.0, min(spare / meals.DAYS, 9.0))  # an airy week, never a stretched one
        for n, (day, row) in enumerate(zip(week["days"], cells, strict=True)):
            height = need[n] + grow
            if self.y + height > BOTTOM + 0.01:
                self.add_page()
                self._meal_heads(week, width)
            self._day_row(n, day, row, width, height, kinds)
        if notes:
            if self.y + 3 + note_h > BOTTOM + 0.01:
                self.add_page()
            self._notes(notes, self.y + 3, note_h)

    def _meal_heads(self, week: dict, width: float) -> None:
        y = self.y
        for n, meal in enumerate(week["meals"]):
            x = _MEALS_RIGHT - (n + 1) * width
            self.set_fill_color(*BLACK)
            self.rect(x + 0.8, y, width - 1.6, 13, style="F", round_corners=True, corner_radius=3)
            timed = bool(meal.get("time"))
            self.words(meal["title"], x + 2, y + (1 if timed else 2.5), width - 4, 7, 14,
                       self.accent, "B", "C")
            if timed:
                time = meal["time"].translate(PERSIAN)
                self.words(time, x + 2, y + 7.2, width - 4, 5, 9.5, WHITE, align="C")
        self.set_y(y + 14.5)

    def _day_row(
        self, n: int, day: dict, row: list[list[str]], width: float, height: float, kinds: bool
    ) -> None:
        y, h = self.y, height - 1.5
        if n % 2 == 0:
            self.set_fill_color(*SOFT)
            self.rect(MARGIN, y, FULL_W - _DAY_W, h, style="F", round_corners=True,
                      corner_radius=3)
        x = _MEALS_RIGHT + 1.5
        self.set_fill_color(*self.accent)
        self.rect(x, y, _DAY_W - 1.5, h, style="F", round_corners=True, corner_radius=3)
        middle = y + h / 2
        self.words(WEEKDAY_NAMES[n], x, middle - (6.5 if kinds else 4), _DAY_W - 1.5, 8, 14, BLACK,
                   "B", "C")
        if kinds:
            kind = N.KIND_REST if day["rest"] else N.KIND_TRAINING
            self.words(kind, x, middle + 1, _DAY_W - 1.5, 5, 9.5, BLACK, align="C")
        step = self.size * _LEADING
        for m, lines in enumerate(row):
            left = _MEALS_RIGHT - (m + 1) * width
            if m + 1 < len(row):
                self.set_draw_color(*LINE)
                self.set_line_width(0.2)
                self.line(left, y + 2, left, y + h - 2)
            top = middle - len(lines) * step / 2
            for k, line in enumerate(lines):
                self.words(line, left + 2, top + k * step, width - 4, step, self.size, INK,
                           align="C")
        self.set_y(y + height)

    def _notes(self, notes: list[str], y: float, h: float) -> None:
        self.set_fill_color(*SOFT)
        self.rect(MARGIN, y, FULL_W, h, style="F", round_corners=True, corner_radius=3)
        self.set_fill_color(*self.accent)
        self.rect(MARGIN + FULL_W - 1.6, y + 3, 1.6, h - 6, style="F")
        self.words(N.PDF_NOTES, MARGIN + 7, y + 2.5, FULL_W - 14, 7, 13, INK, "B")
        step = self.size * _LEADING
        for n, line in enumerate(notes):
            self.words(line, MARGIN + 7, y + 10 + n * step, FULL_W - 14, step, self.size, INK)


_LINE_H, _TEXT = 6.6, 11.0
_DAY_W, _ROW_MIN = 28.0, 17.0
_MEALS_RIGHT = PAGE_W - MARGIN - _DAY_W
_LEADING = 0.52  # millimetres of line for each point of type
_SIZES = (12.5, 11.5, 10.5, 9.5, 8.5, 7.5)  # of the week's table, the roomiest that fits


def _panel_height(lines: list[str]) -> float:
    return 16 + _LINE_H * len(lines)


def render(plan: NutritionPlan, days: list[tuple[str, Day, Target]]) -> bytes:
    look = branding.look_of(plan)
    if plan.week is None:
        return bytes(_drawn(look, plan, days, _SIZES[0], 1, {}).output())
    wrapped: dict[tuple, list[str]] = {}  # breaking text into lines is slow: do it once
    size = _SIZES[-1]
    for size in _SIZES:
        pages = _drawn(look, plan, days, size, 1, wrapped).page_no()
        if pages <= 3:
            break
    return bytes(_drawn(look, plan, days, size, pages, wrapped).output())


def _drawn(
    look: branding.Look, plan: NutritionPlan, days: list[tuple[str, Day, Target]],
    size: float, total: int, wrapped: dict[tuple, list[str]],
) -> _Sheet:
    profile = plan.person.body_profile
    body = N.PDF_BODY_VALUE.format(
        age=number(plan.age), height=number(plan.height_cm), weight=number(plan.weight)
    )
    facts = [(N.PDF_STUDENT, plan.person.name), (N.PDF_DATE, long_day(plan.made_on))]
    if profile is not None and profile.goal:
        facts.append((N.PDF_GOAL, profile.goal))
    facts += [(N.PDF_BODY, body), (N.PDF_BMR, f"{number(days[0][2].bmr)} {N.KCAL}")]
    sheet = _Sheet(
        look, head=N.PDF_HEAD, heading=plan.title or N.TITLE, facts=facts, total=total,
        title=filename(plan).removesuffix(".pdf"), wrapped=wrapped,
    )
    sheet.add_page()
    _target_page(sheet, plan, days)
    if plan.week is not None:
        rest = days[-1][2]
        targets = [rest if day["rest"] else days[0][2] for day in plan.week["days"]]
        sheet.add_page()
        sheet.glance(plan.week, targets)
        sheet.add_page()
        notes = [line for text in (plan.note or "").splitlines() if text.strip()
                 for line in sheet.lines(text.strip(), FULL_W - 16, size)]
        sheet.week(plan.week, notes, size)
    return sheet


def _target_page(
    sheet: _Sheet, plan: NutritionPlan, days: list[tuple[str, Day, Target]]
) -> None:
    half = (FULL_W - _GAP) / 2
    # With a week the notes stand under it, where the student looks every day.
    note = sheet.lines(plan.note, half - 16, _TEXT) if plan.note and plan.week is None else []
    guide = list(N.PDF_GUIDE_LINES)
    foot_h = max(_panel_height(note), _panel_height(guide))
    day_h = BOTTOM - sheet.y - foot_h - _GAP
    top, width = sheet.y, (FULL_W - _GAP * (len(days) - 1)) / len(days)
    for n, (title, day, target) in enumerate(days):  # the first day stands on the right
        sheet.set_y(top)
        sheet.day(title, day, target, MARGIN + (len(days) - 1 - n) * (width + _GAP), width, day_h)
    foot = top + day_h + _GAP
    if note:
        sheet.panel(N.PDF_NOTE, note, MARGIN + half + _GAP, foot, half)
    sheet.panel(N.PDF_GUIDE, guide, MARGIN, foot, half if note else FULL_W)
