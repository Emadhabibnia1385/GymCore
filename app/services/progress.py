"""How a student is doing against what they asked for: goals, monthly reports, and what the
figures say.

Nothing derived is stored: a goal's percentage, its pace and every signal are worked out from
the measurements, the attendance history and the records each time they are asked for.

The limits on pace come from reviews of resistance-trained people: losing 0.5–1% of body weight
a week keeps the most muscle (PMC8471721), gaining 0.25–0.5% a week keeps fat gain small
(Iraki 2019, PMC6680710). Estimated body fat is the US Navy circumference method.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from math import log10

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.copy import progress_texts as T
from app.copy import workouts_texts as W
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.jalali import JALALI_MONTHS, format_jalali, gregorian_to_jalali
from app.models import (
    AttendanceStatus,
    BodyMeasurement,
    BodyProfile,
    CheckIn,
    Course,
    CourseStatus,
    Gender,
    NotificationKind,
    Person,
    ProgressGoal,
    WeeklyCheckIn,
    Workout,
    WorkoutCheck,
    WorkoutItem,
)
from app.models.setting import KEY_CHECKIN_DAYS, KEY_CHECKIN_REMIND
from app.notifications import service as ledger
from app.services import body as body_service
from app.services import branding, notifications
from app.services import courses as courses_service
from app.services import records as records_service
from app.services import settings as settings_service

SCORES = tuple(T.SCORES)
_TEXTS = {"win": 500, "obstacle": 500, "pain": 500, "question": 1000}
MAX_LOSS, MAX_GAIN = 1.0, 0.5  # percent of body weight a week
STALL_DAYS, STALL_PERCENT = 28, 0.5
ON_TRACK = 0.8  # of the way expected by now
_ABSENT = (AttendanceStatus.ABSENT_ALLOWED, AttendanceStatus.ABSENT_UNAUTHORIZED)
_FA_DIGITS = str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫")


def fa(value: float) -> str:
    return f"{round(value, 1):g}".translate(_FA_DIGITS)


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


# --- goals ---


class GoalStatus(str, enum.Enum):
    WAITING = "WAITING"  # nothing measured since it was set
    ON_TRACK = "ON_TRACK"
    BEHIND = "BEHIND"
    AWAY = "AWAY"  # moved the other way
    REACHED = "REACHED"


@dataclass(frozen=True)
class GoalState:
    goal: ProgressGoal
    status: GoalStatus
    latest: float
    percent: int  # of the way, 0 to 100
    expected: int  # where a straight line would be on the day last measured
    forecast: date | None  # when it is reached at the pace so far


def goals(db: Session, person_id: int) -> list[ProgressGoal]:
    return list(db.scalars(
        select(ProgressGoal).where(ProgressGoal.person_id == person_id).order_by(ProgressGoal.id)
    ))


def get_goal(db: Session, goal_id: int) -> ProgressGoal:
    row = db.get(ProgressGoal, goal_id)
    if row is None:
        raise NotFoundError(T.GOAL_NOT_FOUND)
    return row


def save_goal(
    db: Session, person_id: int, metric: str, target_value: float, due_on: date,
    start_value: float | None = None, start_on: date | None = None, goal_id: int | None = None,
) -> ProgressGoal:
    """A start left out is the newest measurement of that measure, on its own day."""
    if metric not in body_service.SIZES:
        raise ValidationError(T.GOAL_METRIC)
    field = W.FIELDS[metric]
    if start_value is None:
        rows = body_service.measurements(db, person_id)
        last = next((m for m in reversed(rows) if getattr(m, metric) is not None), None)
        if last is None:
            raise ValidationError(T.GOAL_START.format(field=field))
        start_value, start_on = getattr(last, metric), last.measured_on
    start_on = start_on or clock.today()
    if start_on > clock.today():
        raise ValidationError(W.FUTURE_DATE)
    low, high = body_service.range_of(metric)
    if not (low <= start_value <= high and low <= target_value <= high):
        raise ValidationError(W.MEASUREMENT_RANGE.format(field=field))
    if start_value == target_value:
        raise ValidationError(T.GOAL_SAME)
    if not 7 <= (due_on - start_on).days <= 3 * 366:
        raise ValidationError(T.GOAL_DUE)
    if any(g.metric == metric and g.id != goal_id for g in goals(db, person_id)):
        raise ConflictError(T.GOAL_EXISTS.format(field=field))
    row = get_goal(db, goal_id) if goal_id else ProgressGoal(person_id=person_id)
    row.metric, row.start_value, row.target_value = metric, start_value, target_value
    row.start_on, row.due_on = start_on, due_on
    db.add(row)
    db.commit()
    return row


def delete_goal(db: Session, goal_id: int) -> None:
    db.delete(get_goal(db, goal_id))
    db.commit()


def planned(goal: ProgressGoal, day: date) -> float:
    """Where a straight line from the start to the target is on a day."""
    share = (day - goal.start_on).days / (goal.due_on - goal.start_on).days
    return goal.start_value + (goal.target_value - goal.start_value) * min(max(share, 0), 1)


def state_of(goal: ProgressGoal, rows: list[BodyMeasurement]) -> GoalState:
    """`rows` oldest first."""
    seen = [
        (m.measured_on, getattr(m, goal.metric)) for m in rows
        if m.measured_on > goal.start_on and getattr(m, goal.metric) is not None
    ]
    if not seen:
        return GoalState(goal, GoalStatus.WAITING, goal.start_value, 0, 0, None)
    day, latest = seen[-1]
    whole = goal.target_value - goal.start_value
    done = (latest - goal.start_value) / whole
    expected = (planned(goal, day) - goal.start_value) / whole
    forecast = None
    if done >= 1:
        status = GoalStatus.REACHED
    elif done < 0:
        status = GoalStatus.AWAY
    else:
        status = GoalStatus.ON_TRACK if done >= expected * ON_TRACK else GoalStatus.BEHIND
        days = (day - goal.start_on).days / done if done else None
        if days is not None and days < 3650:
            forecast = goal.start_on + timedelta(days=round(days))
    return GoalState(
        goal, status, latest, round(min(max(done, 0), 1) * 100), round(expected * 100), forecast
    )


# --- the monthly report ---


def check_ins(db: Session, person_id: int) -> list[CheckIn]:
    """Oldest first, as a chart reads."""
    return list(db.scalars(
        select(CheckIn).where(CheckIn.person_id == person_id).order_by(CheckIn.day, CheckIn.id)
    ))


def get_check_in(db: Session, check_in_id: int) -> CheckIn:
    row = db.get(CheckIn, check_in_id)
    if row is None:
        raise NotFoundError(T.CHECK_IN_NOT_FOUND)
    return row


def submit(
    db: Session, person: Person, sizes: dict[str, float | None],
    scores: dict[str, int | None], **texts: str | None,
) -> CheckIn:
    """The student's report of today. Sent again the same day, it replaces the first one, so a
    lost answer never makes two; once the coach has seen it, it stays as it is."""
    if any(v is not None and not 1 <= v <= 5 for v in scores.values()):
        raise ValidationError(T.SCORE_RANGE)
    today = clock.today()
    row = db.scalar(
        select(CheckIn).where(CheckIn.person_id == person.id, CheckIn.day == today)
    )
    if row is not None and row.reviewed_at is not None:
        raise ConflictError(T.CHECK_IN_REVIEWED)
    first = row is None
    measurement = body_service.save_measurement(
        db, person.id, today, sizes, row.measurement_id if row else _weighed_today(db, person.id),
        by_student=True,
    )
    if row is None:
        row = CheckIn(person_id=person.id, day=today)
        db.add(row)
    row.measurement_id = measurement.id
    for key in SCORES:
        setattr(row, key, scores.get(key))
    for key, limit in _TEXTS.items():
        setattr(row, key, (texts.get(key) or "").strip()[:limit] or None)
    db.commit()
    if first:
        text = T.ARRIVED.format(name=person.name)
        if row.pain:
            text += T.ARRIVED_PAIN.format(pain=row.pain)
        if row.question:
            text += T.ARRIVED_QUESTION.format(question=row.question)
        notifications.notify_owner(text)
    return row


def _weighed_today(db: Session, person_id: int) -> int | None:
    """Today's weekly check-in already made a measurement: the report completes that one."""
    return db.scalar(
        select(BodyMeasurement.id).join(
            WeeklyCheckIn, WeeklyCheckIn.measurement_id == BodyMeasurement.id
        ).where(
            WeeklyCheckIn.person_id == person_id, BodyMeasurement.measured_on == clock.today()
        ).limit(1)
    )


