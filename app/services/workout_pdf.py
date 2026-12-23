"""A built program as a branded A4 PDF: what the student keeps, prints and takes to the gym.

Drawn with fpdf2 (pure Python plus HarfBuzz for Persian shaping), so a server needs no
system package for it. Figures a program never uses get no column at all.
"""

from __future__ import annotations

import re
from pathlib import Path

from fpdf import FPDF

from app.copy import workouts_texts as W
from app.copy.public_contacts import CONTACT_NAMES, PUBLIC_CONTACTS
from app.core.jalali import format_jalali
from app.models import Workout, WorkoutItem, WorkoutSection
from app.services import exercises as exercises_service

_FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
_GREEN, _BLACK, _WHITE = (178, 248, 40), (0, 0, 0), (255, 255, 255)
_FAINT = (150, 156, 144)
_WATERMARK = (246, 251, 235)  # a solid tint: boxes that touch must not show their seams
_INK, _MUTED, _LINE, _SOFT = (22, 24, 20), (112, 118, 106), (222, 226, 216), (246, 248, 242)

_PAGE_W, _PAGE_H, _MARGIN = 210.0, 297.0, 12.0
_WIDTH = _PAGE_W - 2 * _MARGIN
_BOTTOM = _PAGE_H - 19
_PICTURE_W, _NAME_W, _DONE_W = 38.0, 46.0, 15.0
_LINE_H = 6.5
# A program that spills a little onto a second page is drawn tighter first.
_ROW_HEIGHTS = (22.0, 19.5, 17.5, 15.5)

# The «Sarmad» wordmark and its square «S», as boxes on a 2000 x 324 and a 1920 grid.
_WORDMARK = (
    (0, 0, 324, 101), (0, 101, 101, 11), (0, 111, 324, 101), (223, 212, 101, 11),
    (0, 223, 324, 101),
    (335, 111, 324, 101), (335, 212, 101, 11), (335, 223, 213, 101), (558, 212, 101, 112),
    (670, 111, 324, 101), (670, 212, 101, 112),
    (1005, 111, 324, 101), (1005, 212, 101, 112), (1117, 212, 101, 112), (1228, 212, 101, 112),
    (1340, 111, 324, 101), (1340, 212, 101, 11), (1340, 223, 213, 101), (1563, 212, 101, 112),
    (1898, 0, 101, 111), (1675, 111, 324, 101), (1675, 212, 101, 11), (1675, 223, 324, 101),
)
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


def _figure(value: str | None) -> str:
    value = (value or "").strip()
    if not value or value == "-":
        return "—"
    for pattern, unit in _UNITS:
        if match := pattern.match(value):
            value = unit.format(n=match[1])
    return value.translate(_PERSIAN) if not re.search("[A-Za-z]", value) else value


