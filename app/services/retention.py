"""Who is about to leave: students whose trail has gone quiet, before the course ends.

Nothing is stored. Every sign is read from attendance, training ticks, check-ins and payments,
so the list empties by itself as people come back.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.copy import growth_texts as G
from app.core import clock
from app.models import (
    AttendanceEvent,
    AttendanceStatus,
    Course,
    CourseStatus,
    FollowUp,
    PersonNote,
    PlanAssignment,
    TrainingSession,
    Workout,
    WorkoutCheck,
    WorkoutItem,
)
from app.models.person import Person
from app.models.setting import KEY_QUIET_DAYS
from app.services import check_ins as check_ins_service
from app.services import payments as payments_service
from app.services import settings as settings_service

HIGH = 3  # a score from here on is a high risk
CONTACT_DAYS = 7  # a note or a follow-up this recent: the coach is on it
_NEVER_DAYS = 7
_DEBT_DAYS = 14
_ABSENT = (AttendanceStatus.ABSENT_ALLOWED, AttendanceStatus.ABSENT_UNAUTHORIZED)
_COUNTED = (AttendanceStatus.PRESENT, *_ABSENT)


@dataclass(frozen=True)
class AtRisk:
    person: Person
    course: Course
    score: int
    reasons: list[str]
    contacted: bool

    @property
    def high(self) -> bool:
        return self.score >= HIGH


def quiet_days(db: Session) -> int:
    return max(settings_service.get_int(db, KEY_QUIET_DAYS, 14), 3)


def _attendance(db: Session) -> dict[int, list[tuple[date, AttendanceStatus]]]:
    """For each running course, its sessions in order; the latest word on a day wins."""
    days: dict[int, dict[date, AttendanceStatus]] = defaultdict(dict)
    for course_id, day, status in db.execute(
        select(AttendanceEvent.course_id, AttendanceEvent.session_date, AttendanceEvent.status)
        .join(Course, Course.id == AttendanceEvent.course_id)
        .where(Course.status == CourseStatus.ACTIVE).order_by(AttendanceEvent.id)
    ):
        days[course_id][day] = status
    return {
        course_id: [(day, status) for day, status in sorted(found.items()) if status in _COUNTED]
        for course_id, found in days.items()
    }


def _in_gym(
    course: Course, sessions: list[tuple[date, AttendanceStatus]], today: date, quiet: int
) -> list[tuple[int, str]]:
    if course.travel_declared:  # away by arrangement
        return []
    running = (today - course.start_date).days
    came = [day for day, status in sessions if status == AttendanceStatus.PRESENT]
    found = []
    if not came:
        if running >= _NEVER_DAYS:
            found.append((3, G.RISK_NEVER_CAME.format(n=running)))
    elif (gone := (today - came[-1]).days) >= quiet:
        found.append((3, G.RISK_QUIET.format(n=gone)))
    if came and len(sessions) >= 2 and all(status in _ABSENT for _, status in sessions[-2:]):
        found.append((2, G.RISK_ABSENT))
    month = [status for day, status in sessions if day > today - timedelta(days=30)]
    if len(month) >= 4 and month.count(AttendanceStatus.PRESENT) * 2 < len(month):
        found.append((1, G.RISK_RATE))
    return found


def _ticks(db: Session) -> dict[int, tuple[date, date | None]]:
    """By student: the day the newest built program was sent, and the last day they ticked."""
    sent = {
        person_id: clock.local_date(stamp) for person_id, stamp in db.execute(
            select(Workout.person_id, func.max(PlanAssignment.created_at))
            .join(PlanAssignment, PlanAssignment.id == Workout.assignment_id)
            .group_by(Workout.person_id))
    }
    ticked = dict(db.execute(
        select(Workout.person_id, func.max(WorkoutCheck.day))
        .join(WorkoutItem, WorkoutItem.workout_id == Workout.id)
        .join(WorkoutCheck, WorkoutCheck.item_id == WorkoutItem.id)
        .group_by(Workout.person_id)
    ).all())
    for person_id, day in db.execute(
        select(TrainingSession.person_id, func.max(TrainingSession.day))
        .where(TrainingSession.sets.any()).group_by(TrainingSession.person_id)
    ):
        ticked[person_id] = max(day, ticked.get(person_id, day))
    return {person_id: (day, ticked.get(person_id)) for person_id, day in sent.items()}


def _contacted(db: Session, today: date) -> set[int]:
    since = today - timedelta(days=CONTACT_DAYS)
    found = set()
    for person_id, latest in (
        *db.execute(select(PersonNote.person_id, func.max(PersonNote.created_at))
                    .group_by(PersonNote.person_id)),
        *db.execute(select(FollowUp.person_id, func.max(FollowUp.created_at))
                    .where(FollowUp.person_id.is_not(None)).group_by(FollowUp.person_id)),
    ):
        if clock.local_date(latest) >= since:
            found.add(person_id)
    return found


def at_risk(db: Session) -> list[AtRisk]:
    """Highest risk first. A debt alone is a payment matter, not a sign of leaving."""
    today, quiet = clock.today(), quiet_days(db)
    sessions, ticks, contacted = _attendance(db), _ticks(db), _contacted(db, today)
    check_ins = check_ins_service.latest(db) if check_ins_service.is_on(db) else None
    reported = check_ins_service.reported(db, today - timedelta(days=20))
    best: dict[int, AtRisk] = {}
    for course in db.scalars(
        select(Course).options(selectinload(Course.client))
        .where(Course.status == CourseStatus.ACTIVE).order_by(Course.id)
    ):
        person = course.client
        if not person.is_active or course.start_date > today:
            continue
        running = (today - course.start_date).days
        if course.is_term:
            found = []
            if person.id in ticks:
                sent, last = ticks[person.id]
                gone = (today - max(filter(None, (sent, last, course.start_date)))).days
                if gone >= quiet:
                    found.append((3, G.RISK_NO_TICKS.format(n=gone)))
        else:
            found = _in_gym(course, sessions.get(course.id, []), today, quiet)
        if check_ins is not None:
            row = check_ins.get(person.id)
            # Whoever never wrote one may have had it switched on only today.
            silent = row and person.id not in reported and (today - row.week).days >= 21
            if course.is_term and running >= 14 and silent:
                found.append((2, G.RISK_NO_CHECKIN))
            elif row and (today - row.week).days < 14 and check_ins_service.is_low(row):
                found.append((2, G.RISK_LOW_CHECKIN))
        if not found:
            continue
        if running >= _DEBT_DAYS and payments_service.course_balance(db, course)["outstanding"]:
            found.append((1, G.RISK_DEBT.format(n=running)))
        row = AtRisk(person, course, sum(score for score, _ in found),
                     [reason for _, reason in found], person.id in contacted)
        if person.id not in best or row.score > best[person.id].score:
            best[person.id] = row
    return sorted(best.values(), key=lambda r: (r.contacted, -r.score, r.person.name))
