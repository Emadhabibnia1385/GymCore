"""One try at paying through a bank gateway, from leaving for the bank until the money is booked.

It is not money itself: a `Payment` is, and it is written once, when the gateway has confirmed
this row. The steps are kept apart so that a crash between them loses nothing: STARTED, then
VERIFIED (the bank says it was paid), then PAID (it is on the student's account).
"""

from __future__ import annotations

import enum
import secrets
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, String, func
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.course import Course
from app.models.payment import Payment
from app.models.person import Person
from app.models.site_registration import SiteRegistration


class OnlineFor(str, enum.Enum):
    COURSE = "COURSE"  # what is owed on a course
    NEXT = "NEXT"  # the period after it
    ORDER = "ORDER"  # a course for sale


class OnlineStatus(str, enum.Enum):
    STARTED = "STARTED"
    VERIFIED = "VERIFIED"
    PAID = "PAID"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"  # the gateway gave no clear answer for a day


class OnlinePayment(Base):
    __tablename__ = "online_payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    purpose: Mapped[OnlineFor] = mapped_column(Enum(OnlineFor, native_enum=False, length=10))
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id", ondelete="SET NULL"))
    order_id: Mapped[int | None] = mapped_column(
        ForeignKey("site_registrations.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(300))
    amount: Mapped[int] = mapped_column(BigInteger)  # Toman, worked out here
    gateway: Mapped[str] = mapped_column(String(20))
    authority: Mapped[str | None] = mapped_column(String(100), index=True)
    # The return address carries this, not the id: nobody can walk through payments.
    token: Mapped[str] = mapped_column(
        String(64), unique=True, default=lambda: secrets.token_urlsafe(24)
    )
    status: Mapped[OnlineStatus] = mapped_column(
        Enum(OnlineStatus, native_enum=False, length=12), default=OnlineStatus.STARTED, index=True
    )
    reference: Mapped[str | None] = mapped_column(String(64))
    card: Mapped[str | None] = mapped_column(String(32))  # masked
    # What the coach has to look at, when the money could not go where it was meant.
    warning: Mapped[str | None] = mapped_column(String(300))
    payment_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    person: Mapped[Person] = relationship(
        backref=backref("online_payments", cascade="all, delete-orphan")
    )
    course: Mapped[Course | None] = relationship()
    order: Mapped[SiteRegistration | None] = relationship()
    payment: Mapped[Payment | None] = relationship()
