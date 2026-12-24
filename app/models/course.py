"""A course: one client enrolled in one class type for N paid sessions.

IMPORTANT business rule: remaining sessions are NEVER stored — they are always
computed from the append-only attendance history
(see services/courses.py::remaining_sessions).

A remote (غیرحضوری) student has no sessions to count: their course is a TERM, from
`start_date` to `end_date`, with `sessions_total` 0. It has fees and payments like any
other, no grid, no attendance, and it finishes by itself once `end_date` has passed.

Per-person financial and attendance terms (tuition, gym fee, allowed absence)
are LOCKED on the course so that later changes to catalog defaults never
rewrite historical agreements.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, Enum, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.class_type import ClassType
from app.models.enums import CourseStatus
from app.models.person import Person


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("persons.id"), index=True)
    class_type_id: Mapped[int] = mapped_column(ForeignKey("class_types.id"), index=True)
    sessions_total: Mapped[int] = mapped_column()
    # Amounts are stored in Toman as integers (no floating point for money).
    tuition: Mapped[int] = mapped_column(BigInteger, default=0)
    gym_fee: Mapped[int] = mapped_column(BigInteger, default=0)
    # The price agreed for the period after this one; NULL until the coach sets it.
    next_tuition: Mapped[int | None] = mapped_column(BigInteger)
    next_gym_fee: Mapped[int | None] = mapped_column(BigInteger)
    # Number of excused (allowed) absences included in this course's terms.
    allowed_absence: Mapped[int] = mapped_column(default=0)
    # Client declared upcoming travel/leave (affects coach planning, not billing).
    travel_declared: Mapped[bool] = mapped_column(default=False)
    start_date: Mapped[date] = mapped_column(Date)
    # The last day of a term; NULL for a course of sessions.
    end_date: Mapped[date | None] = mapped_column(Date)
    # Weekly training pattern as Persian weekday indexes, e.g. "0,2,4" =
    # شنبه/دوشنبه/چهارشنبه. Drives the derived session grid (services/schedule.py);
    # empty falls back to the start date's weekday.
    weekdays: Mapped[str | None] = mapped_column(String(20))
    # Class time as a free-text label, e.g. "18:30" or "۱۸ تا ۲۰". Kept as a
    # fallback for courses created before per-day times existed.
    class_time: Mapped[str | None] = mapped_column(String(30))
    # Per-day class times keyed by Persian weekday index, e.g.
    # "0@20:00,2@18:30" = شنبه ۲۰:۰۰، دوشنبه ۱۸:۳۰. Only days with a time appear.
    class_times: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[CourseStatus] = mapped_column(
        Enum(CourseStatus), default=CourseStatus.ACTIVE, index=True
    )
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    client: Mapped[Person] = relationship(
        back_populates="courses", foreign_keys=[client_id]
    )
    class_type: Mapped[ClassType] = relationship()
    attendance_events: Mapped[list["AttendanceEvent"]] = relationship(  # noqa: F821
        back_populates="course", order_by="AttendanceEvent.session_date"
    )

    @property
    def is_term(self) -> bool:
        return self.end_date is not None
