"""Course management.

Core rule: remaining sessions are ALWAYS computed from attendance history,
never stored. Only PRESENT and ABSENT_UNAUTHORIZED consume sessions.

Attendance is append-only, and corrections are appended (not edited), so a
session date's *effective* outcome is its most recent event. All derivations
below therefore reduce the history to the latest event per session date.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import Select, select
from sqlalchemy import delete as sa_delete
from sqlalchemy import update as sa_update
from sqlalchemy.orm import Session, selectinload

from app.core import clock
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import (
    SESSION_CONSUMING_STATUSES,
    AttendanceEvent,
    AttendanceStatus,
    Course,
    CourseExit,
    CourseStatus,
    Payment,
    PaymentKind,
    PaymentReceipt,
)
from app.services import capacity, schedule
from app.services import classes as classes_service
from app.services import persons as persons_service

MAX_TERM_DAYS = 731


def get(db: Session, course_id: int) -> Course:
    course = db.scalar(
        select(Course)
        .options(selectinload(Course.client), selectinload(Course.class_type))
        .where(Course.id == course_id)
    )
    if course is None:
        raise NotFoundError("دوره مورد نظر یافت نشد")
    return course


def list_stmt(
    client_id: int | None = None,
    status: CourseStatus | None = None,
) -> Select:
    """Select for a course list — also feeds the paginated admin pickers."""
    stmt = (
        select(Course)
        .options(selectinload(Course.client), selectinload(Course.class_type))
        .order_by(Course.created_at.desc())
    )
    if client_id is not None:
        stmt = stmt.where(Course.client_id == client_id)
    if status is not None:
        stmt = stmt.where(Course.status == status)
    return stmt


def list_courses(
    db: Session,
    client_id: int | None = None,
    status: CourseStatus | None = None,
) -> list[Course]:
    return list(db.scalars(list_stmt(client_id, status)))


def active_course(db: Session, client_id: int) -> Course | None:
    """The client's current course — what the student hub opens onto."""
    return db.scalar(list_stmt(client_id, CourseStatus.ACTIVE).limit(1))


def effective_status_map(db: Session, course_id: int) -> dict[date, AttendanceStatus]:
    """The latest recorded outcome per session date (corrections win)."""
    events = db.scalars(
        select(AttendanceEvent)
        .where(AttendanceEvent.course_id == course_id)
        .order_by(AttendanceEvent.session_date, AttendanceEvent.id)
    )
    effective: dict[date, AttendanceStatus] = {}
    for event in events:
        effective[event.session_date] = event.status  # later id overwrites → latest wins
    return effective


def consumed_sessions(db: Session, course_id: int) -> int:
    return sum(
        1
        for status in effective_status_map(db, course_id).values()
        if status in SESSION_CONSUMING_STATUSES
    )


def allowed_absence_used(db: Session, course_id: int) -> int:
    """How many excused absences the course has used.

    ``Course.allowed_absence`` is the ceiling for these (see
    services/attendance.py::record) — past it, an absence must be unauthorized.
    """
    return sum(
        1
        for status in effective_status_map(db, course_id).values()
        if status == AttendanceStatus.ABSENT_ALLOWED
    )


def remaining_sessions(db: Session, course: Course) -> int:
    return max(course.sessions_total - consumed_sessions(db, course.id), 0)


def per_session_cost(course: Course) -> int:
    """The course's price for a single session: (tuition + gym fee) ÷ sessions."""
    if course.sessions_total <= 0:
        return 0
    return round(((course.tuition or 0) + (course.gym_fee or 0)) / course.sessions_total)


def coach_cancelled_count(db: Session, course_id: int) -> int:
    """How many of the course's sessions the coach cancelled (effective outcome)."""
    return sum(
        1
        for status in effective_status_map(db, course_id).values()
        if status == AttendanceStatus.COACH_CANCELLED
    )


def coach_cancel_credit(db: Session, course: Course) -> int:
    """Money owed back for coach-cancelled sessions — one session's cost each."""
    return coach_cancelled_count(db, course.id) * per_session_cost(course)


def create(
    db: Session,
    client_id: int,
    class_type_id: int,
    sessions_total: int,
    tuition: int = 0,
    gym_fee: int = 0,
    allowed_absence: int = 0,
    start_date: date | None = None,
    weekdays: str | None = None,
    class_time: str | None = None,
    class_times: str | None = None,
    travel_declared: bool = False,
    note: str | None = None,
    _carried_credit: int = 0,
    commit: bool = True,
) -> Course:
    persons_service.get(db, client_id)
    classes_service.get(db, class_type_id)
    if sessions_total < 1:
        raise ValidationError("تعداد جلسات باید حداقل ۱ باشد")
    if tuition < 0 or gym_fee < 0:
        raise ValidationError("مبلغ نمی‌تواند منفی باشد")
    if allowed_absence < 0:
        raise ValidationError("تعداد غیبت مجاز نمی‌تواند منفی باشد")
    capacity.check_room(db, client_id)
    course = Course(
        client_id=client_id,
        class_type_id=class_type_id,
        sessions_total=sessions_total + max(_carried_credit, 0),
        tuition=tuition,
        gym_fee=gym_fee,
        allowed_absence=allowed_absence,
        travel_declared=travel_declared,
        start_date=start_date or clock.today(),
        weekdays=schedule.format_weekdays(schedule.parse_weekdays(weekdays)) or None,
        class_time=(class_time or "").strip() or None,
        class_times=schedule.format_day_times(schedule.parse_day_times(class_times)) or None,
        note=note,
    )
    db.add(course)
    db.commit() if commit else db.flush()
    return get(db, course.id)


