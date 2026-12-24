"""Workouts — training programs the coach builds in the panel, exercise by exercise.

- An **Exercise** is one movement of the coach's bank, with an optional picture.
- A **Workout** is one student's program for a day: ordered `WorkoutItem`s in four
  sections (warm-up, main, core, cardio), each with its `WorkoutSet`s.

A workout is a draft until it is sent. Sending creates a `PlanAssignment` that points
back here, so a built program lives in the same list, history and bot screens as an
uploaded one. What the student sees is LIVE: an edit after sending reaches them.

Figures are text on purpose: a coach writes «12-10-8», «تا ناتوانی» or «60%».
"""

from __future__ import annotations

import enum
import secrets
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.person import Person
from app.models.plan_assignment import PlanAssignment


class WorkoutSection(str, enum.Enum):
    WARMUP = "WARMUP"
    MAIN = "MAIN"
    CORE = "CORE"
    CARDIO = "CARDIO"


class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True, index=True)
    # The picture's version (services/exercises.py); 0 means none.
    image_version: Mapped[int] = mapped_column(default=0, server_default="0")
    moving: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Versions of the coach's own start and peak pictures; 0: cut from the moving one.
    own_start: Mapped[int] = mapped_column(default=0, server_default="0")
    own_peak: Mapped[int] = mapped_column(default=0, server_default="0")
    # Codes of services/exercises.py, one space between: «CHEST TRICEPS», «BARBELL».
    muscles: Mapped[str] = mapped_column(String(150), default="", server_default="")
    equipment: Mapped[str] = mapped_column(String(150), default="", server_default="")
    # An exercise a workout uses is switched off, never deleted.
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Workout(Base):
    __tablename__ = "workouts"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    # Set once sent; NULL is a draft only the coach sees.
    assignment_id: Mapped[int | None] = mapped_column(
        ForeignKey("plan_assignments.id", ondelete="SET NULL"), unique=True, index=True
    )
    # The program's private link, printed on its PDF: whoever has the paper can open it.
    share_code: Mapped[str | None] = mapped_column(
        String(32), unique=True, index=True, default=lambda: secrets.token_urlsafe(12)
    )
    title: Mapped[str] = mapped_column(String(150))
    program_date: Mapped[date] = mapped_column(Date, index=True)
    rest_between: Mapped[str | None] = mapped_column(String(60))
    note: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("workouts", cascade="all, delete-orphan")
    )
    assignment: Mapped[PlanAssignment | None] = relationship(
        backref=backref("workout", uselist=False)
    )
    items: Mapped[list["WorkoutItem"]] = relationship(
        back_populates="workout",
        cascade="all, delete-orphan",
        order_by="WorkoutItem.sort_order, WorkoutItem.id",
    )


class WorkoutItem(Base):
    __tablename__ = "workout_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    workout_id: Mapped[int] = mapped_column(
        ForeignKey("workouts.id", ondelete="CASCADE"), index=True
    )
    section: Mapped[WorkoutSection] = mapped_column(
        Enum(WorkoutSection, native_enum=False, length=20)
    )
    sort_order: Mapped[int] = mapped_column(default=0)
    exercise_id: Mapped[int | None] = mapped_column(ForeignKey("exercises.id"), index=True)
    # The second movement of a superset.
    pair_id: Mapped[int | None] = mapped_column(ForeignKey("exercises.id"), index=True)
    # A cardio line may be plain words («دوچرخه») instead of an exercise.
    name: Mapped[str | None] = mapped_column(String(150))
    amount: Mapped[str | None] = mapped_column(String(60))  # minutes (warm-up, cardio)
    pair_amount: Mapped[str | None] = mapped_column(String(60))
    speed: Mapped[str | None] = mapped_column(String(60))
    one_rm: Mapped[str | None] = mapped_column(String(60))
    note: Mapped[str | None] = mapped_column(Text)

    workout: Mapped[Workout] = relationship(back_populates="items")
    exercise: Mapped[Exercise | None] = relationship(foreign_keys=[exercise_id])
    pair: Mapped[Exercise | None] = relationship(foreign_keys=[pair_id])
    sets: Mapped[list["WorkoutSet"]] = relationship(
        cascade="all, delete-orphan", order_by="WorkoutSet.sort_order, WorkoutSet.id"
    )
    checks: Mapped[list["WorkoutCheck"]] = relationship(cascade="all, delete-orphan")


class WorkoutSet(Base):
    """One line of figures: «3 sets of 12 at 40 kg»."""

    __tablename__ = "workout_sets"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("workout_items.id", ondelete="CASCADE"), index=True
    )
    sort_order: Mapped[int] = mapped_column(default=0)
    intensity: Mapped[str | None] = mapped_column(String(60))
    sets: Mapped[str | None] = mapped_column(String(60))
    reps: Mapped[str | None] = mapped_column(String(60))
    weight: Mapped[str | None] = mapped_column(String(60))
    tempo: Mapped[str | None] = mapped_column(String(60))
    rest: Mapped[str | None] = mapped_column(String(60))


class WorkoutCheck(Base):
    """The student ticked this exercise as done on this day."""

    __tablename__ = "workout_checks"
    __table_args__ = (UniqueConstraint("item_id", "day", name="uq_workout_check_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("workout_items.id", ondelete="CASCADE"), index=True
    )
    day: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ExerciseRecord(Base):
    """What a student lifted in one exercise: a weight for a number of repetitions.

    The newest one gives the 1RM a program's percentages are turned into kilos with
    (services/records.py). Written by the coach, or by the student in the panel.
    """

    __tablename__ = "exercise_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id"), index=True)
    weight: Mapped[float] = mapped_column(Float)  # kg
    reps: Mapped[int] = mapped_column()
    recorded_on: Mapped[date] = mapped_column(Date)
    by_student: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("exercise_records", cascade="all, delete-orphan")
    )
    exercise: Mapped[Exercise] = relationship()
