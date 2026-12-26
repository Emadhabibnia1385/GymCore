"""Group classes with a capacity: athletes book a place, wait for one, and check in at the door.

Apart from a `Course`: booking a group class takes no session from it. Whoever is in the queue is
ordered by when they joined it (`queued_at`), so a place that frees goes to the longest waiting.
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
)
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.person import Person


class BookingStatus(str, enum.Enum):
    BOOKED = "BOOKED"
    WAITING = "WAITING"
    CANCELLED = "CANCELLED"


class GroupClass(Base):
    """One class on one day."""

    __tablename__ = "group_classes"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(80))
    place: Mapped[str | None] = mapped_column(String(80))
    note: Mapped[str | None] = mapped_column(String(500))
    day: Mapped[date] = mapped_column(Date, index=True)
    start: Mapped[str] = mapped_column(String(5))  # «18:30», on the gym's own clock
    minutes: Mapped[int] = mapped_column()
    capacity: Mapped[int] = mapped_column()
    # An athlete may give the place back until this many hours before it starts.
    cancel_hours: Mapped[int] = mapped_column(default=3, server_default="3")
    cancelled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Written before the places are counted, so two people cannot take the last one.
    turn: Mapped[int] = mapped_column(default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    bookings: Mapped[list["ClassBooking"]] = relationship(
        back_populates="group_class", cascade="all, delete-orphan"
    )


class ClassBooking(Base):
    __tablename__ = "class_bookings"
    __table_args__ = (UniqueConstraint("class_id", "person_id", name="uq_class_booking"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    class_id: Mapped[int] = mapped_column(
        ForeignKey("group_classes.id", ondelete="CASCADE"), index=True
    )
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[BookingStatus] = mapped_column(
        Enum(BookingStatus, native_enum=False, length=10)
    )
    queued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    group_class: Mapped[GroupClass] = relationship(back_populates="bookings")
    person: Mapped[Person] = relationship(
        backref=backref("class_bookings", cascade="all, delete-orphan")
    )
