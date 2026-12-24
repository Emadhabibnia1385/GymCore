"""A built program as a branded landscape A3 PDF: what the student keeps and takes to the gym.

Drawn with fpdf2 (pure Python plus HarfBuzz for Persian shaping), so a server needs no
system package for it. Figures a program never uses get no column at all.
"""

from __future__ import annotations

import re
from bisect import bisect_left
from pathlib import Path
from urllib.parse import quote_plus

import segno
from PIL import Image
from sqlalchemy.orm import object_session

from app.copy import workouts_texts as W
from app.core.config import get_settings
from app.models import Exercise, Workout, WorkoutItem, WorkoutSection, WorkoutSet
from app.services import branding
from app.services import exercises as exercises_service
from app.services.pdf_sheet import (
    BLACK,
    BOTTOM,
    FULL_W,
    HEAD_H,
    INK,
    LINE,
    MARGIN,
    MUTED,
    PERSIAN,
    SOFT,
    WHITE,
    BrandSheet,
    long_day,
    pdf_filename,
)
from app.services.records import Figures

# The template is fixed; only the rows get shorter, one step at a time, until the program fits
# a single page.
_ROW_HEIGHTS = (30.0, 27.0, 24.5, 22.0, 19.5, 17.5, 15.5, 13.5, 12.0, 10.5)
# The rows stand in two columns. Each reads from the left, as the exercise names do: number,
# name, picture, then the figures.
_GUTTER = 5.0
_COLUMN_W = (FULL_W - _GUTTER) / 2
_NAME_W, _PICTURE_W = 58.0, 56.0
_FIGURE_SIZE, _NOTE_SIZE, _NOTE_H = 11.0, 9.5, 5.5
_PLUS_W = 5.0  # the «+» between the two pictures of a superset

_UNITS = ((re.compile(r"^([\d.\-–]+)\s*(?:min|m|دقیقه)$", re.I), W.UNIT_MINUTES),
          (re.compile(r"^([\d.\-–]+)\s*(?:s|sec|ثانیه)$", re.I), W.UNIT_SECONDS))


def filename(workout: Workout) -> str:
    """«سارا احمدی - برنامه هفته اول - 1404-03-31.pdf»"""
    return pdf_filename(workout.person.name, workout.title, workout.program_date)


def video_url(name: str) -> str:
    """A YouTube search for the movement: unlike a chosen video, it never goes missing."""
    return W.VIDEO_SEARCH.format(query=quote_plus(W.VIDEO_QUERY.format(name=name)))


def share_url(workout: Workout) -> str | None:
    """The same program with its pictures moving, open to whoever holds the file."""
    base = get_settings().app_base_url.rstrip("/")
    return f"{base}/p/{workout.share_code}" if base and workout.share_code else None


def _figure(value: str | None) -> str:
    value = (value or "").strip()
    if not value or value == "-":
        return "—"
    for pattern, unit in _UNITS:
        if match := pattern.match(value):
            value = unit.format(n=match[1])
    return value.translate(PERSIAN) if not re.search("[A-Za-z]", value) else value


def _facts(workout: Workout, goal: str | None) -> list[tuple[str, str]]:
    facts = [(W.PDF_STUDENT, workout.person.name), (W.PDF_DATE, long_day(workout.program_date))]
    if goal:
        facts.append((W.PDF_GOAL, goal))
    if workout.rest_between:
        facts.append((W.PDF_REST_BETWEEN, _figure(workout.rest_between)))
    return facts


def _places(paths: list[Path], width: float, height: float) -> list[tuple[float, ...]]:
    """Where a movement's pictures stand: start then peak, side by side or, when that shows the
    figure larger, one above the other."""
    if len(paths) == 1:
        return [(0, 0, width, height)]
    with Image.open(paths[0]) as image:
        shape = image.width / image.height
    half, low = (width - 1) / 2, (height - 1) / 2
    if min(half, height * shape) >= min(width, low * shape):
        return [(0, 0, half, height), (half + 1, 0, half, height)]
    return [(0, 0, width, low), (0, low + 1, width, low)]


