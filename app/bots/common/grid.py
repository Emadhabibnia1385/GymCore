"""The session-grid screen: three glass buttons per row — weekday · date · outcome.

This is the coach's paper attendance table, rendered as an inline keyboard and
shared by both audiences:

- admin: every cell in a row carries the same callback, so tapping anywhere on
  the row opens that session's outcome picker;
- client: the same layout, inert cells (read-only).

The rows themselves come from :mod:`app.services.schedule`; this module only
turns slots into labels, pages and buttons.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.bots.common import callbacks as cb
from app.bots.common.keyboards import STYLE_DANGER, STYLE_PRIMARY, STYLE_SUCCESS
from app.copy import texts
from app.core.jalali import format_jalali, format_jalali_short
from app.models import AttendanceStatus, Course, CourseStatus
from app.services import courses as courses_service
from app.services import payments as payments_service
from app.services import schedule

ROWS_PER_PAGE = 8

# A finished course is a closed record the coach screenshots and sends on, so it
# goes out whole on one screen instead of in pages. Neither Telegram nor Bale
# documents an inline-keyboard ceiling; 100 buttons is the widely reported one,
# which at three per row plus the back button is 33 rows. A longer course still
# pages, 33 rows at a time (and admin/attendance.py::_grid falls back to ordinary
# pages if a platform refuses even that).
MAX_ROWS_PER_SCREEN = 33

# Compact status codes for callback data (Telegram caps callback_data at 64 bytes).
STATUS_CODES: dict[str, AttendanceStatus] = {
    "P": AttendanceStatus.PRESENT,
    "U": AttendanceStatus.ABSENT_UNAUTHORIZED,
    "A": AttendanceStatus.ABSENT_ALLOWED,
    "C": AttendanceStatus.COACH_CANCELLED,
    "H": AttendanceStatus.HOLIDAY,
    "M": AttendanceStatus.MOVED,
}
CODE_BY_STATUS = {status: code for code, status in STATUS_CODES.items()}

# The three outcomes the coach uses on almost every session, then the two
# scheduling ones. Order drives the outcome-picker layout.
PRIMARY_STATUSES = (
    AttendanceStatus.PRESENT,
    AttendanceStatus.ABSENT_UNAUTHORIZED,
    AttendanceStatus.ABSENT_ALLOWED,
)
SECONDARY_STATUSES = (
    AttendanceStatus.COACH_CANCELLED,
    AttendanceStatus.HOLIDAY,
)

# The row's colour carries the outcome now (see STATUS_STYLES), so the labels
# are plain text — no coloured-circle emoji.
_CELL_LABELS = {
    AttendanceStatus.PRESENT: "جلسه {n}",
    AttendanceStatus.ABSENT_UNAUTHORIZED: "غایب {n}",
    AttendanceStatus.ABSENT_ALLOWED: "غیبت مجاز",
    AttendanceStatus.COACH_CANCELLED: "لغو مربی",
    AttendanceStatus.HOLIDAY: "تعطیلی",
    AttendanceStatus.MOVED: "جابه‌جا شد",
}
PENDING_CELL = "در انتظار"

# Outcome-picker labels — short enough for three buttons in one row, and worded
# the way the coach says them: حاضر / غیبت / مجاز.
PICKER_LABELS = {
    AttendanceStatus.PRESENT: "حاضر",
    AttendanceStatus.ABSENT_UNAUTHORIZED: "غیبت",
    AttendanceStatus.ABSENT_ALLOWED: "مجاز",
    AttendanceStatus.COACH_CANCELLED: "لغو مربی",
    AttendanceStatus.HOLIDAY: "تعطیلی",
    AttendanceStatus.MOVED: "جایگزین",
}

# Plain outcome names for lists that carry no session number (the day view).
OUTCOME_LABELS = {
    AttendanceStatus.PRESENT: "حاضر",
    AttendanceStatus.ABSENT_UNAUTHORIZED: "غایب",
    AttendanceStatus.ABSENT_ALLOWED: "غیبت مجاز",
    AttendanceStatus.COACH_CANCELLED: "لغو مربی",
    AttendanceStatus.HOLIDAY: "تعطیلی",
    AttendanceStatus.MOVED: "جابه‌جا شد",
}


def outcome_label(status: AttendanceStatus | None) -> str:
    """The session's outcome in words — «در انتظار» while nothing is recorded."""
    return OUTCOME_LABELS[status] if status is not None else PENDING_CELL


# Row / picker colour per outcome (Telegram button style; Bale renders plain):
# present → green, unauthorized absence → red, excused & scheduling → blue,
# and a pending session stays the default glass colour.
STATUS_STYLES = {
    AttendanceStatus.PRESENT: STYLE_SUCCESS,
    AttendanceStatus.ABSENT_UNAUTHORIZED: STYLE_DANGER,
    AttendanceStatus.ABSENT_ALLOWED: STYLE_PRIMARY,
    AttendanceStatus.COACH_CANCELLED: STYLE_PRIMARY,
    AttendanceStatus.HOLIDAY: STYLE_PRIMARY,
    AttendanceStatus.MOVED: STYLE_PRIMARY,
}


# --- date <-> callback token ---


def date_token(value: date) -> str:
    return value.strftime("%Y%m%d")


def parse_date_token(token: str) -> date | None:
    """Parse a `YYYYMMDD` callback token; None on anything malformed (tamper-safe)."""
    if not (token or "").isdigit() or len(token) != 8:
        return None
    try:
        return date(int(token[:4]), int(token[4:6]), int(token[6:]))
    except ValueError:
        return None


