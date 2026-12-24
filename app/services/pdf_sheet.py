"""The brand sheet every PDF of the panel is drawn on: a landscape A3 page with the black
header and the logo, a row of facts, the faint watermark and the contacts at the foot. The name,
slogan, logos, colour, contacts and background are the gym's own (services/branding.py).

The header, the facts and the footer never move; a document only fills what is between them.
Drawn with fpdf2 (pure Python plus HarfBuzz for Persian shaping), so a server needs no
system package for it.
"""

from __future__ import annotations

import io
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

from fpdf import FPDF
from PIL import Image

from app.copy.workouts_texts import (
    PDF_FILE,
    PDF_FOOT,
    SAMPLE_FACTS,
    SAMPLE_HEAD,
    SAMPLE_TITLE,
)
from app.core.jalali import format_jalali
from app.services.branding import Look
from app.services.schedule import weekday_name

FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
BLACK, WHITE = (0, 0, 0), (255, 255, 255)
FAINT = (150, 156, 144)
INK, MUTED, LINE, SOFT = (22, 24, 20), (112, 118, 106), (222, 226, 216), (246, 248, 242)

PAGE_W, PAGE_H, MARGIN = 420.0, 297.0, 12.0  # A3 on its side
HEAD_H, HEAD_H_NEXT, FOOT_H = 22.0, 16.0, 16.0
FULL_W, BOTTOM = PAGE_W - 2 * MARGIN, PAGE_H - FOOT_H - 2

# GymCore's dumbbell as boxes on a 320 x 160 grid; the web's is features/brand/ProductMark.tsx.
_MARK = ((0, 0, 48, 160), (272, 0, 48, 160), (56, 32, 36, 96), (228, 32, 36, 96),
         (92, 68, 136, 24))
_MARK_W, _MARK_H = 320, 160

PERSIAN = str.maketrans("0123456789%", "۰۱۲۳۴۵۶۷۸۹٪")
ARABIC = re.compile("[\u0600-\u06ff]")


def pdf_filename(name: str, title: str, day: date) -> str:
    """«name - title - 1404-03-31.pdf», safe on every system."""
    raw = PDF_FILE.format(name=name, title=title, date=format_jalali(day).replace("/", "-"))
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "-", raw)


def long_day(day: date) -> str:
    """«شنبه ۱۴۰۴/۰۳/۳۱»"""
    return f"{weekday_name(day)} {format_jalali(day)}".translate(PERSIAN)


@lru_cache(maxsize=4)
def _faded(
    path: Path, changed: float, color: tuple[int, int, int], strength: int, flat: bool
) -> bytes | None:
    """A picture made faint. A logo becomes one flat shape in the brand's tint, or None when it
    has no transparent ground to cut it from; the coach's own picture keeps its colours."""
    with Image.open(path) as image:
        image = image.convert("RGBA")
    alpha = image.getchannel("A")
    shape = Image.new("RGB", image.size, WHITE)
    if flat:
        if alpha.getextrema()[0] > 0:
            return None
        shape.paste(color, mask=alpha)
    else:
        part = {1: 0.07, 2: 0.13, 3: 0.24}[strength]
        shape.paste(image.convert("RGB"), mask=alpha.point(lambda a: round(a * part)))
    buffer = io.BytesIO()
    shape.save(buffer, "PNG")
    return buffer.getvalue()