def own_open_measurement(db: Session, person_id: int, measurement_id: int) -> BodyMeasurement:
    """The measurement of the student's own report, while they may still add photos to it."""
    row = db.scalar(select(CheckIn).where(
        CheckIn.measurement_id == measurement_id, CheckIn.person_id == person_id
    ))
    if row is None:
        raise NotFoundError(T.CHECK_IN_NOT_FOUND)
    if row.reviewed_at is not None:
        raise ConflictError(T.CHECK_IN_CLOSED)
    return row.measurement


def review(db: Session, check_in_id: int, reply: str | None) -> CheckIn:
    """The coach has seen it; with words, the student is told them."""
    row = get_check_in(db, check_in_id)
    text = (reply or "").strip()[:3000] or None
    is_new = text is not None and text != row.reply
    row.reply = text
    row.reviewed_at = row.reviewed_at or utcnow()
    db.commit()
    if is_new:
        notifications.notify_person(
            db, row.person, T.REPLIED.format(date=format_jalali(row.day), reply=text) + link()
        )
    return row


def link() -> str:
    base = get_settings().app_base_url.rstrip("/")
    return T.LINK.format(url=f"{base}/progress") if base else ""


def every(db: Session) -> int:
    """Days between two reports."""
    return max(settings_service.get_int(db, KEY_CHECKIN_DAYS, 30), 7)