class _Sheet(BrandSheet):
    def __init__(
        self, look: branding.Look, workout: Workout, goal: str | None, row_min: float, total: int,
        measuring: bool, wrapped: dict[tuple, list[str]], known: Figures,
        pictures: dict[int, list[list[Path]]],
    ) -> None:
        super().__init__(
            look, head=W.PDF_HEAD, heading=workout.title, facts=_facts(workout, goal), total=total,
            title=filename(workout).removesuffix(".pdf"), wrapped=wrapped,
        )
        self.workout, self.row_min = workout, row_min
        self.measuring = measuring  # only counting pages: the pictures can wait
        shrink = row_min / _ROW_HEIGHTS[0]
        self.line_h, self.name_h = 8 * shrink**0.5, 5.6 * shrink**0.25
        self.name_size, self.title_h = 11 * shrink**0.15, 9 * shrink**0.35
        self.known, self.pictures = known, pictures
        used = {k for i in workout.items for s in i.sets for k in W.PDF_COLUMNS
                if _figure(self._value(i, s, k)) != "—"}
        self.columns = [k for k in W.PDF_COLUMNS if k in used] or ["sets", "reps"]

    def _value(self, item: WorkoutItem, line: WorkoutSet, key: str) -> str | None:
        if key == "one_rm":
            return self.known.one_rm(item)
        return self.known.weight(item, line) if key == "weight" else getattr(line, key)

    @property
    def picture_x(self) -> float:
        return self.left + _NAME_W

    @property
    def figures_x(self) -> float:
        return self.picture_x + _PICTURE_W

    def room(self, height: float) -> bool:
        """Make room for a block; True when it starts a new column or page."""
        if self.y + height <= BOTTOM:
            return False
        if self.left == MARGIN:
            self.left += _COLUMN_W + _GUTTER
            self.set_y(self.top)
        else:
            self.add_page()
        return True

    # --- the program ---

    def section(self, section: WorkoutSection, items: list[WorkoutItem]) -> None:
        gap = self.row_min / 11
        whole = self.title_h + 1.5 + sum(self.item_height(item) + gap for item in items)
        together = whole <= BOTTOM - self.top
        self.room(whole if together else self.title_h + 1.5 + self.item_height(items[0]))
        self._heading(section, items)
        for number, item in enumerate(items, start=1):
            if self.room(self.item_height(item)):
                self._heading(section, items)
            self.item(item, number)
        self.y += 3 * self.row_min / _ROW_HEIGHTS[0]

    def _heading(self, section: WorkoutSection, items: list[WorkoutItem]) -> None:
        y = self.y
        title = W.PDF_SECTION[section.value]
        size = 1.4 * self.title_h
        self.set_font("Vazir", "B", size)
        width = self.get_string_width(title) + 10
        self.set_fill_color(*BLACK)
        self.rect(self.left, y, width, self.title_h, style="F", round_corners=True, corner_radius=2)
        self.words(title, self.left, y, width, self.title_h, size, self.accent, "B", "C")
        if any(i.sets for i in items):
            for x, w, key in self._cells():
                self.words(W.PDF_COLUMNS[key], x, y, w, self.title_h, _FIGURE_SIZE - 1.5, MUTED,
                           "B", "C")
        self.set_y(y + self.title_h + 1.5)

    def _cells(self) -> list[tuple[float, float, str]]:
        width = (_COLUMN_W - _PICTURE_W - _NAME_W - 2) / len(self.columns)
        return [(self.figures_x + n * width, width, key) for n, key in enumerate(self.columns)]

    def _names(self, item: WorkoutItem) -> list[str]:
        names = [item.exercise.name if item.exercise else item.name or "",
                 item.pair.name if item.pair else ""]
        return [n for n in names if n]

    def _movement(self, item: WorkoutItem) -> Exercise | None:
        """Cardio written as plain words («Treadmill») still finds its picture in the bank."""
        if item.exercise is not None or not item.name:
            return item.exercise
        return exercises_service.find_by_name(object_session(item), item.name)

    def _pictures(self, item: WorkoutItem) -> list[list[Path]]:
        """For each movement, its start and its peak; one picture when it has no other."""
        if item.id not in self.pictures:
            ends = [exercises_service.ends(e) for e in (self._movement(item), item.pair) if e]
            self.pictures[item.id] = [[e[k] for k in exercises_service.ENDS if k in e]
                                      for e in ends if e]
        return self.pictures[item.id]

    def _note_lines(self, item: WorkoutItem) -> list[str]:
        return self.lines(item.note, _COLUMN_W - 10, _NOTE_SIZE) if item.note else []

    def _name_lines(self, item: WorkoutItem) -> list[tuple[str, str | None]]:
        """The words beside the number, each with the movement it names (None: the faint ones)."""
        lines: list[tuple[str, str | None]] = []
        for n, name in enumerate(self._names(item)):
            if n:
                lines.append((f"+ {W.PDF_SUPERSET}", None))
            parts = self.lines(name, _NAME_W - 18, self.name_size, "B")
            lines += [(line, name) for line in parts]
        return lines

    def item_height(self, item: WorkoutItem) -> float:
        if not (item.sets or self._pictures(item)):
            body = min(11.0, self.row_min / 1.7)
        else:
            body = max(self.row_min, len(item.sets) * self.line_h + 2)
        body = max(body, len(self._name_lines(item)) * self.name_h + 1.5)
        return body + _NOTE_H * len(self._note_lines(item)) + (2 if item.note else 0)

    def item(self, item: WorkoutItem, number: int) -> None:
        notes, height = self._note_lines(item), self.item_height(item)
        y = self.y
        body = height - _NOTE_H * len(notes) - (2 if notes else 0)
        self.set_draw_color(*LINE)
        self.set_line_width(0.25)
        self.rect(self.left, y, _COLUMN_W, height, style="D", round_corners=True,
                  corner_radius=2.5)
        self._name(item, number, self.left + 3, y, body)
        self._draw_pictures(self._pictures(item), y, body)
        self._figures(item, y, body)
        for n, line in enumerate(notes):
            self.words(line, self.left + 5, y + body + _NOTE_H * n, _COLUMN_W - 10, _NOTE_H,
                       _NOTE_SIZE, MUTED)
        self.set_y(y + height + self.row_min / 11)

    def _draw_pictures(self, movements: list[list[Path]], y: float, body: float) -> None:
        if not movements or self.measuring:
            return
        width = (_PICTURE_W - 2 - _PLUS_W * (len(movements) - 1)) / len(movements)
        for n, paths in enumerate(movements):
            x = self.picture_x + 1 + n * (width + _PLUS_W)
            for path, place in zip(paths, _places(paths, width, body - 2), strict=True):
                left, top, w, h = place
                self.image(path, x + left, y + 1 + top, w, h, keep_aspect_ratio=True)
            if n:
                self.words("+", x - _PLUS_W, y + body / 2 - 3, _PLUS_W, 6, 15, INK, "B", "C")

    def _name(self, item: WorkoutItem, number: int, left: float, y: float, body: float) -> None:
        self.set_fill_color(*self.accent)
        middle = y + body / 2
        self.rect(left, middle - 3.5, 7, 7, style="F", round_corners=True, corner_radius=1.8)
        self.words(str(number).translate(PERSIAN), left, middle - 3.5, 7, 7, 11, BLACK, "B", "C")
        width = _NAME_W - 14
        lines = self._name_lines(item)
        top = middle - len(lines) * self.name_h / 2
        for n, (line, name) in enumerate(lines):
            row = top + n * self.name_h
            self.words(line, left + 9.5, row, width, self.name_h, self.name_size if name else 8.5,
                       INK if name else MUTED, "B" if name else "", "L")
            if name:
                self.link(left + 9.5, row, width, self.name_h, video_url(name))
                if n == 0 or lines[n - 1][1] != name:
                    end = left + 9.5 + self.get_string_width(line)
                    self._play(end + 2.5, row + self.name_h / 2)

    def _play(self, x: float, middle: float) -> None:
        """A small «play» beside the name: the name opens a video."""
        self.set_fill_color(*BLACK)
        self.rect(x, middle - 1.4, 4, 2.8, style="F", round_corners=True, corner_radius=0.8)
        self.set_fill_color(*self.accent)
        self.polygon([(x + 1.5, middle - 0.8), (x + 1.5, middle + 0.8), (x + 2.8, middle)],
                     style="F")

    def _figures(self, item: WorkoutItem, y: float, body: float) -> None:
        if not item.sets:
            self._minutes(item, y, body)
            return
        top = y + (body - len(item.sets) * self.line_h) / 2
        cells, start = self._cells(), self.figures_x
        if cells[0][2] == "one_rm":  # one figure for the whole exercise, whatever its sets
            x, w, _ = cells.pop(0)
            start = x + w
            value = _figure(self.known.one_rm(item))
            color = MUTED if value == "—" else INK
            self.words(value, x, y, w, body, _FIGURE_SIZE, color, align="C")
        for n, line in enumerate(item.sets):
            row = top + n * self.line_h
            if n:
                self.set_draw_color(*LINE)
                self.line(start, row, self.left + _COLUMN_W - 2, row)
            for x, w, key in cells:
                value = _figure(self._value(item, line, key))
                color = MUTED if value == "—" else INK
                bold = "B" if key in ("sets", "reps") else ""
                self.words(value, x, row, w, self.line_h, _FIGURE_SIZE, color, bold, "C")

    def _minutes(self, item: WorkoutItem, y: float, body: float) -> None:
        amount = " + ".join(
            _figure(f"{v} min" if v.isdigit() else v) for v in (item.amount, item.pair_amount) if v
        )
        speed = _figure(item.speed)
        facts = [(W.PDF_TIME, amount)] if amount else []
        facts += [(W.PDF_SPEED, speed)] if speed != "—" else []
        for n, (label, value) in enumerate(facts):
            each = (_COLUMN_W - _NAME_W - _PICTURE_W) / 2 - 6
            x = self.figures_x + (each + 2) * n
            self.words(label, x, y + body / 2 - 5, each, 4.5, 8.5, MUTED, align="C")
            self.words(value, x, y + body / 2 - 0.3, each, 5.5, 11.5, INK, "B", "C")

    def closing(self) -> None:
        if self.workout.note:
            lines = self.lines(self.workout.note, _COLUMN_W - 12, 11)
            self._panel(W.PDF_NOTE, lines, 11, INK)
        items = self.workout.items
        keys = [k for k in self.columns if k in W.PDF_GUIDE_LINES]
        if any("AMAP" in (s.reps or "").upper() for i in items for s in i.sets):
            keys.append("AMAP")
        guide = [W.PDF_VIDEO_HINT] if items else []
        guide += [W.PDF_GUIDE_LINES[k] for k in keys]
        if guide:
            self._panel(W.PDF_GUIDE, guide, 9, MUTED, 2)

    def _panel(
        self, title: str, lines: list[str], size: float, color: tuple, columns: int = 1
    ) -> None:
        width = (_COLUMN_W - 11) / columns
        per_page = int((BOTTOM - 55) // 6.2)
        for start in range(0, len(lines), per_page):
            part = lines[start:start + per_page]
            height = 11 + -(-len(part) // columns) * 6.2
            self.room(height)
            y = self.y
            self.set_fill_color(*SOFT)
            self.rect(self.left, y, _COLUMN_W, height, style="F", round_corners=True,
                      corner_radius=2.5)
            self.set_fill_color(*self.accent)
            self.rect(self.left + _COLUMN_W - 1.2, y + 2.5, 1.2, height - 5, style="F")
            self.words(title, self.left + 5, y + 2, _COLUMN_W - 11, 6, 11, INK, "B")
            for n, line in enumerate(part):
                x = self.left + 5 + (columns - 1 - n % columns) * width
                self.words(line, x, y + 8.8 + n // columns * 6.2, width, 6.2, size, color)
            self.set_y(y + height + 2)

    def header(self) -> None:
        super().header()
        url = share_url(self.workout)
        if url and self.page_no() == 1:
            below = self.y
            self._share(url)
            self.set_y(below)

    def _share(self, url: str) -> None:
        """In the black header, beside the wordmark: a code to scan, and the same link
        written out, so that it can be tapped, read or copied."""
        side, x, y = HEAD_H - 3, MARGIN + 70, 1.5
        self.set_fill_color(*WHITE)
        self.rect(x, y, side, side, style="F", round_corners=True, corner_radius=1.2)
        rows = [list(row) for row in segno.make(url, error="m", micro=False).matrix]
        dot = (side - 2.4) / len(rows)
        self.set_fill_color(*BLACK)
        for r, row in enumerate(rows):
            start = None
            for c, dark in enumerate([*row, 0]):  # one box a run: seams would blur the code
                if dark and start is None:
                    start = c
                elif not dark and start is not None:
                    self.rect(x + 1.2 + start * dot, y + 1.2 + r * dot, (c - start) * dot, dot,
                              style="F")
                    start = None
        left, wide = x + side + 3, 84.0
        self.words(W.PDF_SHARE, left, 2.4, wide, 5.5, 11, self.accent, "B", "L")
        self.words(W.PDF_SHARE_HINT, left, 7.9, wide, 5, 8.5, WHITE, align="L")
        self.words(url.split("://", 1)[-1], left, 13.2, wide, 6, 11.5, self.accent, "BU", "L")
        self.link(x, y, side + 3 + wide, side, url)

    def draw(self) -> None:
        self.add_page()
        for section in WorkoutSection:
            items = [i for i in self.workout.items if i.section == section]
            if items:
                self.section(section, items)
        self.closing()


def render(workout: Workout) -> bytes:
    """The program on one page: the roomiest rows that fit, or the fewest pages if none do."""
    profile = workout.person.body_profile
    goal = profile.goal if profile is not None else None
    rows = _ROW_HEIGHTS

    wrapped: dict[tuple, list[str]] = {}
    known, look = Figures(workout), branding.look_of(workout)
    pictures: dict[int, list[list[Path]]] = {}

    def drawn(row: float, total: int = 1, measuring: bool = False) -> _Sheet:
        sheet = _Sheet(look, workout, goal, row, total, measuring, wrapped, known, pictures)
        sheet.draw()
        return sheet

    def pages(row: float) -> int:
        return drawn(row, measuring=True).page_no()

    best, total = rows[0], pages(rows[0])
    if total > 1:
        total = pages(rows[-1])
        best = rows[bisect_left(rows, True, lo=1, hi=len(rows) - 1,
                                key=lambda row: pages(row) <= total)]
    return bytes(drawn(best, total).output())
