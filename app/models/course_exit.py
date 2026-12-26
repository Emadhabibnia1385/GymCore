"""Why a student stopped — APPEND-ONLY, like the notes on their timeline.

One row is one answer: from the student (asking to cancel a running course, or saying why they
did not renew) or from the coach (closing a course early). Nobody's answer is rewritten; a
later one is a new row, and the analysis (services/exits.py) prefers the student's own word.

A student's cancellation request changes neither the course nor any money: the coach decides,
and `stayed_at` marks a request that ended with the student staying.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, func
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.course import Course
from app.models.person import Person


class ExitReason(str, enum.Enum):
    PRICE = "PRICE"
    TIME = "TIME"
    RESULTS = "RESULTS"
    COACHING = "COACHING"
    MOTIVATION = "MOTIVATION"
    HEALTH = "HEALTH"
    MOVED = "MOVED"
    OTHER_COACH = "OTHER_COACH"
    GOAL_DONE = "GOAL_DONE"
    OTHER = "OTHER"


class ExitKind(str, enum.Enum):
    CANCEL = "CANCEL"  # asked to stop a course that was still running
    NOT_RENEWED = "NOT_RENEWED"  # the course ended and there was no next one


class ExitSource(str, enum.Enum):
    STUDENT = "STUDENT"
    COACH = "COACH"


class CourseExit(Base):
    __tablename__ = "course_exits"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    course_id: Mapped[int | None] = mapped_column(
        ForeignKey("courses.id", ondelete="SET NULL"), index=True
    )
    # VARCHAR rather than native enums, so a later value needs no Postgres ALTER TYPE.
    kind: Mapped[ExitKind] = mapped_column(Enum(ExitKind, native_enum=False, length=20))
    reason: Mapped[ExitReason] = mapped_column(Enum(ExitReason, native_enum=False, length=20))
    source: Mapped[ExitSource] = mapped_column(Enum(ExitSource, native_enum=False, length=20))
    note: Mapped[str | None] = mapped_column(String(500))
    # The coach talked to them and they went on with the course.
    stayed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("course_exits", cascade="all, delete-orphan")
    )
    course: Mapped[Course | None] = relationship()