# --- what else is known: strength and training days ---


@dataclass(frozen=True)
class Lift:
    exercise: str
    points: list[tuple[date, float]]  # estimated 1RM, oldest first

    @property
    def change(self) -> float:
        """Percent, from the first record to the newest."""
        return (self.points[-1][1] / self.points[0][1] - 1) * 100


def strength(db: Session, person_id: int) -> list[Lift]:
    """Exercises with at least two records on different days, the most recorded first."""
    lifts: dict[int, tuple[str, dict[date, float]]] = {}
    for row in reversed(records_service.history(db, person_id)):
        _, days = lifts.setdefault(row.exercise_id, (row.exercise.name, {}))
        value = records_service.one_rm(row.weight, row.reps)
        days[row.recorded_on] = max(days.get(row.recorded_on, 0), value)
    found = [Lift(name, sorted(days.items())) for name, days in lifts.values() if len(days) > 1]
    return sorted(found, key=lambda lift: -len(lift.points))


@dataclass(frozen=True)
class Presence:
    present: set[date]
    absent: set[date]
    ticked: set[date]  # days with an exercise ticked in a program


def presence(db: Session, person_id: int) -> Presence:
    present, absent = set(), set()
    for course in db.scalars(courses_service.list_stmt(person_id)):
        for day, status in courses_service.effective_status_map(db, course.id).items():
            if status == AttendanceStatus.PRESENT:
                present.add(day)
            elif status in _ABSENT:
                absent.add(day)
    ticked = set(db.scalars(
        select(WorkoutCheck.day).join(WorkoutItem, WorkoutItem.id == WorkoutCheck.item_id)
        .join(Workout, Workout.id == WorkoutItem.workout_id)
        .where(Workout.person_id == person_id).distinct()
    ))
    return Presence(present, absent, ticked)


def training_months(seen: Presence, count: int = 6) -> list[tuple[str, int]]:
    """Training days in each of the last Jalali months, this one last."""
    today = clock.today()
    year, month, _ = gregorian_to_jalali(today.year, today.month, today.day)
    days: dict[tuple[int, int], int] = {}
    for day in seen.present | seen.ticked:
        y, m, _ = gregorian_to_jalali(day.year, day.month, day.day)
        days[(y, m)] = days.get((y, m), 0) + 1
    at = [divmod(year * 12 + month - 1 - back, 12) for back in range(count - 1, -1, -1)]
    return [(JALALI_MONTHS[m], days.get((y, m + 1), 0)) for y, m in at]


def estimated_fat(profile: BodyProfile | None, row: BodyMeasurement) -> float | None:
    """Body fat from the tape: a man's waist is read at the navel, a woman's at its narrowest."""
    if profile is None or not profile.height_cm or not row.neck or profile.gender is None:
        return None
    tall = log10(profile.height_cm)
    if profile.gender == Gender.MALE:
        belly = row.abdomen or row.waist
        if not belly or belly <= row.neck:
            return None
        density = 1.0324 - 0.19077 * log10(belly - row.neck) + 0.15456 * tall
    else:
        if not row.waist or not row.hip or row.waist + row.hip <= row.neck:
            return None
        density = 1.29579 - 0.35004 * log10(row.waist + row.hip - row.neck) + 0.22100 * tall
    value = round(495 / density - 450, 1)
    return value if 3 <= value <= 65 else None


# --- what the figures say ---


@dataclass(frozen=True)
class Signal:
    tone: str  # success, info, warning or danger
    text: str


def _weekly_percent(rows: list[BodyMeasurement]) -> tuple[float, int] | None:
    """The weight's change in percent a week, over the newest stretch of at least a week."""
    weighed = [(m.measured_on, m.weight) for m in rows if m.weight is not None]
    if not weighed:
        return None
    day, last = weighed[-1]
    before = next((w for w in reversed(weighed) if (day - w[0]).days >= 7), None)
    if before is None:
        return None
    days = (day - before[0]).days
    return (last / before[1] - 1) * 100 / (days / 7), days