def create_term(
    db: Session, client_id: int, start_date: date, end_date: date,
    tuition: int = 0, note: str | None = None, commit: bool = True,
) -> Course:
    """A remote student's course: a span of days with a fee, and no sessions.

    Without `commit` it is only flushed, for a caller that must store more together with it."""
    persons_service.get(db, client_id)
    _check_term(start_date, end_date)
    if tuition < 0:
        raise ValidationError("مبلغ نمی‌تواند منفی باشد")
    capacity.check_room(db, client_id)
    course = Course(
        client_id=client_id, class_type_id=classes_service.remote_type(db).id,
        sessions_total=0, tuition=tuition, start_date=start_date, end_date=end_date,
        note=(note or "").strip()[:500] or None,
    )
    db.add(course)
    db.commit() if commit else db.flush()
    return get(db, course.id)


def _check_term(start_date: date, end_date: date) -> None:
    if end_date <= start_date:
        raise ValidationError("تاریخ پایان باید بعد از شروع باشد")
    if end_date - start_date > timedelta(days=MAX_TERM_DAYS):
        raise ValidationError("دوره حداکثر دو سال است؛ تاریخ پایان را بررسی کن")


def set_end_date(db: Session, course_id: int, end_date: date) -> Course:
    """Move a term's last day; a finished term given more days runs again."""
    course = get(db, course_id)
    if not course.is_term:
        raise ValidationError("این دوره جلسه‌ای است و تاریخ پایان ندارد")
    _check_term(course.start_date, end_date)
    reopens = end_date >= clock.today() and course.status == CourseStatus.FINISHED
    if reopens:
        capacity.check_room(db, course.client_id)
    course.end_date = end_date
    if reopens:
        course.status = CourseStatus.ACTIVE
    db.commit()
    db.refresh(course)
    return course


def days_left(course: Course) -> int | None:
    """Days until a term's last day, negative once it has passed; None for sessions."""
    return (course.end_date - clock.today()).days if course.end_date else None


def finish_ended_terms(db: Session) -> int:
    """Close the terms whose last day has passed."""
    done = db.execute(
        sa_update(Course)
        .where(Course.status == CourseStatus.ACTIVE, Course.end_date < clock.today())
        .values(status=CourseStatus.FINISHED)
    )
    db.commit()
    return done.rowcount


def set_weekdays(db: Session, course_id: int, weekdays: str | None) -> Course:
    """Change the weekly training pattern (reshapes the derived grid only)."""
    course = get(db, course_id)
    course.weekdays = schedule.format_weekdays(schedule.parse_weekdays(weekdays)) or None
    db.commit()
    db.refresh(course)
    return course


def set_class_times(db: Session, course_id: int, class_times: str | None) -> Course:
    """Change the per-day class times (display only; doesn't touch the grid)."""
    course = get(db, course_id)
    course.class_times = schedule.format_day_times(schedule.parse_day_times(class_times)) or None
    db.commit()
    db.refresh(course)
    return course


def set_fees(
    db: Session,
    course_id: int,
    tuition: int | None = None,
    gym_fee: int | None = None,
) -> Course:
    """Adjust this course's locked-in tuition and/or gym fee."""
    course = get(db, course_id)
    if tuition is not None:
        if tuition < 0:
            raise ValidationError("مبلغ نمی‌تواند منفی باشد")
        course.tuition = tuition
    if gym_fee is not None:
        if gym_fee < 0:
            raise ValidationError("مبلغ نمی‌تواند منفی باشد")
        course.gym_fee = gym_fee
    db.commit()
    db.refresh(course)
    return course


def next_fees(course: Course) -> tuple[int, int]:
    """Tuition and gym fee of the period after this one: the agreed ones, or the same again."""
    if course.next_tuition is None:
        return course.tuition or 0, course.gym_fee or 0
    return course.next_tuition, course.next_gym_fee or 0


def set_next_fees(db: Session, course_id: int, tuition: int | None, gym_fee: int = 0) -> Course:
    """The next period's price; None takes it back. This period's own fees stay as agreed."""
    if (tuition or 0) < 0 or gym_fee < 0:
        raise ValidationError("مبلغ نمی‌تواند منفی باشد")
    course = get(db, course_id)
    course.next_tuition = tuition
    course.next_gym_fee = None if tuition is None else gym_fee
    db.commit()
    db.refresh(course)
    return course


