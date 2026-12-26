"""Daily habits, and challenges scored from what is already recorded.

A challenge stores no points: the score is read from the training, the steps or the habits of its
days whenever it is shown, so it cannot disagree with them. Food, sleep and energy are not habits
here; the weekly and the monthly report ask for those.
"""

from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    String,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.person import Person


class HabitKind(str, enum.Enum):
    WATER = "WATER"
    STEPS = "STEPS"
    STRETCH = "STRETCH"
    WALK = "WALK"
    CUSTOM = "CUSTOM"


class ChallengeMetric(str, enum.Enum):
    TRAINING_DAYS = "TRAINING_DAYS"
    STEPS = "STEPS"
    HABIT_DAYS = "HABIT_DAYS"


class Habit(Base):
    __tablename__ = "habits"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[HabitKind] = mapped_column(Enum(HabitKind, native_enum=False, length=10))
    title: Mapped[str] = mapped_column(String(80))
    unit: Mapped[str | None] = mapped_column(String(20))
    target: Mapped[int] = mapped_column()  # 1 for a plain yes or no
    by_coach: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Put away, never deleted: its past days still count.
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    started_on: Mapped[date] = mapped_column(Date)
    ended_on: Mapped[date | None] = mapped_column(Date)

    person: Mapped[Person] = relationship(
        backref=backref("habits", cascade="all, delete-orphan")
    )
    logs: Mapped[list["HabitLog"]] = relationship(
        back_populates="habit", cascade="all, delete-orphan"
    )


class HabitLog(Base):
    __tablename__ = "habit_logs"
    __table_args__ = (UniqueConstraint("habit_id", "day", name="uq_habit_log_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    habit_id: Mapped[int] = mapped_column(ForeignKey("habits.id", ondelete="CASCADE"), index=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    amount: Mapped[int] = mapped_column()

    habit: Mapped[Habit] = relationship(back_populates="logs")


class Challenge(Base):
    __tablename__ = "challenges"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(String(500))
    metric: Mapped[ChallengeMetric] = mapped_column(
        Enum(ChallengeMetric, native_enum=False, length=20)
    )
    goal: Mapped[int | None] = mapped_column()  # reaching it finishes the challenge for a member
    starts_on: Mapped[date] = mapped_column(Date, index=True)
    ends_on: Mapped[date] = mapped_column(Date, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    members: Mapped[list["ChallengeMember"]] = relationship(
        back_populates="challenge", cascade="all, delete-orphan"
    )


class ChallengeMember(Base):
    """An athlete who chose to take part, and so to be named in the table."""

    __tablename__ = "challenge_members"
    __table_args__ = (UniqueConstraint("challenge_id", "person_id", name="uq_challenge_member"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    challenge_id: Mapped[int] = mapped_column(
        ForeignKey("challenges.id", ondelete="CASCADE"), index=True
    )
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    challenge: Mapped[Challenge] = relationship(back_populates="members")
    person: Mapped[Person] = relationship(
        backref=backref("challenge_members", cascade="all, delete-orphan")
    )