def _stalled(rows: list[BodyMeasurement]) -> int | None:
    """For how many days the weight has not moved, if that is long enough to say."""
    weighed = [(m.measured_on, m.weight) for m in rows if m.weight is not None]
    if not weighed:
        return None
    day, last = weighed[-1]
    since = day
    for when, weight in reversed(weighed):
        if abs(weight / last - 1) * 100 > STALL_PERCENT:
            break
        since = when
    days = (day - since).days
    return days if days >= STALL_DAYS else None


def _body_signals(states: list[GoalState], rows: list[BodyMeasurement]) -> list[Signal]:
    found = []
    weight = next((s for s in states if s.goal.metric == "weight"), None)
    pace = _weekly_percent(rows)
    if pace and pace[0] < -MAX_LOSS:
        found.append(Signal("warning", T.WEIGHT_FAST_LOSS.format(p=fa(-pace[0]))))
    elif pace and pace[0] > MAX_GAIN:
        found.append(Signal("warning", T.WEIGHT_FAST_GAIN.format(p=fa(pace[0]))))
    still = _stalled(rows)
    if still and weight and weight.status != GoalStatus.REACHED:
        found.append(Signal("warning", T.WEIGHT_STALL.format(days=fa(still))))
    measured = [m for m in rows if m.waist is not None]
    if len(measured) > 1:
        before, now = measured[-2:]
        change = now.waist - before.waist
        steady = (before.weight and now.weight
                  and abs(now.weight / before.weight - 1) * 100 <= 1)
        if change <= -1 and steady:
            found.append(Signal("success", T.RECOMPOSITION.format(n=fa(-change))))
        elif change >= 2:
            found.append(Signal("info", T.WAIST_UP.format(n=fa(change))))
    return found


def _goal_signals(states: list[GoalState]) -> list[Signal]:
    found = []
    for state in states:
        goal, field = state.goal, W.FIELDS[state.goal.metric]
        words = {"field": field, "percent": fa(state.percent), "expected": fa(state.expected)}
        if state.status == GoalStatus.REACHED:
            found.append(Signal("success", T.GOAL_REACHED.format(**words)))
        elif goal.due_on < clock.today():
            found.append(Signal("danger", T.GOAL_LATE.format(**words)))
        elif state.status == GoalStatus.AWAY:
            found.append(Signal("danger", T.GOAL_AWAY.format(**words)))
        elif state.status == GoalStatus.BEHIND:
            found.append(Signal("warning", T.GOAL_BEHIND.format(**words)))
        elif state.status == GoalStatus.ON_TRACK:
            found.append(Signal("success", T.GOAL_AHEAD.format(**words)))
        weeks = (goal.due_on - goal.start_on).days / 7
        need = (1 - goal.target_value / goal.start_value) * 100 / weeks
        if goal.metric == "weight" and need > MAX_LOSS and state.status != GoalStatus.REACHED:
            found.append(Signal("warning", T.GOAL_FAST.format(p=fa(need))))
    return found


def _habit_signals(reports: list[CheckIn], seen: Presence) -> list[Signal]:
    found = []
    since = clock.today() - timedelta(days=30)
    present = sum(day > since for day in seen.present)
    total = present + sum(day > since for day in seen.absent)
    if total >= 4 and present / total < 0.7:
        found.append(Signal("warning", T.ATTENDANCE_LOW.format(
            present=fa(present), total=fa(total)
        )))
    if reports:
        last = reports[-1]
        for key, label in T.SCORES.items():
            value = getattr(last, key)
            if value is not None and value <= 2:
                found.append(Signal("warning", T.SCORE_LOW.format(field=label, n=fa(value))))
        if last.pain:
            found.append(Signal("danger", T.PAIN.format(text=last.pain)))
    return found


def _strength_signals(lifts: list[Lift]) -> list[Signal]:
    found = []
    for lift in lifts[:3]:
        words = {"name": lift.exercise, "n": fa(abs(lift.change))}
        if lift.change >= 2.5:
            found.append(Signal("success", T.STRENGTH_UP.format(**words)))
        elif lift.change <= -5:
            found.append(Signal("info", T.STRENGTH_DOWN.format(**words)))
    return found


@dataclass(frozen=True)
class Insight:
    states: list[GoalState]
    rows: list[BodyMeasurement]
    reports: list[CheckIn]
    lifts: list[Lift]
    months: list[tuple[str, int]]
    signals: list[Signal]
    fat: float | None  # estimated from the newest measurement that allows it
    last_on: date | None  # of a report, or of a measurement with more than the weight
    due_on: date | None  # of the next report; None: there is none yet


