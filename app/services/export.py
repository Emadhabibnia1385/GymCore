"""Everything the gym has written down, as one Excel file the coach can keep anywhere.

A sheet each for students, courses, attendance, payments, expenses, measurements and leads.
Read from the same rules as the panel (what is left, what is owed), so the file and the
screen never disagree. No passwords, keys or files are in it.
"""

from __future__ import annotations

import io
from collections.abc import Iterable, Iterator
from datetime import date, datetime

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.bots.common import grid
from app.copy import crm_texts, finance_texts
from app.copy import system_texts as S
from app.core.jalali import format_jalali
from app.models import (
    AttendanceEvent,
    BodyMeasurement,
    Course,
    Expense,
    Lead,
    Payment,
    Person,
    Role,
)
from app.services import courses as courses_service
from app.services import payments as payments_service

_MEASURES = (
    "weight", "chest", "waist", "abdomen", "hip", "thigh", "calf", "biceps", "wrist",
)
_BOLD = Font(bold=True)


def _day(value: date | datetime | None) -> str:
    return format_jalali(value.date() if isinstance(value, datetime) else value) if value else ""


def _students(db: Session) -> Iterator[tuple]:
    for p in db.scalars(select(Person).where(Person.role == Role.CLIENT).order_by(Person.id)):
        yield (
            p.id, p.name, p.phone, p.phone2, S.STUDENT_TYPE[p.student_type.value],
            S.YES if p.is_active else S.NO, _day(p.created_at), p.note,
        )


def _courses(db: Session) -> Iterator[tuple]:
    for c in db.scalars(select(Course).order_by(Course.id)):
        balance = payments_service.course_balance(db, c)
        yield (
            c.id, c.client.name, c.class_type.title, S.COURSE_STATUS[c.status.value],
            _day(c.start_date), _day(c.end_date), None if c.is_term else c.sessions_total,
            None if c.is_term else courses_service.remaining_sessions(db, c),
            c.tuition, c.gym_fee, balance["paid"], balance["outstanding"],
        )


def _attendance(db: Session) -> Iterator[tuple]:
    """One row a session: its latest outcome, as the grid shows it."""
    latest = {
        (e.course_id, e.session_date): e
        for e in db.scalars(select(AttendanceEvent).order_by(AttendanceEvent.id))
    }
    for event in sorted(latest.values(), key=lambda e: (e.session_date, e.course_id)):
        course = event.course
        yield (
            course.client.name, course.class_type.title, course.id, _day(event.session_date),
            grid.outcome_label(event.status),
        )


def _payments(db: Session) -> Iterator[tuple]:
    rows = select(Payment).options(joinedload(Payment.person)).order_by(Payment.paid_at, Payment.id)
    for p in db.scalars(rows):
        yield (
            p.id, _day(p.paid_at), p.person.name, p.course.class_type.title if p.course else None,
            payments_service.kind_label(p.kind), p.amount, p.method, p.note,
        )


def _expenses(db: Session) -> Iterator[tuple]:
    for e in db.scalars(select(Expense).order_by(Expense.spent_at, Expense.id)):
        yield (
            e.id, _day(e.spent_at), finance_texts.CATEGORY_LABELS.get(e.category, e.category.value),
            e.amount, e.note,
        )


def _body(db: Session) -> Iterator[tuple]:
    rows = select(BodyMeasurement).options(joinedload(BodyMeasurement.person)).order_by(
        BodyMeasurement.person_id, BodyMeasurement.measured_on
    )
    for m in db.scalars(rows):
        yield (m.person.name, _day(m.measured_on), *(getattr(m, key) for key in _MEASURES))


def _leads(db: Session) -> Iterator[tuple]:
    for row in db.scalars(select(Lead).order_by(Lead.id)):
        yield (
            row.id, row.name, row.phone, crm_texts.STATUS_LABELS[row.status], row.interest,
            _day(row.created_at), row.note,
        )


_SOURCES = {
    "students": _students, "courses": _courses, "attendance": _attendance, "payments": _payments,
    "expenses": _expenses, "body": _body, "leads": _leads,
}


def _cell(sheet, value, bold: bool = False) -> WriteOnlyCell:
    if isinstance(value, str):
        value = ILLEGAL_CHARACTERS_RE.sub("", value)
    cell = WriteOnlyCell(sheet, value=value)
    if isinstance(value, str):
        cell.data_type = "s"  # a name or note that begins with «=» stays words, never a formula
    elif isinstance(value, int):
        cell.number_format = "#,##0"
    if bold:
        cell.font = _BOLD
    return cell


def _fill(sheet, columns: tuple[str, ...], rows: Iterable[tuple]) -> None:
    sheet.sheet_view.rightToLeft = True
    sheet.freeze_panes = "A2"
    for at in range(len(columns)):
        sheet.column_dimensions[get_column_letter(at + 1)].width = 18
    sheet.append([_cell(sheet, name, bold=True) for name in columns])
    for row in rows:
        sheet.append([_cell(sheet, value) for value in row])


def workbook(db: Session) -> bytes:
    book = Workbook(write_only=True)
    for key, (title, columns) in S.SHEETS.items():
        _fill(book.create_sheet(title), columns, _SOURCES[key](db))
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
