"""Price advice from the coach's own numbers. Rules, not a black box: every advice carries the
figures it rests on, and where there are too few of them it says so instead of guessing.

Prices are compared per unit — one session, or thirty days of a remote course — because courses
differ in length. Gym entry is not part of it: that money is the gym's. Nothing here changes a
running course; an accepted price is only the agreed price of the next period.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from math import ceil
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.copy import insight_texts as I
from app.core.exceptions import ValidationError
from app.models import Course, CourseStatus
from app.models.setting import KEY_INFLATION, KEY_NET_GOAL
from app.services import finance_insights as insights
from app.services import settings as settings_service

# Today's price is the middle of the prices agreed in the shorter span; in the longer one when
# too few courses started since.
SAMPLE_DAYS = (90, 180)
MIN_SAMPLE = 3
STEP = 50_000  # prices are said in round numbers; a fifth of it under a million
MAX_RAISE = 0.25  # never more than this in one go
NO_INFLATION_RAISE = 0.10  # without a renewal rate, inflation alone moves it no further
_YEAR_AGO = (270, 450)
_CHEAP = 0.9  # a student this far under today's price is listed
MAX_AMOUNT = 10**12


@dataclass(frozen=True)
class Cheap:
    course: Course
    price: int  # what this student pays for the usual length


@dataclass(frozen=True)
class Advice:
    class_type_id: int
    title: str
    term: bool
    size: int  # sessions, or days, of a usual course
    price: int  # its price today
    active: int
    verdict: str  # RAISE | HOLD | FEW_DATA
    suggested: int | None  # only with RAISE
    percent: int  # the raise, 0 without one
    ended: insights.Rate
    why: list[str] = field(default_factory=list)
    cheap: list[Cheap] = field(default_factory=list)


@dataclass(frozen=True)
class Goal:
    """What a monthly net income asks for, one of the two at a time."""

    amount: int
    gap: int  # 0: already there
    price_percent: int | None
    students: int | None


def round_up(amount: float) -> int:
    step = STEP if amount >= 1_000_000 else STEP // 5
    return ceil(round(amount, 4) / step) * step


def _length(course: Course) -> int:
    if course.is_term:
        return max((course.end_date - course.start_date).days, 1)
    return max(course.sessions_total, 1)


def _unit(course: Course) -> float:
    return course.tuition / _length(course)


def _class_share(found: insights.Book) -> float:
    """The part of the last half year's tuition that came from classes, not remote courses."""
    recent = [c for c in found.courses
              if c.tuition and (found.today - c.start_date).days <= SAMPLE_DAYS[-1]]
    whole = sum(c.tuition for c in recent)
    return sum(c.tuition for c in recent if not c.is_term) / whole if whole else 1.0


def goal_of(db: Session) -> int:
    return settings_service.get_int(db, KEY_NET_GOAL, 0)


def inflation_of(db: Session) -> int:
    return settings_service.get_int(db, KEY_INFLATION, 0)


def save_settings(db: Session, goal: int | None, inflation: int | None) -> None:
    """None leaves a value as it is; 0 takes it out."""
    if goal is not None:
        if not 0 <= goal <= MAX_AMOUNT:
            raise ValidationError(I.AMOUNT)
        settings_service.set_value(db, KEY_NET_GOAL, str(goal))
    if inflation is not None:
        settings_service.set_value(db, KEY_INFLATION, str(min(max(inflation, 0), 300)))