def set_allowed_absence(db: Session, course_id: int, allowed_absence: int) -> Course:
    """Change the course's excused-absence ceiling (0 = no limit).

    History is never rewritten: excused absences already recorded stay as they
    are even when the new ceiling is below them — it only gates future ones.
    """
    if allowed_absence < 0:
        raise ValidationError("تعداد غیبت مجاز نمی‌تواند منفی باشد")
    course = get(db, course_id)
    course.allowed_absence = allowed_absence
    db.commit()
    db.refresh(course)
    return course


def set_status(db: Session, course_id: int, status: CourseStatus) -> Course:
    course = get(db, course_id)
    if status == CourseStatus.ACTIVE and course.is_term and course.end_date < clock.today():
        raise ValidationError("مهلت این دوره گذشته؛ تاریخ پایانش را جلو ببر یا تمدیدش کن")
    if status == CourseStatus.ACTIVE and course.status != CourseStatus.ACTIVE:
        capacity.check_room(db, course.client_id)
    course.status = status
    db.commit()
    db.refresh(course)
    return course


def delete(db: Session, course_id: int) -> int:
    """Delete a course and its session history.

    Attendance events (course-scoped) are removed; payments are kept as
    person-level records (their course link is cleared) so money history is
    never lost. Returns the owning client's id.
    """
    course = get(db, course_id)
    client_id = course.client_id
    db.execute(sa_delete(AttendanceEvent).where(AttendanceEvent.course_id == course_id))
    for kept in (Payment, PaymentReceipt, CourseExit):
        db.execute(sa_update(kept).where(kept.course_id == course_id).values(course_id=None))
    db.delete(course)
    db.commit()
    return client_id


def finish_if_exhausted(db: Session, course_id: int) -> Course:
    """Auto-finish an active course once all paid sessions are consumed."""
    course = get(db, course_id)
    if course.status == CourseStatus.ACTIVE and remaining_sessions(db, course) == 0:
        course.status = CourseStatus.FINISHED
        db.commit()
        db.refresh(course)
    return course


def newer(db: Session, course: Course) -> Course | None:
    """The course of the same class opened after this one: this one has been renewed already."""
    return db.scalar(
        select(Course).where(
            Course.client_id == course.client_id, Course.id > course.id,
            Course.class_type_id == course.class_type_id,
        ).order_by(Course.id.desc()).limit(1)
    )


def renew(
    db: Session,
    course_id: int,
    sessions_total: int,
    tuition: int = 0,
    gym_fee: int = 0,
    allowed_absence: int | None = None,
    start_date: date | None = None,
    weekdays: str | None = None,
    class_time: str | None = None,
    class_times: str | None = None,
    carry_credit: bool = True,
    note: str | None = None,
    commit: bool = True,
) -> Course:
    """Create a NEW course for the same client, carrying eligible unused sessions.

    The previous course is finished (never reset/overwritten); its remaining
    paid sessions roll into the new course as carried credit when `carry_credit`.
    Without `commit` everything is only flushed, for a caller that stores more with it.
    """
    get(db, course_id)
    old = db.scalar(  # locked, so that of two taps the second sees what the first one did
        select(Course).where(Course.id == course_id).with_for_update(of=Course)
        .execution_options(populate_existing=True)
    )
    if old.status == CourseStatus.FINISHED and newer(db, old) is not None:
        raise ConflictError("این دوره قبلاً تمدید شده است")
    if old.is_term:
        return _renew_term(db, old, tuition, start_date, commit)
    carried = remaining_sessions(db, old) if carry_credit else 0
    if allowed_absence is None:
        allowed_absence = old.allowed_absence
    new_course = create(
        db,
        client_id=old.client_id,
        class_type_id=old.class_type_id,
        sessions_total=sessions_total,
        tuition=tuition,
        gym_fee=gym_fee,
        allowed_absence=allowed_absence,
        start_date=start_date,
        weekdays=weekdays if weekdays is not None else old.weekdays,
        class_time=class_time if class_time is not None else old.class_time,
        class_times=class_times if class_times is not None else old.class_times,
        note=note,
        _carried_credit=carried,
        commit=commit,
    )
    # Coach-cancelled sessions come back as time (carried above) AND as money:
    # one session's cost each is credited onto the new course.
    credit = coach_cancel_credit(db, old)
    if credit > 0:
        from app.services import payments as payments_service

        payments_service.record(
            db,
            person_id=old.client_id,
            amount=credit,
            kind=PaymentKind.OTHER,
            paid_at=clock.today(),
            course_id=new_course.id,
            note="اعتبار جلسات لغوشدهٔ مربی از دورهٔ قبل",
            notify=False,
            commit=commit,
        )
    old.status = CourseStatus.FINISHED
    db.commit() if commit else db.flush()
    return new_course


def _renew_term(
    db: Session, old: Course, tuition: int, start_date: date | None, commit: bool
) -> Course:
    """The same number of days again, from the day after the old term if it still runs."""
    start = max(start_date or clock.today(), old.end_date + timedelta(days=1))
    if old.status == CourseStatus.FINISHED:  # closed early or long over: from the day asked for
        start = start_date or clock.today()
    new = create_term(
        db, old.client_id, start, start + (old.end_date - old.start_date), tuition, old.note,
        commit=commit,
    )
    old.status = CourseStatus.FINISHED
    db.commit() if commit else db.flush()
    return new