def insight(db: Session, person_id: int) -> Insight:
    rows, reports = body_service.measurements(db, person_id), check_ins(db, person_id)
    states = [state_of(goal, rows) for goal in goals(db, person_id)]
    lifts, seen = strength(db, person_id), presence(db, person_id)
    last_on = _last_on(rows, reports)
    late = (clock.today() - last_on).days if last_on else 0
    signals = [
        *_goal_signals(states), *_body_signals(states, rows), *_habit_signals(reports, seen),
        *_strength_signals(lifts),
    ]
    if late > every(db):
        signals.append(Signal("info", T.OVERDUE.format(days=fa(late))))
    order = {"danger": 0, "warning": 1, "success": 2, "info": 3}
    profile = body_service.profile(db, person_id)
    fats = (estimated_fat(profile, m) for m in reversed(rows))
    return Insight(
        states, rows, reports, lifts, training_months(seen),
        sorted(signals, key=lambda s: order[s.tone]),
        next((value for value in fats if value is not None), None),
        last_on, last_on + timedelta(days=every(db)) if last_on else None,
    )


def _last_on(rows: list[BodyMeasurement], reports: list[CheckIn]) -> date | None:
    """The last full look at the student. A weight alone is not one: whoever steps on the scale
    every week would otherwise never be asked for the monthly report."""
    full = (
        m.measured_on for m in reversed(rows)
        if any(getattr(m, key) is not None for key in body_service.SIZES if key != "weight")
    )
    days = [*([day] if (day := next(full, None)) else []), *(r.day for r in reports[-1:])]
    return max(days, default=None)


# --- every student at once ---


@dataclass(frozen=True)
class BoardRow:
    person: Person
    last_on: date | None
    is_due: bool
    unread: int  # reports the coach has not seen
    percent: int | None  # the mean of the goals; None without one
    status: GoalStatus | None  # the goal that needs the most attention
    weight: float | None
    weight_change: float | None  # from the weighing before


_WORST = (
    GoalStatus.AWAY, GoalStatus.BEHIND, GoalStatus.WAITING, GoalStatus.ON_TRACK,
    GoalStatus.REACHED,
)


def _running(db: Session) -> list[Course]:
    """Active courses of active students, one each."""
    first: dict[int, Course] = {}
    for course in courses_service.list_courses(db, status=CourseStatus.ACTIVE):
        if course.client.is_active:
            first.setdefault(course.client_id, course)
    return list(first.values())


def board(db: Session) -> list[BoardRow]:
    """Students with a running course and anyone whose report waits; who needs the coach first."""
    waiting = db.scalars(
        select(Person).join(CheckIn, CheckIn.person_id == Person.id)
        .where(CheckIn.reviewed_at.is_(None))
    )
    people = {p.id: p for p in [*(c.client for c in _running(db)), *waiting]}
    found, days = [], every(db)
    for person in people.values():
        rows, reports = body_service.measurements(db, person.id), check_ins(db, person.id)
        states = [state_of(goal, rows) for goal in goals(db, person.id)]
        weights = [m.weight for m in rows if m.weight is not None]
        last_on = _last_on(rows, reports)
        found.append(BoardRow(
            person, last_on,
            last_on is None or (clock.today() - last_on).days >= days,
            sum(r.reviewed_at is None for r in reports),
            round(sum(s.percent for s in states) / len(states)) if states else None,
            min((s.status for s in states), key=_WORST.index, default=None),
            weights[-1] if weights else None,
            round(weights[-1] - weights[-2], 1) if len(weights) > 1 else None,
        ))
    return sorted(found, key=lambda r: (
        r.unread == 0, r.status not in _WORST[:2], not r.is_due, r.last_on or date.min,
    ))


def remind(db: Session) -> int:
    """Ask for the monthly report, once for each time it falls due. Off until the coach turns
    it on, so an update never writes to a gym's students by itself."""
    if not settings_service.get_bool(db, KEY_CHECKIN_REMIND) or (
        "progress" in branding.get(db).hidden
    ):
        return 0
    queued, days = 0, every(db)
    for course in _running(db):
        person = course.client
        last = _last_on(
            body_service.measurements(db, person.id), check_ins(db, person.id)
        ) or course.start_date
        if (clock.today() - last).days < days or not notifications.person_targets(person):
            continue
        queued += ledger.queue(
            db, person.id, NotificationKind.MANUAL, T.REMIND + link(),
            idempotency_key=f"checkin:{person.id}:{last.isoformat()}",
        ) is not None
    return queued