def _advice(
    db: Session, courses: list[Course], found: insights.Book, averages: insights.Base | None,
    inflation: int,
) -> Advice | None:
    today = found.today
    priced = [c for c in courses if c.tuition]
    recent: list[Course] = []
    for span in SAMPLE_DAYS:
        if len(recent) < MIN_SAMPLE:
            recent = [c for c in priced if (today - c.start_date).days <= span]
    active = [c for c in courses if c.status == CourseStatus.ACTIVE]
    if not recent:
        return None
    kind = recent[-1].class_type
    unit = median(_unit(c) for c in recent)
    size = round(median(_length(c) for c in recent))
    price = round(unit * size)
    term = recent[-1].is_term
    ended = insights.rate(
        row for row in insights.recent_ended(found) if row.course.class_type_id == kind.id
    )
    why: list[str] = []

    def result(verdict: str, percent: float = 0, suggested: int | None = None) -> Advice:
        cheap = sorted(
            (Cheap(c, round(_unit(c) * size)) for c in active
             if c.tuition and _unit(c) < unit * _CHEAP and c.next_tuition is None),
            key=lambda row: row.price,
        )
        return Advice(
            class_type_id=kind.id, title=kind.title, term=term, size=size, price=price,
            active=len(active), verdict=verdict, suggested=suggested, percent=round(percent),
            ended=ended, why=why, cheap=cheap[:10],
        )

    if len(recent) < MIN_SAMPLE:
        why.append(I.WHY_SAMPLE)
        return result("FEW_DATA")

    # How many go on, and how many left because of the price.
    share = ended.rate
    if share is None:
        why.append(I.WHY_FEW.format(n=ended.n))
        raise_by = 0.0
    else:
        why.append(I.WHY_RENEWAL.format(
            renewed=ended.renewed, n=ended.n, percent=round(share * 100)))
        raise_by = 0.15 if share >= 0.75 else 0.10 if share >= 0.6 else 0.0
    by_price, known = insights.price_leavers(db, kind.id)
    if by_price:
        why.append(I.WHY_PRICE_EXITS.format(n=by_price, known=known))
    hold = (share is not None and share < 0.4) or (known >= 3 and by_price / known >= 0.35)

    # The same class a year ago, and what the coach says prices did meanwhile.
    old = [_unit(c) for c in priced
           if _YEAR_AGO[0] <= (today - c.start_date).days <= _YEAR_AGO[1]]
    if len(old) >= MIN_SAMPLE:
        grown = unit / median(old) - 1
        why.append(I.WHY_YEAR.format(percent=round(grown * 100)) if grown >= 0.01
                   else I.WHY_YEAR_FLAT)
        behind = (1 + inflation / 100) / (1 + grown) - 1 if inflation else 0
        if behind >= 0.01:
            why.append(I.WHY_BEHIND.format(inflation=inflation, percent=round(behind * 100)))
            raise_by = max(raise_by, min(behind, MAX_RAISE if share is not None
                                         else NO_INFLATION_RAISE))

    # A session that costs more than it brings.
    cost = averages.cost_per_session(_class_share(found)) if averages and not term else None
    if cost and cost > unit:
        why.append(I.WHY_COST.format(cost=cost, price=round(unit)))
        raise_by = max(raise_by, min(cost / unit - 1, MAX_RAISE))

    if hold or raise_by < 0.01:
        # Without a renewal rate or a reason to hold, nothing is known either way.
        return result("HOLD" if hold or share is not None else "FEW_DATA")
    suggested = round_up(price * (1 + raise_by))
    percent = (suggested / price - 1) * 100
    # Same income from fewer students: p ÷ (1 + p) of them may go.
    why.append(I.WHY_BREAK_EVEN.format(
        percent=round(percent), n=int(100 * percent / (100 + percent))))
    return result("RAISE", percent, suggested)


def advise(
    db: Session, found: insights.Book, averages: insights.Base | None
) -> list[Advice]:
    """One advice for each class with prices in the last half year, the busiest first."""
    by_class: dict[int, list[Course]] = defaultdict(list)
    for course in found.courses:
        by_class[course.class_type_id].append(course)
    inflation = inflation_of(db)
    rows = [_advice(db, rows, found, averages, inflation) for rows in by_class.values()]
    return sorted((r for r in rows if r), key=lambda r: (-r.active, r.title))


def goal(db: Session, averages: insights.Base | None) -> Goal | None:
    amount = goal_of(db)
    if amount <= 0 or averages is None:
        return None
    gap = max(amount - averages.net, 0)
    return Goal(
        amount=amount, gap=gap,
        price_percent=ceil(100 * gap / averages.income) if averages.income > 0 else None,
        students=ceil(gap / averages.per_student) if averages.per_student else None,
    )


def apply(db: Session, class_type_id: int, price: int) -> int:
    """Make `price` (for the class's usual length) the next period's price of its running
    courses, each by its own length. A price already agreed, or a lower one, is left alone."""
    if not 0 < price <= MAX_AMOUNT:
        raise ValidationError(I.AMOUNT)
    found = insights.book(db)
    rows = [c for c in found.courses if c.class_type_id == class_type_id]
    current = _advice(db, rows, found, None, 0)
    if current is None:
        raise ValidationError(I.NO_ADVICE)
    changed = 0
    for course in db.scalars(select(Course).where(
        Course.class_type_id == class_type_id, Course.status == CourseStatus.ACTIVE,
        Course.next_tuition.is_(None), Course.tuition > 0,
    )):
        tuition = round_up(price * _length(course) / current.size)
        if tuition > course.tuition:
            course.next_tuition = tuition
            course.next_gym_fee = course.gym_fee or 0
            changed += 1
    db.commit()
    return changed
