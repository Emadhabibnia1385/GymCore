"""Reading the coach's money: who goes on, what a student is worth, what is late, what comes next.

Everything is derived on the spot from courses, payments, expenses and the attendance history,
like the reports, so no figure here can disagree with the pages it came from. A figure that the
data can't support yet is None, never a guess.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from math import ceil

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.copy import exit_texts as X
from app.copy import finance_texts as F
from app.copy import insight_texts as I
from app.core import clock
from app.core.jalali import JALALI_MONTHS
from app.models import (
    SESSION_CONSUMING_STATUSES,
    AttendanceEvent,
    AttendanceStatus,
    Course,
    CourseStatus,
    ExitReason,
    Payment,
)
from app.services import courses as courses_service
from app.services import exits as exits_service
from app.services import finance as finance_service
from app.services import payments as payments_service
from app.services import receipts as receipts_service
from app.services import schedule as schedule_service

MONTHS = 12  # on the charts, the current one last
BASE_MONTHS = 3  # full months the averages are taken from
RENEWAL_DAYS = 180  # courses that ended in this span make the renewal rate
GRACE = 14  # days after a course's end before "not renewed yet" becomes "left"
RETURN_WITHIN = 45  # a next course opened within this many days counts as a renewal
MIN_ENDED = 5  # fewer ended courses than this say nothing about a rate
AHEAD = 30  # days of the forecast
_TOP = 3


@dataclass(frozen=True)
class Ended:
    course: Course
    on: date
    renewed: bool | None  # None: it ended days ago, too early to say


@dataclass(frozen=True)
class Rate:
    renewed: int = 0
    lost: int = 0

    @property
    def n(self) -> int:
        return self.renewed + self.lost

    @property
    def rate(self) -> float | None:
        """None until enough courses have ended to mean something."""
        return self.renewed / self.n if self.n >= MIN_ENDED else None


@dataclass(frozen=True)
class Base:
    """Averages over the last full months that have any money in them."""

    months: int
    income: int
    expenses: int
    payers: float  # students who paid, per month
    sessions: float  # sessions held, per month

    @property
    def net(self) -> int:
        return self.income - self.expenses

    @property
    def per_student(self) -> int | None:
        return round(self.income / self.payers) if self.payers and self.income > 0 else None

    @property
    def break_even(self) -> int | None:
        """Paying students a month needs before it leaves anything."""
        if not self.per_student or self.expenses <= 0:
            return None
        return ceil(self.expenses / self.per_student)

    def cost_per_session(self, share: float) -> int | None:
        """`share`: the part of the fees that classes bring; remote courses carry the rest."""
        if self.sessions <= 0 or self.expenses <= 0:
            return None
        return round(self.expenses * share / self.sessions)


@dataclass(frozen=True)
class MonthLine:
    label: str
    billed: int  # fees of the courses that started in it
    received: int
    expenses: int
    ended: Rate
    pending: int = 0


@dataclass(frozen=True)
class DebtAge:
    key: str
    count: int
    amount: int


@dataclass(frozen=True)
class Forecast:
    """The next 30 days: periods that end and would be paid again."""

    courses: int
    full: int  # if everyone renews
    expected: int | None  # at the renewal rate; None while there is none
    owed: int  # and what is already owed


@dataclass(frozen=True)
class Action:
    key: str
    tone: str  # danger | warning | info
    title: str
    body: str


@dataclass
class Book:
    """The rows every part of the analysis needs, read once."""

    today: date
    courses: list[Course]
    ended: list[Ended]
    consumed: dict[date, int] = field(default_factory=dict)


def book(db: Session) -> Book:
    today = clock.today()
    courses = list(db.scalars(
        select(Course).options(selectinload(Course.client), selectinload(Course.class_type))
        .order_by(Course.id)
    ))
    # The latest event of each session date is the one that counts.
    effective: dict[int, dict[date, AttendanceStatus]] = defaultdict(dict)
    for course_id, day, status in db.execute(
        select(AttendanceEvent.course_id, AttendanceEvent.session_date, AttendanceEvent.status)
        .order_by(AttendanceEvent.id)
    ):
        effective[course_id][day] = status
    held: dict[date, int] = defaultdict(int)
    for days in effective.values():
        for day, status in days.items():
            if status in SESSION_CONSUMING_STATUSES:
                held[day] += 1

    by_person: dict[int, list[Course]] = defaultdict(list)
    for course in courses:
        by_person[course.client_id].append(course)
    ended = []
    for course in courses:
        on = _ended_on(course, effective.get(course.id, {}), today)
        if on is not None:
            again = any(_continues(course, on, other) for other in by_person[course.client_id])
            waits = not again and (today - on).days <= GRACE
            ended.append(Ended(course, on, None if waits else again))
    return Book(today, courses, ended, held)


def _ended_on(course: Course, days: dict[date, AttendanceStatus], today: date) -> date | None:
    if course.status != CourseStatus.FINISHED:
        return None
    if course.is_term:
        return min(course.end_date, today)
    return max((d for d, s in days.items() if s != AttendanceStatus.MOVED), default=None)


def _continues(course: Course, ended: date, other: Course) -> bool:
    """`other` is the next period of `course`, not a second class taken beside it."""
    if other.id <= course.id or other.start_date > ended + timedelta(days=RETURN_WITHIN):
        return False
    return other.class_type_id == course.class_type_id or other.start_date > ended - timedelta(
        days=GRACE
    )


def rate(rows: Iterable[Ended]) -> Rate:
    said = [row.renewed for row in rows if row.renewed is not None]
    return Rate(renewed=sum(said), lost=len(said) - sum(said))


def recent_ended(found: Book, days: int = RENEWAL_DAYS) -> list[Ended]:
    since = found.today - timedelta(days=days)
    return [row for row in found.ended if row.on >= since]


def _full_months(db: Session, today: date) -> list[tuple[int, int]]:
    """The last full Jalali months, none from before the first payment."""
    first = db.scalar(select(func.min(Payment.paid_at)))
    if first is None:
        return []
    now = finance_service.month_of(today)
    months = [finance_service.shift_month(*now, -n) for n in range(BASE_MONTHS, 0, -1)]
    return [m for m in months if m >= finance_service.month_of(first)]


def base(db: Session, found: Book) -> Base | None:
    months = _full_months(db, found.today)
    if not months:
        return None
    first = finance_service.jalali_month_bounds(*months[0])[0]
    last = finance_service.jalali_month_bounds(*months[-1])[1]
    report = finance_service.report_between(db, first, last)
    payers = {
        (finance_service.month_of(day), person)
        for person, day in db.execute(
            select(Payment.person_id, Payment.paid_at)
            .where(Payment.paid_at >= first, Payment.paid_at <= last, Payment.amount > 0)
        )
    }
    n = len(months)
    return Base(
        months=n, income=round(report.income / n), expenses=round(report.expenses / n),
        payers=len(payers) / n,
        sessions=sum(c for day, c in found.consumed.items() if first <= day <= last) / n,
    )


def months(db: Session, found: Book) -> list[MonthLine]:
    now = finance_service.month_of(found.today)
    lines = []
    for back in range(MONTHS - 1, -1, -1):
        jy, jm = finance_service.shift_month(*now, -back)
        first, last = finance_service.jalali_month_bounds(jy, jm)
        report = finance_service.report_between(db, first, last)
        ended = [row for row in found.ended if first <= row.on <= last]
        lines.append(MonthLine(
            label=JALALI_MONTHS[jm - 1],
            billed=sum((c.tuition or 0) + (c.gym_fee or 0)
                       for c in found.courses if first <= c.start_date <= last),
            received=report.income, expenses=report.expenses, ended=rate(ended),
            pending=sum(row.renewed is None for row in ended),
        ))
    return lines


def debt_ages(db: Session, today: date) -> list[DebtAge]:
    """What is owed, by how long ago its course started."""
    sums = {key: [0, 0] for key in I.DEBT_AGES}
    for course, amount in payments_service.outstanding_courses(db):
        age = (today - course.start_date).days
        row = sums["new" if age <= 30 else "late" if age <= 60 else "old"]
        row[0] += 1
        row[1] += amount
    return [DebtAge(key, count, amount) for key, (count, amount) in sums.items()]


def _expected_end(db: Session, course: Course) -> date | None:
    if course.is_term:
        return course.end_date
    slots = schedule_service.build(db, course)
    return slots[-1].date if slots else None


def forecast(db: Session, found: Book, overall: Rate) -> Forecast:
    until = found.today + timedelta(days=AHEAD)
    due = []
    for course in found.courses:
        if course.status != CourseStatus.ACTIVE:
            continue
        end = _expected_end(db, course)
        if end is not None and end <= until:
            due.append(sum(courses_service.next_fees(course)))
    full = sum(due)
    return Forecast(
        courses=len(due), full=full,
        # An estimate: said to the nearest ten thousand Toman, not to the last one.
        expected=None if overall.rate is None else int(round(full * overall.rate, -4)),
        owed=sum(amount for _, amount in payments_service.outstanding_courses(db)),
    )


def top_share(db: Session, today: date, count: int = _TOP) -> float | None:
    """The part of a year's income that came from its few best-paying students."""
    totals = sorted((int(v or 0) for v in db.scalars(
        select(func.sum(Payment.amount)).where(Payment.paid_at > today - timedelta(days=365))
        .group_by(Payment.person_id)
    )), reverse=True)
    whole = sum(totals)
    if len(totals) <= count or whole <= 0:
        return None
    return sum(totals[:count]) / whole


