"""The brand sheet every PDF of the panel is drawn on: a landscape A3 page with the black
header and its wordmark, a row of facts, the faint watermark and the contacts at the foot.

The header, the facts and the footer never move; a document only fills what is between them.
Drawn with fpdf2 (pure Python plus HarfBuzz for Persian shaping), so a server needs no
system package for it.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from fpdf import FPDF

from app.copy.public_contacts import CONTACT_NAMES, PUBLIC_CONTACTS
from app.copy.workouts_texts import PDF_FILE, PDF_FOOT
from app.core.jalali import format_jalali
from app.services.schedule import weekday_name

FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
GREEN, BLACK, WHITE = (178, 248, 40), (0, 0, 0), (255, 255, 255)
FAINT = (150, 156, 144)
WATERMARK = (246, 251, 235)  # a solid tint: boxes that touch must not show their seams
INK, MUTED, LINE, SOFT = (22, 24, 20), (112, 118, 106), (222, 226, 216), (246, 248, 242)

PAGE_W, PAGE_H, MARGIN = 420.0, 297.0, 12.0  # A3 on its side
HEAD_H, HEAD_H_NEXT, FOOT_H = 22.0, 16.0, 16.0
FULL_W, BOTTOM = PAGE_W - 2 * MARGIN, PAGE_H - FOOT_H - 2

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

PERSIAN = str.maketrans("0123456789%", "۰۱۲۳۴۵۶۷۸۹٪")
ARABIC = re.compile("[\u0600-\u06ff]")


def pdf_filename(name: str, title: str, day: date) -> str:
    """«name - title - 1404-03-31.pdf», safe on every system."""
    raw = PDF_FILE.format(name=name, title=title, date=format_jalali(day).replace("/", "-"))
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "-", raw)


def long_day(day: date) -> str:
    """«شنبه ۱۴۰۴/۰۳/۳۱»"""
    return f"{weekday_name(day)} {format_jalali(day)}".translate(PERSIAN)


class BrandSheet(FPDF):
    def __init__(
        self, head: str, heading: str, facts: list[tuple[str, str]], title: str,
        total: int = 1, wrapped: dict[tuple, list[str]] | None = None,
    ) -> None:
        super().__init__(orientation="landscape", format="A3")
        self.head, self.heading, self.facts, self.total = head, heading, facts, total
        # Breaking long notes into lines is slow: sheets of one document can share the result.
        self.wrapped = {} if wrapped is None else wrapped
        self.left, self.top = MARGIN, 0.0  # where the current column starts
        self.set_auto_page_break(False)
        self.set_margins(0, 0, 0)
        for style, weight in (("", 400), ("B", 700)):
            self.add_font("Vazir", style, FONTS / f"Vazirmatn-{weight}.ttf")
        self.add_font("VazirBlack", "", FONTS / "Vazirmatn-900.ttf")
        self.set_text_shaping(True, direction="rtl")
        self.set_title(title)
        self.set_lang("fa")

    # --- drawing helpers (x is measured from the page's right edge inwards) ---

    def boxes(self, shape: tuple, x: float, y: float, scale: float) -> None:
        for bx, by, bw, bh in shape:
            self.rect(x + bx * scale, y + by * scale, bw * scale, bh * scale, style="F")

    def words(
        self, text: str, x: float, y: float, w: float, h: float = 6, size: float = 9,
        color: tuple = INK, style: str = "", align: str = "R", family: str = "Vazir",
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
        self.set_text_shaping(True, direction="rtl" if ARABIC.search(text) else "ltr")

    def lines(self, text: str, width: float, size: float, style: str = "") -> list[str]:
        key = (text, width, size, style)
        if key not in self.wrapped:
            self.direct(text)
            self.set_font("Vazir", style, size)
            self.wrapped[key] = self.multi_cell(
                width, 5, text, align="R", dry_run=True, output="LINES"
            )
        return self.wrapped[key]

    # --- page furniture ---

    def header(self) -> None:
        first = self.page_no() == 1
        height = HEAD_H if first else HEAD_H_NEXT
        self._watermark()
        self.set_fill_color(*BLACK)
        self.rect(0, 0, PAGE_W, height, style="F")
        self.set_fill_color(*GREEN)
        self.rect(0, height, PAGE_W, 1, style="F")
        logo, right = 62.0 if first else 40.0, PAGE_W - MARGIN
        self.boxes(_WORDMARK, MARGIN, (height - logo * _WORDMARK_H / _WORDMARK_W) / 2,
                   logo / _WORDMARK_W)
        if first:
            self.words(self.head, right - 200, 2.6, 200, 5.5, 9, GREEN, "B")
            self.words(self.heading, right - 200, 8.2, 200, 11, 19, WHITE,
                       family="VazirBlack")
        else:
            self.words(self.heading, right - 200, 4, 200, 8, 13, WHITE, "B")
        self.set_xy(0, height + 4)
        if first:
            self.fact_row(self.facts)
        self.left, self.top = MARGIN, self.y

    def _watermark(self) -> None:
        """The wordmark across the page, behind everything and barely there."""
        width = 280.0
        height = width * _WORDMARK_H / _WORDMARK_W
        x, y = (PAGE_W - width) / 2, (PAGE_H - height) / 2 + 6
        self.set_fill_color(*WATERMARK)
        with self.rotation(30, PAGE_W / 2, y + height / 2):
            self.boxes(_WORDMARK, x, y, width / _WORDMARK_W)

    def fact_row(self, facts: list[tuple[str, str]]) -> None:
        """What the page is about, in one row of tiles under the header."""
        gap, y = 3.0, self.y
        width = (FULL_W - gap * (len(facts) - 1)) / len(facts)
        self.set_fill_color(*SOFT)
        for n, (label, value) in enumerate(facts):
            x = PAGE_W - MARGIN - width - n * (width + gap)
            self.rect(x, y, width, 14, style="F", round_corners=True, corner_radius=2.5)
            self.words(label, x + 3, y + 1.3, width - 6, 4.5, 8, MUTED)
            self.words(value, x + 3, y + 6, width - 6, 6.5, 12.5, INK, "B")
        self.set_y(y + 17.5)

    def footer(self) -> None:
        y = PAGE_H - FOOT_H
        self.set_fill_color(*BLACK)
        self.rect(0, y, PAGE_W, FOOT_H, style="F")
        self.set_fill_color(*GREEN)
        self.boxes(_ICON, PAGE_W - MARGIN - 8, y + 4, 8 / 1920)
        left, right = MARGIN + 30, PAGE_W - MARGIN - 11
        width = (right - left) / len(PUBLIC_CONTACTS)
        for n, contact in enumerate(PUBLIC_CONTACTS):
            x = right - (n + 1) * width
            self.words(CONTACT_NAMES[contact["key"]], x, y + 2.2, width, 4.5, 8, FAINT)
            self.words(contact["label"], x, y + 7.4, width, 6, 11, WHITE, "B")
            self.link(x, y + 2, width, 12, contact["url"])
        page = PDF_FOOT.format(n=self.page_no(), total=self.total).translate(PERSIAN)
        self.words(page, MARGIN, y + 5.5, 30, 5, 9, GREEN, align="L")
