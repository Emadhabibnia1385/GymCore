"""A built program as a branded A4 PDF: what the student keeps, prints and takes to the gym.

Drawn with fpdf2 (pure Python plus HarfBuzz for Persian shaping), so a server needs no
system package for it. Figures a program never uses get no column at all.
"""

from __future__ import annotations

import re
from bisect import bisect_left
from pathlib import Path
from urllib.parse import quote_plus

from fpdf import FPDF
from sqlalchemy.orm import object_session

from app.copy import workouts_texts as W
from app.copy.public_contacts import CONTACT_NAMES, PUBLIC_CONTACTS
from app.core.jalali import format_jalali
from app.models import Exercise, Workout, WorkoutItem, WorkoutSection
from app.services import exercises as exercises_service
from app.services.schedule import weekday_name

_FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
_GREEN, _BLACK, _WHITE = (178, 248, 40), (0, 0, 0), (255, 255, 255)
_FAINT = (150, 156, 144)
_WATERMARK = (246, 251, 235)  # a solid tint: boxes that touch must not show their seams
_INK, _MUTED, _LINE, _SOFT = (22, 24, 20), (112, 118, 106), (222, 226, 216), (246, 248, 242)

_MARGIN = 12.0
# The template is fixed: the header, the facts and the footer never move. Only the rows get
# shorter, one step at a time, until the program fits a single page.
_HEAD_H, _HEAD_H_NEXT, _FOOT_H = 19.0, 13.0, 13.0
_ROW_HEIGHTS = (22.0, 19.5, 17.5, 15.5, 13.5, 12.0, 10.5, 9.5)
# A row reads from the left, as the exercise names do: number, name, picture, then the figures.
_PORTRAIT, _LANDSCAPE = (52.0, 38.0), (43.0, 26.0)  # the name's and the picture's width
_GUTTER = 5.0  # a landscape page holds the rows in two columns
_LANDSCAPE_ROW = 17.5  # and starts with smaller ones
_PLUS_W = 4.0  # the «+» between the two pictures of a superset

