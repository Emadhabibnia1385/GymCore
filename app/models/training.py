"""A workout as it was really done: one visit to the gym, and every set of it.

A program says «3 sets of 12»; a `TrainingSet` says what was lifted. The names are copied onto the
rows, so the history still reads right after the coach edits or deletes the program.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    String,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.person import Person
from app.models.workout import Exercise, Workout, WorkoutItem


class TrainingSession(Base):
    __tablename__ = "training_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    workout_id: Mapped[int | None] = mapped_column(
        ForeignKey("workouts.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(150))
    # The day it counts for, on the gym's own clock.
    day: Mapped[date] = mapped_column(Date, index=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    effort: Mapped[int | None] = mapped_column()  # how hard it felt, 1 to 10
    note: Mapped[str | None] = mapped_column(String(500))

    person: Mapped[Person] = relationship(
        backref=backref("training_sessions", cascade="all, delete-orphan")
    )
    workout: Mapped[Workout | None] = relationship(backref=backref("trainings"))
    sets: Mapped[list["TrainingSet"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="TrainingSet.id"
    )


class TrainingSet(Base):
    """One set of one movement. Sending the same set again corrects it."""

    __tablename__ = "training_sets"
    __table_args__ = (
        UniqueConstraint("session_id", "item_id", "exercise_id", "set_no", name="uq_training_set"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="CASCADE"), index=True
    )
    item_id: Mapped[int | None] = mapped_column(
        ForeignKey("workout_items.id", ondelete="SET NULL"), index=True
    )
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id"), index=True)
    name: Mapped[str] = mapped_column(String(150))
    set_no: Mapped[int] = mapped_column()
    weight: Mapped[float | None] = mapped_column(Float)  # kg; NULL is body weight
    reps: Mapped[int] = mapped_column()
    # Heavier than anything this athlete had logged for this exercise.
    is_record: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    logged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    session: Mapped[TrainingSession] = relationship(back_populates="sets")
    item: Mapped[WorkoutItem | None] = relationship(backref=backref("training_sets"))
    exercise: Mapped[Exercise] = relationship()
