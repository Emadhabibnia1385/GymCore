"""A student's body: the profile a program is written from, and measurements over time.

Body photos are the most private thing GymCore holds: they are files under the upload
dir, served only to the coach and to the student they belong to.
"""

from __future__ import annotations

import enum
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
)
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.person import Person


class Gender(str, enum.Enum):
    MALE = "MALE"
    FEMALE = "FEMALE"


class BodyProfile(Base):
    """One row per student; absent until the coach fills it in."""

    __tablename__ = "body_profiles"

    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), primary_key=True, autoincrement=False
    )
    gender: Mapped[Gender | None] = mapped_column(Enum(Gender, native_enum=False, length=10))
    birth_date: Mapped[date | None] = mapped_column(Date)
    height_cm: Mapped[float | None] = mapped_column(Float)
    job: Mapped[str | None] = mapped_column(String(150))
    goal: Mapped[str | None] = mapped_column(String(300))
    injuries: Mapped[str | None] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text)

    person: Mapped[Person] = relationship(
        backref=backref("body_profile", uselist=False, cascade="all, delete-orphan")
    )


class BodyMeasurement(Base):
    """What was measured on one day. Weight in kg, body fat in percent, the rest in cm;
    NULL is not measured."""

    __tablename__ = "body_measurements"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    measured_on: Mapped[date] = mapped_column(Date, index=True)
    weight: Mapped[float | None] = mapped_column(Float)
    chest: Mapped[float | None] = mapped_column(Float)
    waist: Mapped[float | None] = mapped_column(Float)
    abdomen: Mapped[float | None] = mapped_column(Float)
    hip: Mapped[float | None] = mapped_column(Float)
    thigh: Mapped[float | None] = mapped_column(Float)
    calf: Mapped[float | None] = mapped_column(Float)
    biceps: Mapped[float | None] = mapped_column(Float)
    wrist: Mapped[float | None] = mapped_column(Float)
    neck: Mapped[float | None] = mapped_column(Float)
    shoulder: Mapped[float | None] = mapped_column(Float)
    forearm: Mapped[float | None] = mapped_column(Float)
    body_fat: Mapped[float | None] = mapped_column(Float)  # from a device; never an estimate
    by_student: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("body_measurements", cascade="all, delete-orphan")
    )
    photos: Mapped[list["BodyPhoto"]] = relationship(
        cascade="all, delete-orphan", order_by="BodyPhoto.slot"
    )


class BodyPhoto(Base):
    __tablename__ = "body_photos"
    __table_args__ = (UniqueConstraint("measurement_id", "slot", name="uq_body_photo_slot"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    measurement_id: Mapped[int] = mapped_column(
        ForeignKey("body_measurements.id", ondelete="CASCADE"), index=True
    )
    slot: Mapped[int] = mapped_column()  # 1, 2 or 3
    file: Mapped[str] = mapped_column(String(80))  # a random name under <upload_dir>/body