# --- cells ---


def status_cell(slot: schedule.Slot) -> str:
    if slot.status is None:
        return PENDING_CELL
    return _CELL_LABELS[slot.status].format(n=slot.session_no or "")


def status_style(slot: schedule.Slot) -> str | None:
    """Row colour for a slot — None (glass) while the session is pending."""
    return STATUS_STYLES.get(slot.status) if slot.status is not None else None


# --- paging ---


def rows_per_page(course: Course) -> int:
    """How many grid rows one screen holds for this course.

    An active or paused course pages at :data:`ROWS_PER_PAGE`, landing on the
    next session to record. A finished course is shown whole, up to
    :data:`MAX_ROWS_PER_SCREEN`, so it fits in a single screenshot.
    """
    if course.status == CourseStatus.FINISHED:
        return MAX_ROWS_PER_SCREEN
    return ROWS_PER_PAGE


def page_count(slots: list, per_page: int = ROWS_PER_PAGE) -> int:
    return max((len(slots) + per_page - 1) // per_page, 1)


def page_of(slots: list, session_date: date, per_page: int = ROWS_PER_PAGE) -> int:
    for index, slot in enumerate(slots):
        if slot.date == session_date:
            return index // per_page + 1
    return 1


def default_page(slots: list, per_page: int = ROWS_PER_PAGE) -> int:
    """Land the coach on the page holding the next unrecorded session."""
    pending = schedule.next_pending(slots)
    return page_of(slots, pending.date, per_page) if pending else page_count(slots, per_page)


def page_slice(
    slots: list, page: int, per_page: int = ROWS_PER_PAGE
) -> tuple[list, int, int]:
    pages = page_count(slots, per_page)
    page = min(max(page, 1), pages)
    start = (page - 1) * per_page
    return slots[start : start + per_page], page, pages


# --- rows ---


def rows(slots: list, callback_for) -> list[list[dict]]:
    """Build the three-cell rows. `callback_for(slot)` returns the row's callback_data.

    All three cells share the row's outcome colour so a marked session reads as
    one solid coloured bar (green present, red غایب, blue excused, glass pending).
    """
    built = []
    for slot in slots:
        data = callback_for(slot)
        style = status_style(slot)
        cells = []
        for text in (slot.weekday, format_jalali_short(slot.date), status_cell(slot)):
            cell = {"text": text, "callback_data": data}
            if style:
                cell["style"] = style
            cells.append(cell)
        built.append(cells)
    return built


def client_rows(slots: list) -> list[list[dict]]:
    """Read-only rows for the client view — every cell is inert."""
    return rows(slots, lambda _slot: cb.NOOP)


# --- header ---


def header(
    db: Session,
    course: Course,
    page: int,
    pages: int,
    *,
    for_admin: bool,
    with_balance: bool | None = None,
) -> str:
    """The text above the grid: who/what, the weekly pattern and the counters.

    The outstanding balance follows ``for_admin`` unless ``with_balance`` says
    otherwise — a screen meant to be screenshotted and sent on leaves it out.
    """
    stats = schedule.summary(db, course)
    lines = [texts.GRID_TITLE, f"🏷 {course.class_type.title}"]
    if for_admin:
        lines.append(f"👤 {course.client.name}")
    if course.status == CourseStatus.FINISHED:
        lines.append(f"🏁 {texts.LABEL_STATUS}: {texts.COURSE_STATUS_LABELS['FINISHED']}")
    lines.append(f"🗓 {texts.LABEL_TRAINING_DAYS}: {schedule.weekdays_label(course.weekdays)}")
    lines.append(f"▫️ {texts.LABEL_START}: {format_jalali(course.start_date)}")
    lines.append("")
    lines.append(
        f"{texts.LABEL_CONSUMED}: {stats['consumed']}/{stats['total']}"
        f" · {texts.LABEL_REMAINING}: {stats['remaining']}"
    )
    # The allowance caps excused absences, so that's the counter carrying the
    # /N — unless it is zero, which means no limit.
    allowed = str(stats["absent_allowed"])
    if course.allowed_absence > 0:
        allowed = f"{allowed}/{course.allowed_absence}"
    lines.append(
        f"{texts.LABEL_ALLOWED_ABSENCE}: {allowed}"
        f" · {texts.LABEL_UNAUTHORIZED}: {stats['absent_unauthorized']}"
    )
    show_balance = for_admin if with_balance is None else with_balance
    if show_balance:
        balance = payments_service.course_balance(db, course)
        lines.append(
            f"💳 {texts.LABEL_OUTSTANDING}: {balance['outstanding']:,} {texts.TOMAN}"
        )
    if pages > 1:
        lines.append("")
        lines.append(texts.GRID_PAGE.format(page=page, pages=pages))
    return "\n".join(lines)


def course_button_label(db: Session, course: Course, with_name: bool = False) -> str:
    """Label for a course in a picker list: status, class, and session progress."""
    from app.bots.common import formatting

    prefix = f"{course.client.name} — " if with_name else ""
    if course.is_term:
        progress = schedule.class_schedule_label(course)
    else:
        progress = f"{courses_service.consumed_sessions(db, course.id)}/{course.sessions_total}"
    return (
        f"{formatting.course_status_label(course.status)} {prefix}"
        f"{course.class_type.title} · {progress}"
    )