class BrandSheet(FPDF):
    def __init__(
        self, look: Look, head: str, heading: str, facts: list[tuple[str, str]], title: str,
        total: int = 1, wrapped: dict[tuple, list[str]] | None = None,
    ) -> None:
        super().__init__(orientation="landscape", format="A3")
        self.look, self.accent = look, look.accent
        # A solid tint, not transparency; the darker it is, the harder the words on it read.
        part = {1: 16, 2: 10, 3: 5}[look.back.strength]
        self.faint = tuple(255 - (255 - c) // part for c in look.accent)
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
        self.set_fill_color(*self.accent)
        self.rect(0, height, PAGE_W, 1, style="F")
        logo, right = 62.0 if first else 40.0, PAGE_W - MARGIN
        self._logo(MARGIN, height, logo)
        if first:
            width = 140 if self.look.slogan else 200
            self.words(self.head, right - width, 2.6, width, 5.5, 9, self.accent, "B")
            self.words(self.look.slogan, PAGE_W / 2 - 58, 0, 114, height, 13, WHITE, align="C")
            self.words(self.heading, right - width, 8.2, width, 11, 19, WHITE,
                       family="VazirBlack")
        else:
            self.words(self.heading, right - 200, 4, 200, 8, 13, WHITE, "B")
        self.set_xy(0, height + 4)
        if first:
            self.fact_row(self.facts)
        self.left, self.top = MARGIN, self.y

    def _logo(self, x: float, height: float, width: float) -> None:
        """The uploaded logo inside the black header, or the product's mark beside the name."""
        if self.look.wide is not None:
            with Image.open(self.look.wide) as image:
                ratio = image.width / image.height
            tall = min(height - 6, width / ratio)
            self.image(self.look.wide, x, (height - tall) / 2, h=tall)
            return
        tall = height * 0.36
        self.boxes(_MARK, x, (height - tall) / 2, tall / _MARK_H)
        x += tall * _MARK_W / _MARK_H + 3
        self.words(self.look.name, x, 0, width + 20, height, height, self.accent, align="L",
                   family="VazirBlack")

    def _watermark(self) -> None:
        """The logo, the name, or what the coach chose, behind everything and barely there."""
        back, middle = self.look.back, PAGE_H / 2 + 6
        if back.kind == "none":
            return
        picture = self.look.back_image if back.kind == "image" else self.look.wide
        shape = None
        if picture is not None and back.kind != "text":
            shape = _faded(picture, picture.stat().st_mtime, self.faint, back.strength,
                           flat=back.kind == "brand")
        with self.rotation(0 if back.kind == "image" else 30, PAGE_W / 2, middle):
            if shape is not None:
                with Image.open(io.BytesIO(shape)) as image:
                    ratio = image.width / image.height
                width = min(280.0, 215.0 * ratio)
                height = width / ratio
                self.image(io.BytesIO(shape), (PAGE_W - width) / 2, middle - height / 2, w=width)
            else:
                text = back.text if back.kind == "text" else self.look.name
                self.words(text, (PAGE_W - 280) / 2, middle - 40, 280, 80, 150,
                           self.faint, align="C", family="VazirBlack")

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
        x = PAGE_W - MARGIN - 8
        if self.look.icon is not None:
            self.image(self.look.icon, x, y + 4, w=8)
        else:
            self.set_fill_color(*self.accent)
            self.boxes(_MARK, x, y + 6, 8 / _MARK_W)
        contacts = self.look.contacts
        left, right = MARGIN + 30, PAGE_W - MARGIN - 11
        width = (right - left) / max(1, len(contacts))
        for n, contact in enumerate(contacts):
            x = right - (n + 1) * width
            self.words(contact.title, x, y + 2.2, width, 4.5, 8, FAINT)
            self.words(contact.label, x, y + 7.4, width, 6, 11, WHITE, "B")
            if contact.url:
                self.link(x, y + 2, width, 12, contact.url)
        page = PDF_FOOT.format(n=self.page_no(), total=self.total).translate(PERSIAN)
        self.words(page, MARGIN, y + 5.5, 30, 5, 9, self.accent, align="L")


def sample(look: Look) -> bytes:
    """One page with nothing between the furniture: how the gym's PDFs look."""
    sheet = BrandSheet(look, SAMPLE_HEAD, SAMPLE_TITLE, SAMPLE_FACTS, SAMPLE_TITLE)
    sheet.add_page()
    return bytes(sheet.output())
