"""What athletes let the coach show on the public page: a review, and a before-and-after.

Nothing here is public by itself. A review is the athlete's own words, which the coach may show
or hide but never edit. A sample is a frozen copy the athlete saw and agreed to exactly as it is;
any change is a new sample and a new yes. Either is gone, files too, once the athlete says so.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, String, Text, false, func
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.person import Person


class PageReview(Base):
    __tablename__ = "page_reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), unique=True
    )
    name: Mapped[str] = mapped_column(String(80))  # what the athlete wants to be called there
    text: Mapped[str] = mapped_column(Text)
    shown: Mapped[bool] = mapped_column(default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("page_review", uselist=False, cascade="all, delete-orphan")
    )


class SampleStatus(str, enum.Enum):
    ASKED = "ASKED"
    APPROVED = "APPROVED"


class PageSample(Base):
    __tablename__ = "page_samples"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str | None] = mapped_column(String(80))  # chosen with the yes
    caption: Mapped[str] = mapped_column(String(300))
    days: Mapped[int] = mapped_column()  # between the two
    weight_before: Mapped[float | None] = mapped_column(Float)
    weight_after: Mapped[float | None] = mapped_column(Float)
    # Random names under <upload_dir>/page: copies, so the athlete's own photos stay private.
    before_file: Mapped[str | None] = mapped_column(String(80))
    after_file: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[SampleStatus] = mapped_column(
        Enum(SampleStatus, native_enum=False, length=10), default=SampleStatus.ASKED
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    person: Mapped[Person] = relationship(
        backref=backref("page_samples", cascade="all, delete-orphan")
    )
