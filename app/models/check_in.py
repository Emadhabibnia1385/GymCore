"""The weekly check-in: how a student's week went, in their own words, and the coach's answer.

One row for a student and a Jalali week. The weight written in it is also a body measurement,
so the student's chart and the coach's comparison never miss it.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.body import BodyMeasurement
from app.models.person import Person


class WeeklyCheckIn(Base):
    __tablename__ = "weekly_check_ins"
    __table_args__ = (UniqueConstraint("person_id", "week", name="uq_weekly_check_in_week"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    week: Mapped[date] = mapped_column(Date, index=True)  # its شنبه
    # 1 (bad) to 5 (good); for stress, 5 is a lot of it.
    training: Mapped[int] = mapped_column()
    food: Mapped[int] = mapped_column()
    sleep: Mapped[int] = mapped_column()
    energy: Mapped[int] = mapped_column()
    stress: Mapped[int] = mapped_column()
    weight: Mapped[float | None] = mapped_column(Float)
    measurement_id: Mapped[int | None] = mapped_column(
        ForeignKey("body_measurements.id", ondelete="SET NULL")
    )
    note: Mapped[str | None] = mapped_column(Text)
    reply: Mapped[str | None] = mapped_column(Text)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replied_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("weekly_check_ins", cascade="all, delete-orphan")
    )
    # Deleting the measurement only clears the link.
    measurement: Mapped[BodyMeasurement | None] = relationship(backref=backref("weekly_check_ins"))
