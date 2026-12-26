"""Why students stop: the question, the answer, and what the answers add up to.

A student's request to cancel closes nothing and moves no money. It reaches the coach as a
message, a note on the timeline and a follow-up due today; the coach talks to them, then closes
the course as always, or marks that they stayed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.copy import exit_texts as X
from app.core import clock
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import (
    Course,
    CourseExit,
    CourseStatus,
    ExitKind,
    ExitReason,
    ExitSource,
    FollowUp,
    PaymentReceipt,
    Person,
    ReceiptStatus,
)
from app.services import courses as courses_service
from app.services import crm as crm_service
from app.services import notifications
from app.services import payments as payments_service

# A student is asked why they did not renew once a week has passed, and not for ever.
ASK_AFTER = 7
ASK_UNTIL = 90
_NOTE_MAX = 500
_RUNNING = (CourseStatus.ACTIVE, CourseStatus.PAUSED)


# --- the student ---


def _answers(db: Session, course_id: int) -> list[CourseExit]:
    return list(db.scalars(
        select(CourseExit).where(CourseExit.course_id == course_id).order_by(CourseExit.id)
    ))


def question(db: Session, course: Course) -> ExitKind | None:
    """What this student may be asked about this course now; None when there is nothing to ask."""
    said = [a for a in _answers(db, course.id) if a.source == ExitSource.STUDENT]
    if course.status in _RUNNING:
        # After «ماند» they may ask again; an open request is not asked twice.
        return None if any(a.stayed_at is None for a in said) else ExitKind.CANCEL
    if any(a.stayed_at is None for a in said) or _came_back(db, course):
        return None
    ended = crm_service.course_end_date(db, course)
    if ended is None or not ASK_AFTER <= (clock.today() - ended).days <= ASK_UNTIL:
        return None
    paying = db.scalar(select(PaymentReceipt.id).where(
        PaymentReceipt.course_id == course.id, PaymentReceipt.for_next.is_(True),
        PaymentReceipt.status == ReceiptStatus.WAITING,
    ).limit(1))
    return None if paying else ExitKind.NOT_RENEWED


def _came_back(db: Session, course: Course) -> bool:
    return db.scalar(select(Course.id).where(
        Course.client_id == course.client_id, Course.id > course.id,
    ).limit(1)) is not None


def to_ask(db: Session, person_id: int) -> Course | None:
    """The ended course the student has not said anything about, if it is time to ask."""
    rows = courses_service.list_courses(db, client_id=person_id)
    if not rows or any(c.status in _RUNNING for c in rows):
        return None
    last = max(rows, key=lambda c: c.id)
    return last if question(db, last) == ExitKind.NOT_RENEWED else None


def _note(text: str | None) -> str | None:
    return " ".join((text or "").split())[:_NOTE_MAX] or None


def _line(template: str, course: Course, reason: ExitReason, note: str | None) -> str:
    text = template.format(title=course.class_type.title, reason=X.COACH_REASONS[reason.value])
    return f"{text} — {note}" if note else text


def answer(
    db: Session, person: Person, course_id: int, reason: ExitReason, note: str | None = None,
    by: str = "web",
) -> CourseExit:
    """A student says why they want to stop, or why they did not go on."""
    course = db.get(Course, course_id)
    if course is None or course.client_id != person.id:
        raise NotFoundError(X.NOT_YOURS)
    kind = question(db, course)
    if kind is None:
        said = any(a.source == ExitSource.STUDENT and a.stayed_at is None
                   for a in _answers(db, course.id))
        raise ConflictError(X.ALREADY) if said else ValidationError(X.NOT_NOW)
    note = _note(note)
    row = CourseExit(
        person_id=person.id, course_id=course.id, kind=kind, reason=reason,
        source=ExitSource.STUDENT, note=note, created_by=by,
    )
    db.add(row)
    cancel = kind == ExitKind.CANCEL
    text = _line(X.REQUEST_NOTE if cancel else X.ANSWER_NOTE, course, reason, note)
    crm_service.add_note(db, person.id, text, created_by=by)
    if cancel:
        crm_service.add_follow_up(
            db, clock.today(), person_id=person.id, note=text, created_by=by
        )
        why = X.COACH_REASONS[reason.value]
        notifications.notify_owner(X.ARRIVED.format(
            name=person.name, title=course.class_type.title,
            reason=f"{why} — {note}" if note else why,
        ))
    db.refresh(row)
    return row


# --- the coach ---


def ended_early(db: Session, course: Course) -> bool:
    """Closed with sessions or days still left: worth asking the coach why."""
    if course.status != CourseStatus.FINISHED:
        return False
    if course.is_term:
        return course.end_date > clock.today()
    return courses_service.remaining_sessions(db, course) > 0


def record_by_coach(
    db: Session, course_id: int, reason: ExitReason, note: str | None = None,
    by: str | None = None,
) -> CourseExit:
    """What the coach knows about why this student stopped."""
    course = courses_service.get(db, course_id)
    note = _note(note)
    early = course.status in _RUNNING or ended_early(db, course)
    row = CourseExit(
        person_id=course.client_id, course_id=course.id, reason=reason,
        kind=ExitKind.CANCEL if early else ExitKind.NOT_RENEWED,
        source=ExitSource.COACH, note=note, created_by=by,
    )
    db.add(row)
    crm_service.add_note(
        db, course.client_id,
        _line(X.COACH_NOTE if early else X.ANSWER_NOTE, course, reason, note), created_by=by,
    )
    db.refresh(row)
    return row


def open_requests(db: Session) -> list[CourseExit]:
    """Students waiting for an answer to their request to cancel, the oldest first."""
    return list(db.scalars(
        select(CourseExit).join(Course, Course.id == CourseExit.course_id)
        .options(selectinload(CourseExit.person), selectinload(CourseExit.course))
        .where(
            CourseExit.kind == ExitKind.CANCEL, CourseExit.source == ExitSource.STUDENT,
            CourseExit.stayed_at.is_(None), Course.status.in_(_RUNNING),
        ).order_by(CourseExit.id)
    ))


def mark_stayed(db: Session, exit_id: int) -> CourseExit:
    """They talked and the student goes on: the request is closed, and so is its follow-up."""
    row = db.get(CourseExit, exit_id)
    if row is None or row.kind != ExitKind.CANCEL or row.source != ExitSource.STUDENT:
        raise NotFoundError(X.NOT_FOUND)
    if row.stayed_at is None:
        row.stayed_at = datetime.now(UTC).replace(tzinfo=None)
        chase = db.scalars(select(FollowUp).where(
            FollowUp.person_id == row.person_id, FollowUp.done.is_(False),
            FollowUp.note.like(f"{X.REQUEST_PREFIX}%"),
        ))
        for follow_up in chase:
            crm_service.complete_follow_up(db, follow_up.id)
        db.commit()
    return row


@dataclass(frozen=True)
class Settlement:
    """If the course stopped today. A suggestion to talk about; nothing is recorded."""

    total: int
    used: int  # what the sessions held, or the days gone, are worth
    paid: int

    @property
    def refund(self) -> int:
        return max(self.paid - self.used, 0)

    @property
    def owed(self) -> int:
        return max(self.used - self.paid, 0)


def settlement(db: Session, course: Course) -> Settlement:
    balance = payments_service.course_balance(db, course)
    total = balance["total_due"]
    if course.is_term:
        whole = max((course.end_date - course.start_date).days, 1)
        gone = min(max((clock.today() - course.start_date).days, 0), whole)
    else:
        whole = max(course.sessions_total, 1)
        gone = min(courses_service.consumed_sessions(db, course.id), whole)
    return Settlement(total=total, used=round(total * gone / whole), paid=balance["paid"])


# --- what the answers add up to ---


def left(db: Session, since: date) -> list[CourseExit]:
    """One answer for each course that was left since that day: the student's own word before
    the coach's, the later before the earlier. Those who stayed or came back are not here."""
    rows = db.scalars(
        select(CourseExit).options(
            selectinload(CourseExit.person), selectinload(CourseExit.course)
        ).order_by(CourseExit.id)
    )
    best: dict[object, CourseExit] = {}
    for row in rows:
        if clock.local_date(row.created_at) < since or row.stayed_at is not None:
            continue
        if row.course is not None and row.course.status in _RUNNING:
            continue  # only asked so far
        key = row.course_id or f"gone:{row.id}"
        known = best.get(key)
        if known and known.source == ExitSource.STUDENT and row.source == ExitSource.COACH:
            continue
        best[key] = row
    newest = dict(db.execute(
        select(Course.client_id, Course.id).order_by(Course.id)
    ).all())
    return [
        row for row in best.values()
        if row.course_id is None or newest.get(row.person_id, 0) <= row.course_id
    ]


@dataclass(frozen=True)
class ReasonCount:
    reason: ExitReason
    count: int


@dataclass(frozen=True)
class Summary:
    total: int
    reasons: list[ReasonCount]  # the most common first
    stayed: int  # asked to cancel and stayed
    said: list[CourseExit]  # the newest answers with words of their own


def summary(db: Session, days: int = 365) -> Summary:
    since = clock.today() - timedelta(days=days)
    rows = left(db, since)
    counts: dict[ExitReason, int] = {}
    for row in rows:
        counts[row.reason] = counts.get(row.reason, 0) + 1
    stayed = sum(
        1 for moment in db.scalars(
            select(CourseExit.stayed_at).where(CourseExit.stayed_at.is_not(None))
        ) if clock.local_date(moment) >= since
    )
    return Summary(
        total=len(rows),
        reasons=[ReasonCount(r, n) for r, n in sorted(counts.items(), key=lambda i: -i[1])],
        stayed=stayed,
        said=sorted((r for r in rows if r.note), key=lambda r: -r.id)[:10],
    )
