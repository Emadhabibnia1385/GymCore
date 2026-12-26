"""A student's monthly report, the measurable goals the coach set, and written analyses.

The figures themselves stay in `BodyMeasurement`; how far a goal has come is always worked
out from them (services/progress.py) and never stored.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, SmallInteger, String, Text, func
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.body import BodyMeasurement
from app.models.person import Person


class CheckIn(Base):
    """What a student reported on one day, beside what they measured. Scores are 1 to 5."""

    __tablename__ = "check_ins"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    measurement_id: Mapped[int | None] = mapped_column(
        ForeignKey("body_measurements.id", ondelete="SET NULL"), index=True
    )
    day: Mapped[date] = mapped_column(Date, index=True)
    training: Mapped[int | None] = mapped_column(SmallInteger)  # how much of the plan was done
    nutrition: Mapped[int | None] = mapped_column(SmallInteger)
    sleep: Mapped[int | None] = mapped_column(SmallInteger)
    energy: Mapped[int | None] = mapped_column(SmallInteger)
    calm: Mapped[int | None] = mapped_column(SmallInteger)  # 5 is calm, 1 is very stressed
    win: Mapped[str | None] = mapped_column(String(500))
    obstacle: Mapped[str | None] = mapped_column(String(500))
    pain: Mapped[str | None] = mapped_column(String(500))
    question: Mapped[str | None] = mapped_column(String(1000))
    reply: Mapped[str | None] = mapped_column(Text)  # the coach's answer
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("check_ins", cascade="all, delete-orphan")
    )
    # The backref lets go of the report when the coach deletes the measurement.
    measurement: Mapped[BodyMeasurement | None] = relationship(
        backref=backref("check_in", uselist=False)
    )


class ProgressGoal(Base):
    """One measure to bring from a starting value to a target by a day."""

    __tablename__ = "progress_goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    metric: Mapped[str] = mapped_column(String(20))  # one of services/body.SIZES
    start_value: Mapped[float] = mapped_column(Float)
    target_value: Mapped[float] = mapped_column(Float)
    start_on: Mapped[date] = mapped_column(Date)
    due_on: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("progress_goals", cascade="all, delete-orphan")
    )


class ProgressAnalysis(Base):
    """What the AI wrote about a student. The student sees their part once the coach sends it."""

    __tablename__ = "progress_analyses"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    coach_text: Mapped[str] = mapped_column(Text)
    student_text: Mapped[str] = mapped_column(Text)
    shared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("progress_analyses", cascade="all, delete-orphan")
    )
