"""A contract as an A4 page to keep: its words, who signed it and when, and the seal."""

from __future__ import annotations

from fpdf import FPDF

from app.copy import onboarding_texts as T
from app.core import clock
from app.core.jalali import format_jalali
from app.models import Contract, ContractStatus
from app.services.branding import Look
from app.services.pdf_sheet import FONTS, INK, LINE, MUTED, PERSIAN

_MARGIN = 20


def signed_line(row: Contract) -> str:
    if row.status != ContractStatus.SIGNED:
        return T.PDF_WAITING
    moment = clock.local_now(row.signed_at)
    return T.PDF_SIGNED.format(
        name=row.signed_name, date=format_jalali(moment), time=f"{moment:%H:%M}"
    ).translate(PERSIAN)


def render(row: Contract, look: Look) -> bytes:
    pdf = FPDF(format="A4")
    pdf.set_margins(_MARGIN, _MARGIN, _MARGIN)
    pdf.set_auto_page_break(True, _MARGIN)
    for style, weight in (("", 400), ("B", 700)):
        pdf.add_font("Vazir", style, FONTS / f"Vazirmatn-{weight}.ttf")
    pdf.set_text_shaping(True, direction="rtl")
    pdf.set_title(row.title)
    pdf.set_lang("fa")
    pdf.add_page()

    def words(text: str, size: float, color=INK, style: str = "", line: float = 8) -> None:
        pdf.set_font("Vazir", style, size)
        pdf.set_text_color(*color)
        pdf.multi_cell(0, line, text, align="R", new_x="LMARGIN", new_y="NEXT")

    words(look.name, 10, MUTED)
    words(row.title, 17, style="B", line=12)
    pdf.set_draw_color(*LINE)
    pdf.line(_MARGIN, pdf.get_y() + 2, pdf.w - _MARGIN, pdf.get_y() + 2)
    pdf.ln(6)
    for part in row.body.split("\n"):
        words(part, 11.5) if part.strip() else pdf.ln(4)
    pdf.ln(8)
    words(signed_line(row), 11.5, style="B")
    if row.seal:
        words(T.PDF_SEAL, 8, MUTED, line=5)
        pdf.set_text_shaping(True, direction="ltr")
        words(row.seal, 8, MUTED, line=5)
    return bytes(pdf.output())