# The «Sarmad» wordmark and its square «S», as boxes on a 2000 x 324 and a 1920 grid.
_LETTERS = (
    (0, 0, 324, 101), (0, 101, 101, 11), (0, 111, 324, 101), (223, 212, 101, 11),
    (0, 223, 324, 101),
    (335, 111, 324, 101), (335, 212, 101, 11), (335, 223, 213, 101), (558, 212, 101, 112),
    (670, 111, 324, 101), (670, 212, 101, 112),
    (1005, 111, 324, 101), (1005, 212, 101, 112), (1117, 212, 101, 112), (1228, 212, 101, 112),
    (1340, 111, 324, 101), (1340, 212, 101, 11), (1340, 223, 213, 101), (1563, 212, 101, 112),
    (1898, 0, 101, 111), (1675, 111, 324, 101), (1675, 212, 101, 11), (1675, 223, 324, 101),
)
# From a distance the six letters ran into one bar, so on paper they stand further apart.
_LETTER_STEP, _LETTER_GAP = 335, 50
_WORDMARK = tuple((x + x // _LETTER_STEP * _LETTER_GAP, y, w, h) for x, y, w, h in _LETTERS)
_WORDMARK_W, _WORDMARK_H = 2000 + 5 * _LETTER_GAP, 324
_ICON = ((0, 0, 1920, 600), (0, 600, 600, 60), (0, 660, 1920, 600), (1320, 1260, 600, 60),
         (0, 1320, 1920, 600))

_PERSIAN = str.maketrans("0123456789%", "۰۱۲۳۴۵۶۷۸۹٪")
_ARABIC = re.compile("[\u0600-\u06ff]")
_UNITS = ((re.compile(r"^([\d.\-–]+)\s*(?:min|m|دقیقه)$", re.I), W.UNIT_MINUTES),
          (re.compile(r"^([\d.\-–]+)\s*(?:s|sec|ثانیه)$", re.I), W.UNIT_SECONDS))


def filename(workout: Workout) -> str:
    """«سارا احمدی - برنامه هفته اول - 1404-03-31.pdf» — safe on every system."""
    raw = W.PDF_FILE.format(
        name=workout.person.name, title=workout.title,
        date=format_jalali(workout.program_date).replace("/", "-"),
    )
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "-", raw)


def video_url(name: str) -> str:
    """A YouTube search for the movement: unlike a chosen video, it never goes missing."""
    return W.VIDEO_SEARCH.format(query=quote_plus(W.VIDEO_QUERY.format(name=name)))


def _figure(value: str | None) -> str:
    value = (value or "").strip()
    if not value or value == "-":
        return "—"
    for pattern, unit in _UNITS:
        if match := pattern.match(value):
            value = unit.format(n=match[1])
    return value.translate(_PERSIAN) if not re.search("[A-Za-z]", value) else value


class _Sheet(FPDF):
    def __init__(
        self, workout: Workout, goal: str | None, row_min: float, total: int,
        landscape: bool, measuring: bool, wrapped: dict[tuple, list[str]],
    ) -> None:
        super().__init__(orientation="landscape" if landscape else "portrait", format="A4")
        self.workout, self.goal, self.row_min, self.total = workout, goal, row_min, total
        self.wrapped = wrapped  # breaking long notes into lines is slow: do it once
        self.measuring = measuring  # only counting pages: the pictures can wait
        self.page_w, self.page_h = (297.0, 210.0) if landscape else (210.0, 297.0)
        self.columns_n = 2 if landscape else 1
        self.full = self.page_w - 2 * _MARGIN
        self.inner = (self.full - _GUTTER * (self.columns_n - 1)) / self.columns_n
        self.left, self.top, self.bottom = _MARGIN, 0.0, self.page_h - _FOOT_H - 2
        self.name_w, self.picture_w = _LANDSCAPE if landscape else _PORTRAIT
        shrink = row_min / _ROW_HEIGHTS[0]
        self.line_h, self.name_h = 6.5 * shrink**0.5, 4.6 * shrink**0.25
        self.name_size, self.title_h = 9 * shrink**0.15, 7.5 * shrink**0.35
        self.figure_size = 8.0 if landscape else 9.5
        self.set_auto_page_break(False)
        self.set_margins(0, 0, 0)
        for style, weight in (("", 400), ("B", 700)):
            self.add_font("Vazir", style, _FONTS / f"Vazirmatn-{weight}.ttf")
        self.add_font("VazirBlack", "", _FONTS / "Vazirmatn-900.ttf")
        self.set_text_shaping(True, direction="rtl")
        self.set_title(filename(workout).removesuffix(".pdf"))
        self.set_lang("fa")
        used = {k for i in workout.items for s in i.sets for k in W.PDF_COLUMNS
                if _figure(getattr(i if k == "one_rm" else s, k)) != "—"}
        self.columns = [k for k in W.PDF_COLUMNS if k in used] or ["sets", "reps"]

    # --- drawing helpers (x is measured from the page's right edge inwards) ---

    def boxes(self, shape: tuple, x: float, y: float, scale: float) -> None:
        for bx, by, bw, bh in shape:
            self.rect(x + bx * scale, y + by * scale, bw * scale, bh * scale, style="F")

    def words(
        self, text: str, x: float, y: float, w: float, h: float = 6, size: float = 9,
        color: tuple = _INK, style: str = "", align: str = "R", family: str = "Vazir",
    ) -> None:
        self.direct(text)
        self.set_font(family, style, size)
        while size > 5.5 and self.get_string_width(text) > w - 1:
            size -= 0.5
            self.set_font(family, style, size)
        self.set_text_color(*color)
        self.set_xy(x, y)
        self.cell(w, h, text, align=align)

    def direct(self, text: str) -> None:
        """Persian reads right to left, whatever it starts with; «6 km» and «@name» do not."""
        self.set_text_shaping(True, direction="rtl" if _ARABIC.search(text) else "ltr")

    def lines(self, text: str, width: float, size: float, style: str = "") -> list[str]:
        key = (text, width, size, style)
        if key not in self.wrapped:
            self.direct(text)
            self.set_font("Vazir", style, size)
            self.wrapped[key] = self.multi_cell(
                width, 5, text, align="R", dry_run=True, output="LINES"
            )
        return self.wrapped[key]

    @property
    def picture_x(self) -> float:
        return self.left + self.name_w

    @property
    def figures_x(self) -> float:
        return self.picture_x + self.picture_w

    def room(self, height: float) -> bool:
        """Make room for a block; True when it starts a new column or page."""
        if self.y + height <= self.bottom:
            return False
        if self.left == _MARGIN and self.columns_n == 2:
            self.left += self.inner + _GUTTER
            self.set_y(self.top)
        else:
            self.add_page()
        return True

    # --- page furniture ---

    def header(self) -> None:
        first = self.page_no() == 1
        height = _HEAD_H if first else _HEAD_H_NEXT
        self._watermark()
        self.set_fill_color(*_BLACK)
        self.rect(0, 0, self.page_w, height, style="F")
        self.set_fill_color(*_GREEN)
        self.rect(0, height, self.page_w, 1, style="F")
        logo, right = 50.0 if first else 30.0, self.page_w - _MARGIN
        self.boxes(_WORDMARK, _MARGIN, (height - logo * _WORDMARK_H / _WORDMARK_W) / 2,
                   logo / _WORDMARK_W)
        if first:
            self.words(W.PDF_HEAD, right - 110, 2.2, 110, 5, 7.5, _GREEN, "B")
            self.words(self.workout.title, right - 110, 6.8, 110, 10, 15, _WHITE,
                       family="VazirBlack")
        else:
            self.words(self.workout.title, right - 110, 3, 110, 7, 10, _WHITE, "B")
        self.set_xy(0, height + 4)
        if first:
            self._facts()
        self.left, self.top = _MARGIN, self.y

    def _watermark(self) -> None:
        """The wordmark across the page, behind everything and barely there."""
        width = 235.0 if self.page_h > self.page_w else 190.0
        height = width * _WORDMARK_H / _WORDMARK_W
        x, y = (self.page_w - width) / 2, (self.page_h - height) / 2 + 6
        self.set_fill_color(*_WATERMARK)
        angle = 52 if self.page_h > self.page_w else 30
        with self.rotation(angle, self.page_w / 2, y + height / 2):
            self.boxes(_WORDMARK, x, y, width / _WORDMARK_W)

    def _facts(self) -> None:
        start = self.workout.program_date
        day = f"{weekday_name(start)} {format_jalali(start)}"
        facts = [(W.PDF_STUDENT, self.workout.person.name), (W.PDF_DATE, day.translate(_PERSIAN))]
        if self.goal:
            facts.append((W.PDF_GOAL, self.goal))
        if self.workout.rest_between:
            facts.append((W.PDF_REST_BETWEEN, _figure(self.workout.rest_between)))
        gap, y = 3.0, self.y
        width = (self.full - gap * (len(facts) - 1)) / len(facts)
        self.set_fill_color(*_SOFT)
        for n, (label, value) in enumerate(facts):
            x = self.page_w - _MARGIN - width - n * (width + gap)
            self.rect(x, y, width, 12, style="F", round_corners=True, corner_radius=2.5)
            self.words(label, x + 3, y + 1.1, width - 6, 4, 6.5, _MUTED)
            self.words(value, x + 3, y + 5.1, width - 6, 5.5, 10, _INK, "B")
        self.set_y(y + 15)

    def footer(self) -> None:
        y = self.page_h - _FOOT_H
        self.set_fill_color(*_BLACK)
        self.rect(0, y, self.page_w, _FOOT_H, style="F")
        self.set_fill_color(*_GREEN)
        self.boxes(_ICON, self.page_w - _MARGIN - 6.5, y + 3.25, 6.5 / 1920)
        left, right = _MARGIN + 21, self.page_w - _MARGIN - 11
        width = (right - left) / len(PUBLIC_CONTACTS)
        for n, contact in enumerate(PUBLIC_CONTACTS):
            x = right - (n + 1) * width
            self.words(CONTACT_NAMES[contact["key"]], x, y + 1.7, width, 4, 6.5, _FAINT)
            self.words(contact["label"], x, y + 5.8, width, 5, 8.5, _WHITE, "B")
            self.link(x, y + 1.5, width, 10, contact["url"])
        page = W.PDF_FOOT.format(n=self.page_no(), total=self.total).translate(_PERSIAN)
        self.words(page, _MARGIN, y + 4, 21, 5, 7.5, _GREEN, align="L")

    # --- the program ---

    def section(self, section: WorkoutSection, items: list[WorkoutItem]) -> None:
        gap = self.row_min / 11
        whole = self.title_h + 1.5 + sum(self.item_height(item) + gap for item in items)
        together = self.columns_n == 2 and whole <= self.bottom - self.top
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
        self.set_fill_color(*_BLACK)
        self.rect(self.left, y, width, self.title_h, style="F", round_corners=True, corner_radius=2)
        self.words(title, self.left, y, width, self.title_h, size, _GREEN, "B", "C")
        if any(i.sets for i in items):
            for x, w, key in self._cells():
                self.words(W.PDF_COLUMNS[key], x, y, w, self.title_h, self.figure_size - 2, _MUTED,
                           "B", "C")
        self.set_y(y + self.title_h + 1.5)

    def _cells(self) -> list[tuple[float, float, str]]:
        width = (self.inner - self.picture_w - self.name_w - 2) / len(self.columns)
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

    def _pictures(self, item: WorkoutItem) -> list[Path]:
        paths = [exercises_service.path_of(e.id) for e in (self._movement(item), item.pair)
                 if e is not None and e.image_version]
        return [p for p in paths if p.is_file()]

    def _note_lines(self, item: WorkoutItem) -> list[str]:
        return self.lines(item.note, self.inner - 10, 8) if item.note else []

    def _name_lines(self, item: WorkoutItem) -> list[tuple[str, str | None]]:
        """The words beside the number, each with the movement it names (None: the faint ones)."""
        lines: list[tuple[str, str | None]] = []
        for n, name in enumerate(self._names(item)):
            if n:
                lines.append((f"+ {W.PDF_SUPERSET}", None))
            parts = self.lines(name, self.name_w - 16, self.name_size, "B")
            lines += [(line, name) for line in parts]
        return lines

    def item_height(self, item: WorkoutItem) -> float:
        if not (item.sets or self._pictures(item)):
            body = min(11.0, self.row_min / 1.7)
        else:
            body = max(self.row_min, len(item.sets) * self.line_h + 2)
        body = max(body, len(self._name_lines(item)) * self.name_h + 1.5)
        return body + 5 * len(self._note_lines(item)) + (2 if item.note else 0)

    def item(self, item: WorkoutItem, number: int) -> None:
        notes, height = self._note_lines(item), self.item_height(item)
        y = self.y
        body = height - 5 * len(notes) - (2 if notes else 0)
        self.set_draw_color(*_LINE)
        self.set_line_width(0.25)
        self.rect(self.left, y, self.inner, height, style="D", round_corners=True,
                  corner_radius=2.5)
        self._name(item, number, self.left + 3, y, body)
        self._draw_pictures(self._pictures(item), y, body)
        self._figures(item, y, body)
        self.set_font("Vazir", "", 8)
        for n, line in enumerate(notes):
            self.words(line, self.left + 5, y + body + 5 * n, self.inner - 10, 5, 8, _MUTED)
        self.set_y(y + height + self.row_min / 11)

    def _draw_pictures(self, paths: list[Path], y: float, body: float) -> None:
        if not paths or self.measuring:
            return
        each = (self.picture_w - 2 - _PLUS_W * (len(paths) - 1)) / len(paths)
        for n, path in enumerate(paths):
            x = self.picture_x + 1 + n * (each + _PLUS_W)
            self.image(path, x, y + 1, each, body - 2, keep_aspect_ratio=True)
            if n:
                self.words("+", x - _PLUS_W, y + body / 2 - 3, _PLUS_W, 6, 13, _INK, "B", "C")

    def _name(self, item: WorkoutItem, number: int, left: float, y: float, body: float) -> None:
        self.set_fill_color(*_GREEN)
        middle = y + body / 2
        self.rect(left, middle - 3, 6, 6, style="F", round_corners=True, corner_radius=1.6)
        self.words(str(number).translate(_PERSIAN), left, middle - 3, 6, 6, 9, _BLACK, "B", "C")
        width = self.name_w - 13
        lines = self._name_lines(item)
        top = middle - len(lines) * self.name_h / 2
        for n, (line, name) in enumerate(lines):
            row = top + n * self.name_h
            self.words(line, left + 8, row, width, self.name_h, self.name_size if name else 7,
                       _INK if name else _MUTED, "B" if name else "", "L")
            if name:
                self.link(left + 8, row, width, self.name_h, video_url(name))
                if n == 0 or lines[n - 1][1] != name:
                    self._play(left + 8 + self.get_string_width(line) + 2.5, row + self.name_h / 2)

    def _play(self, x: float, middle: float) -> None:
        """A small «play» beside the name: the name opens a video."""
        self.set_fill_color(*_BLACK)
        self.rect(x, middle - 1.4, 4, 2.8, style="F", round_corners=True, corner_radius=0.8)
        self.set_fill_color(*_GREEN)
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
            value = _figure(item.one_rm)
            color = _MUTED if value == "—" else _INK
            self.words(value, x, y, w, body, self.figure_size, color, align="C")
        for n, line in enumerate(item.sets):
            row = top + n * self.line_h
            if n:
                self.set_draw_color(*_LINE)
                self.line(start, row, self.left + self.inner - 2, row)
            for x, w, key in cells:
                value = _figure(getattr(line, key))
                color = _MUTED if value == "—" else _INK
                bold = "B" if key in ("sets", "reps") else ""
                self.words(value, x, row, w, self.line_h, self.figure_size, color, bold, "C")

    def _minutes(self, item: WorkoutItem, y: float, body: float) -> None:
        amount = " + ".join(
            _figure(f"{v} min" if v.isdigit() else v) for v in (item.amount, item.pair_amount) if v
        )
        speed = _figure(item.speed)
        facts = [(W.PDF_TIME, amount)] if amount else []
        facts += [(W.PDF_SPEED, speed)] if speed != "—" else []
        for n, (label, value) in enumerate(facts):
            each = (self.inner - self.name_w - self.picture_w) / 2 - 6
            x = self.figures_x + (each + 2) * n
            self.words(label, x, y + body / 2 - 4.5, each, 4, 7, _MUTED, align="C")
            self.words(value, x, y + body / 2 - 0.5, each, 5, 9.5, _INK, "B", "C")

    def closing(self) -> None:
        if self.workout.note:
            lines = self.lines(self.workout.note, self.inner - 12, 9)
            self._panel(W.PDF_NOTE, lines, 9, _INK)
        items = self.workout.items
        keys = [k for k in self.columns if k in W.PDF_GUIDE_LINES]
        if any("AMAP" in (s.reps or "").upper() for i in items for s in i.sets):
            keys.append("AMAP")
        guide = [W.PDF_VIDEO_HINT] if items else []
        guide += [W.PDF_GUIDE_LINES[k] for k in keys]
        if guide:
            self._panel(W.PDF_GUIDE, guide, 7.5, _MUTED, 2)

    def _panel(
        self, title: str, lines: list[str], size: float, color: tuple, columns: int = 1
    ) -> None:
        width = (self.inner - 11) / columns
        per_page = int((self.bottom - 40) // 5.6)
        for start in range(0, len(lines), per_page):
            part = lines[start:start + per_page]
            height = 9 + -(-len(part) // columns) * 5.2
            self.room(height)
            y = self.y
            self.set_fill_color(*_SOFT)
            self.rect(self.left, y, self.inner, height, style="F", round_corners=True,
                      corner_radius=2.5)
            self.set_fill_color(*_GREEN)
            self.rect(self.left + self.inner - 1.2, y + 2.5, 1.2, height - 5, style="F")
            self.words(title, self.left + 5, y + 1.5, self.inner - 11, 5.5, 9, _INK, "B")
            for n, line in enumerate(part):
                x = self.left + 5 + (columns - 1 - n % columns) * width
                self.words(line, x, y + 7 + n // columns * 5.2, width, 5.2, size, color)
            self.set_y(y + height + 2)

    def draw(self) -> None:
        self.add_page()
        for section in WorkoutSection:
            items = [i for i in self.workout.items if i.section == section]
            if items:
                self.section(section, items)
        self.closing()


def render(workout: Workout, landscape: bool = True) -> bytes:
    """The program on one page: the roomiest rows that fit, or the fewest pages if none do.

    Landscape is the coach's choice; the upright sheet stays in case it is wanted back.
    """
    profile = workout.person.body_profile
    goal = profile.goal if profile is not None else None
    rows = [row for row in _ROW_HEIGHTS if not landscape or row <= _LANDSCAPE_ROW]

    wrapped: dict[tuple, list[str]] = {}

    def drawn(row: float, total: int = 1, measuring: bool = False) -> _Sheet:
        sheet = _Sheet(workout, goal, row, total, landscape, measuring, wrapped)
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