class _Sheet(FPDF):
    def __init__(self, workout: Workout, goal: str | None, row_min: float, total: int) -> None:
        super().__init__(format="A4")
        self.workout, self.goal, self.row_min, self.total = workout, goal, row_min, total
        self.set_auto_page_break(False)
        self.set_margins(0, 0, 0)
        for style, weight in (("", 400), ("B", 700)):
            self.add_font("Vazir", style, _FONTS / f"Vazirmatn-{weight}.ttf")
        self.add_font("VazirBlack", "", _FONTS / "Vazirmatn-900.ttf")
        self.set_text_shaping(True, direction="rtl")
        self.set_title(filename(workout).removesuffix(".pdf"))
        self.set_lang("fa")
        used = {k for i in workout.items for s in i.sets for k in W.PDF_COLUMNS
                if _figure(getattr(s, k)) != "—"}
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
        self.direct(text)
        self.set_font("Vazir", style, size)
        return self.multi_cell(width, 5, text, align="R", dry_run=True, output="LINES")

    def room(self, height: float) -> None:
        if self.y + height > _BOTTOM:
            self.add_page()

    # --- page furniture ---

    def header(self) -> None:
        first = self.page_no() == 1
        height = 32.0 if first else 15.0
        self._watermark()
        self.set_fill_color(*_BLACK)
        self.rect(0, 0, _PAGE_W, height, style="F")
        self.set_fill_color(*_GREEN)
        self.rect(0, height, _PAGE_W, 1.4, style="F")
        if first:
            self.boxes(_WORDMARK, _MARGIN, 11.2, 60 / 2000)
            self.words(W.PDF_HEAD, 90, 4.5, 108, 7, 9.5, _GREEN, "B")
            self.words(self.workout.title, 82, 11.5, 116, 13, 19, _WHITE, family="VazirBlack")
        else:
            self.boxes(_WORDMARK, _MARGIN, 5.4, 26 / 2000)
            self.words(self.workout.title, 60, 4, 138, 7, 10, _WHITE, "B")
        self.set_xy(0, height + 5)
        if first:
            self._facts()

    def _watermark(self) -> None:
        """The wordmark across the page, behind everything and barely there."""
        width, height = 225.0, 225.0 * 324 / 2000
        x, y = (_PAGE_W - width) / 2, (_PAGE_H - height) / 2 + 6
        self.set_fill_color(*_WATERMARK)
        with self.rotation(52, _PAGE_W / 2, y + height / 2):
            self.boxes(_WORDMARK, x, y, width / 2000)

    def _facts(self) -> None:
        facts = [(W.PDF_STUDENT, self.workout.person.name),
                 (W.PDF_DATE, format_jalali(self.workout.program_date).translate(_PERSIAN))]
        if self.goal:
            facts.append((W.PDF_GOAL, self.goal))
        if self.workout.rest_between:
            facts.append((W.PDF_REST_BETWEEN, _figure(self.workout.rest_between)))
        gap, y = 3.0, self.y
        width = (_WIDTH - gap * (len(facts) - 1)) / len(facts)
        self.set_fill_color(*_SOFT)
        for n, (label, value) in enumerate(facts):
            x = _PAGE_W - _MARGIN - width - n * (width + gap)
            self.rect(x, y, width, 14, style="F", round_corners=True, corner_radius=2.5)
            self.words(label, x + 3, y + 1.6, width - 6, 4, 7, _MUTED)
            self.words(value, x + 3, y + 6, width - 6, 6, 10.5, _INK, "B")
        self.set_y(y + 17.5)

    def footer(self) -> None:
        y = _PAGE_H - 17
        self.set_fill_color(*_BLACK)
        self.rect(0, y, _PAGE_W, 17, style="F")
        self.set_fill_color(*_GREEN)
        self.boxes(_ICON, _PAGE_W - _MARGIN - 7, y + 5, 7 / 1920)
        left, right = _MARGIN + 21, _PAGE_W - _MARGIN - 11
        width = (right - left) / len(PUBLIC_CONTACTS)
        for n, contact in enumerate(PUBLIC_CONTACTS):
            x = right - (n + 1) * width
            self.words(CONTACT_NAMES[contact["key"]], x, y + 3.2, width, 4, 6.5, _FAINT)
            self.words(contact["label"], x, y + 7.6, width, 5, 8.5, _WHITE, "B")
            self.link(x, y + 3, width, 10, contact["url"])
        page = W.PDF_FOOT.format(n=self.page_no(), total=self.total).translate(_PERSIAN)
        self.words(page, _MARGIN, y + 6, 21, 5, 7.5, _GREEN, align="L")

    # --- the program ---

    def section(self, section: WorkoutSection, items: list[WorkoutItem]) -> None:
        self.room(9 + self.item_height(items[0]))
        y, right = self.y, _PAGE_W - _MARGIN
        title = W.PDF_SECTION[section.value]
        self.set_font("Vazir", "B", 10.5)
        width = self.get_string_width(title) + 10
        self.set_fill_color(*_BLACK)
        self.rect(right - width, y, width, 7.5, style="F", round_corners=True, corner_radius=2)
        self.words(title, right - width, y, width, 7.5, 10.5, _GREEN, "B", "C")
        if any(i.sets for i in items):
            for x, w, key in self._cells():
                self.words(W.PDF_COLUMNS[key], x, y + 1.5, w, 5, 7.5, _MUTED, "B", "C")
            self.words(W.PDF_DONE, _MARGIN, y + 1.5, _DONE_W, 5, 7, _MUTED, "B", "C")
        self.set_y(y + 9)
        for number, item in enumerate(items, start=1):
            self.item(item, number)
        self.y += 3 * self.row_min / _ROW_HEIGHTS[0]

    def _cells(self) -> list[tuple[float, float, str]]:
        left = _MARGIN + _DONE_W
        width = (_WIDTH - _PICTURE_W - _NAME_W - _DONE_W) / len(self.columns)
        count = len(self.columns)
        return [(left + (count - 1 - n) * width, width, k) for n, k in enumerate(self.columns)]

    def _names(self, item: WorkoutItem) -> list[str]:
        names = [item.exercise.name if item.exercise else item.name or "",
                 item.pair.name if item.pair else ""]
        return [n for n in names if n]

    def _pictures(self, item: WorkoutItem) -> list[Path]:
        paths = [exercises_service.path_of(e.id) for e in (item.exercise, item.pair)
                 if e is not None and e.image_version]
        return [p for p in paths if p.is_file()]

    def _note_lines(self, item: WorkoutItem) -> list[str]:
        return self.lines(item.note, _WIDTH - 10, 8) if item.note else []

    def _name_lines(self, item: WorkoutItem) -> list[tuple[str, bool]]:
        """The words beside the number; True marks the faint ones."""
        lines: list[tuple[str, bool]] = []
        for n, name in enumerate(self._names(item)):
            if n:
                lines.append((f"+ {W.PDF_SUPERSET}", True))
            lines += [(line, False) for line in self.lines(name, _NAME_W - 9, 9, "B")]
        if item.one_rm and _figure(item.one_rm) != "—":
            lines.append((f"1RM: {item.one_rm}", True))
        return lines

    def item_height(self, item: WorkoutItem) -> float:
        if not (item.sets or self._pictures(item)):
            body = min(11.0, self.row_min / 1.7)
        else:
            body = max(self.row_min, len(item.sets) * _LINE_H + 4)
        body = max(body, len(self._name_lines(item)) * 4.6 + 2)
        return body + 5 * len(self._note_lines(item)) + (2 if item.note else 0)

    def item(self, item: WorkoutItem, number: int) -> None:
        notes, height = self._note_lines(item), self.item_height(item)
        self.room(height)
        y, right = self.y, _PAGE_W - _MARGIN
        body = height - 5 * len(notes) - (2 if notes else 0)
        self.set_draw_color(*_LINE)
        self.set_line_width(0.25)
        self.rect(_MARGIN, y, _WIDTH, height, style="D", round_corners=True, corner_radius=2.5)
        pictures = self._pictures(item)
        name_right = right - 3
        if pictures:
            each = (_PICTURE_W - 4) / len(pictures)
            for n, path in enumerate(pictures):
                self.image(path, right - 2 - each * (n + 1), y + 1.5, each - 1, body - 3,
                           keep_aspect_ratio=True)
            name_right = right - _PICTURE_W
        self._name(item, number, name_right, y, body)
        self._figures(item, y, body)
        self.set_font("Vazir", "", 8)
        for n, line in enumerate(notes):
            self.words(line, _MARGIN + 5, y + body + 5 * n, _WIDTH - 10, 5, 8, _MUTED)
        self.set_y(y + height + self.row_min / 11)

    def _name(self, item: WorkoutItem, number: int, right: float, y: float, body: float) -> None:
        self.set_fill_color(*_GREEN)
        middle = y + body / 2
        self.rect(right - 6, middle - 3, 6, 6, style="F", round_corners=True, corner_radius=1.6)
        self.words(str(number).translate(_PERSIAN), right - 6, middle - 3, 6, 6, 9, _BLACK, "B",
                   "C")
        width = _NAME_W - 9
        lines = self._name_lines(item)
        top = middle - len(lines) * 4.6 / 2
        for n, (line, faint) in enumerate(lines):
            self.words(line, right - 8 - width, top + n * 4.6, width, 4.6, 7.5 if faint else 9,
                       _MUTED if faint else _INK, "" if faint else "B")

    def _figures(self, item: WorkoutItem, y: float, body: float) -> None:
        if not item.sets:
            self._minutes(item, y, body)
            return
        top = y + (body - len(item.sets) * _LINE_H) / 2
        for n, line in enumerate(item.sets):
            row = top + n * _LINE_H
            if n:
                self.set_draw_color(*_LINE)
                self.line(_MARGIN + 2, row, _MARGIN + _WIDTH - _PICTURE_W - _NAME_W, row)
            for x, w, key in self._cells():
                value = _figure(getattr(line, key))
                self.words(value, x, row, w, _LINE_H, 9.5, _MUTED if value == "—" else _INK,
                           "B" if key in ("sets", "reps") else "", "C")
            self._ticks(line.sets, row)

    def _ticks(self, sets: str | None, row: float) -> None:
        """A box to tick per set, up to five; one box when the count is not a number."""
        count = int(sets) if (sets or "").isdigit() and 1 <= int(sets) <= 5 else 1
        size, gap = 2.3, 0.45
        left = _MARGIN + (_DONE_W - count * size - (count - 1) * gap) / 2
        self.set_draw_color(*_MUTED)
        for n in range(count):
            self.rect(left + n * (size + gap), row + (_LINE_H - size) / 2, size, size, style="D",
                      round_corners=True, corner_radius=0.5)

    def _minutes(self, item: WorkoutItem, y: float, body: float) -> None:
        amount = " + ".join(
            _figure(f"{v} min" if v.isdigit() else v) for v in (item.amount, item.pair_amount) if v
        )
        speed = _figure(item.speed)
        facts = [(W.PDF_TIME, amount)] if amount else []
        facts += [(W.PDF_SPEED, speed)] if speed != "—" else []
        x = _MARGIN + _WIDTH - _PICTURE_W - _NAME_W
        for label, value in facts:
            x -= 42
            self.words(label, x, y + body / 2 - 4.5, 40, 4, 7, _MUTED, align="C")
            self.words(value, x, y + body / 2 - 0.5, 40, 5, 9.5, _INK, "B", "C")
        self._ticks(None, y + (body - _LINE_H) / 2)

    def closing(self) -> None:
        if self.workout.note:
            lines = self.lines(self.workout.note, _WIDTH - 12, 9)
            self._panel(W.PDF_NOTE, lines, 9, _INK)
        items = self.workout.items
        keys = [k for k in self.columns if k in W.PDF_GUIDE_LINES]
        if any("AMAP" in (s.reps or "").upper() for i in items for s in i.sets):
            keys.append("AMAP")
        if keys:
            self._panel(W.PDF_GUIDE, [W.PDF_GUIDE_LINES[k] for k in keys], 7.5, _MUTED, 2)

    def _panel(
        self, title: str, lines: list[str], size: float, color: tuple, columns: int = 1
    ) -> None:
        width = (_WIDTH - 11) / columns
        per_page = int((_BOTTOM - 40) // 5.6)
        for start in range(0, len(lines), per_page):
            part = lines[start:start + per_page]
            height = 9 + -(-len(part) // columns) * 5.2
            self.room(height)
            y = self.y
            self.set_fill_color(*_SOFT)
            self.rect(_MARGIN, y, _WIDTH, height, style="F", round_corners=True, corner_radius=2.5)
            self.set_fill_color(*_GREEN)
            self.rect(_PAGE_W - _MARGIN - 1.2, y + 2.5, 1.2, height - 5, style="F")
            self.words(title, _MARGIN + 5, y + 1.5, _WIDTH - 11, 5.5, 9, _INK, "B")
            for n, line in enumerate(part):
                x = _MARGIN + 5 + (columns - 1 - n % columns) * width
                self.words(line, x, y + 7 + n // columns * 5.2, width, 5.2, size, color)
            self.set_y(y + height + 2)

    def draw(self) -> None:
        self.add_page()
        for section in WorkoutSection:
            items = [i for i in self.workout.items if i.section == section]
            if items:
                self.section(section, items)
        self.closing()


def render(workout: Workout) -> bytes:
    profile = workout.person.body_profile
    goal = profile.goal if profile is not None else None
    roomy = _drawn(workout, goal, _ROW_HEIGHTS[0])
    best, total = _ROW_HEIGHTS[0], roomy.page_no()
    if total == 1:
        return bytes(roomy.output())
    for row in _ROW_HEIGHTS[1:] if total <= 3 else ():
        pages = _drawn(workout, goal, row).page_no()
        if pages < total:
            best, total = row, pages
    return bytes(_drawn(workout, goal, best, total).output())


def _drawn(workout: Workout, goal: str | None, row_min: float, total: int = 1) -> _Sheet:
    sheet = _Sheet(workout, goal, row_min, total)
    sheet.draw()
    return sheet