def student_value(db: Session) -> int | None:
    """What a paying student has paid so far, on average, over all their courses."""
    totals = [int(v or 0) for v in db.scalars(
        select(func.sum(Payment.amount)).group_by(Payment.person_id)
    )]
    paid = [v for v in totals if v > 0]
    return round(sum(paid) / len(paid)) if paid else None


# --- what to do about it ---


def _percent(share: float) -> int:
    return round(share * 100)


def _cost_jump(db: Session, today: date) -> Action | None:
    """The last full month against the three before it."""
    now = finance_service.month_of(today)
    totals = []
    for back in range(4, 0, -1):
        jy, jm = finance_service.shift_month(*now, -back)
        totals.append(finance_service.month_report(db, jy, jm))
    *before, last = totals
    usual = sum(r.expenses for r in before) / len(before)
    if any(r.expenses <= 0 for r in before) or last.expenses < usual * 1.25:
        return None
    category = max(last.expenses_by_category, key=last.expenses_by_category.get)
    title, body = I.COST_JUMP
    return Action("cost_jump", "warning", title, body.format(
        month=JALALI_MONTHS[last.jm - 1], percent=_percent(last.expenses / usual - 1),
        category=F.CATEGORY_LABELS[category.value],
    ))


def actions(
    db: Session, found: Book, averages: Base | None, overall: Rate,
    ages: list[DebtAge], raises: list[str],
) -> list[Action]:
    """What needs the coach, the most urgent first. A line appears only when its figure says so."""
    out: list[Action] = []

    def add(key: str, tone: str, words: tuple[str, str], **values) -> None:
        out.append(Action(key, tone, words[0], words[1].format(**values)))

    if waiting := exits_service.open_requests(db):
        add("cancels", "danger", I.CANCELS, n=len(waiting))
    late = [age for age in ages if age.key != "new" and age.count]
    if late:
        add("old_debt", "danger", I.OLD_DEBT, amount=sum(a.amount for a in late),
            n=sum(a.count for a in late))
    if averages:
        if averages.expenses <= 0:
            add("no_expenses", "warning", I.NO_EXPENSES, months=averages.months)
        elif averages.net < 0:
            add("loss", "danger", I.LOSS, months=averages.months, amount=-averages.net)
    if jump := _cost_jump(db, found.today):
        out.append(jump)
    unnamed = sum(c.next_tuition is None for c in receipts_service.ending(db))
    if unnamed:
        add("no_next_price", "warning", I.NO_NEXT_PRICE, n=unnamed)
    if overall.rate is not None and overall.rate < 0.5:
        add("low_renewal", "warning", I.LOW_RENEWAL, percent=_percent(overall.rate))
    summary = exits_service.summary(db, RENEWAL_DAYS)
    if overall.lost >= MIN_ENDED and summary.total < overall.lost / 2:
        add("ask_why", "info", I.ASK_WHY, n=overall.lost, known=summary.total)
    if summary.total >= 3:
        top = summary.reasons[0]
        out.append(Action(
            "top_reason", "info",
            I.REASON_TITLE.format(reason=X.COACH_REASONS[top.reason.value],
                                  percent=_percent(top.count / summary.total)),
            I.REASON_ADVICE[top.reason.value],
        ))
    share = top_share(db, found.today)
    if share is not None and share >= 0.4:
        add("concentration", "info", I.CONCENTRATION, percent=_percent(share), n=_TOP)
    if raises:
        add("raise", "info", I.RAISE, names="، ".join(raises))
    return out


def price_leavers(db: Session, class_type_id: int) -> tuple[int, int]:
    """(left because of the price, left for any known reason) in one class."""
    since = clock.today() - timedelta(days=RENEWAL_DAYS)
    rows = [r for r in exits_service.left(db, since)
            if r.course is not None and r.course.class_type_id == class_type_id]
    return sum(r.reason == ExitReason.PRICE for r in rows), len(rows)
