"""Selling: discount codes (a campaign's, a student's invite, a reward) and campaigns.

- A **DiscountCode** takes a percent or an amount off an order made in the panel. With
  `referrer_id` it is that student's invite code, and its percent is the setting of the day.
  With `person_id` only that student can use it: a reward for bringing somebody.
- A **Campaign** is one message to a group of students. Who got it is in the notification
  ledger (`camp:<id>:<person>`), so nothing about delivery is kept twice.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, String, Text, false, func, true
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.catalog import Product
from app.models.person import Person


class DiscountCode(Base):
    __tablename__ = "discount_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)  # upper case
    title: Mapped[str | None] = mapped_column(String(150))
    # One of the two; both NULL on an invite code.
    percent: Mapped[int | None] = mapped_column()
    amount: Mapped[int | None] = mapped_column(BigInteger)  # Toman
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL")
    )
    expires_on: Mapped[date | None] = mapped_column(Date)  # its last day
    max_uses: Mapped[int | None] = mapped_column()
    # Only somebody who has bought nothing yet.
    new_only: Mapped[bool] = mapped_column(default=False, server_default=false())
    active: Mapped[bool] = mapped_column(default=True, server_default=true())
    referrer_id: Mapped[int | None] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    person_id: Mapped[int | None] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    # The `source_key` of the order a reward was given for: one reward for each order.
    reward_for: Mapped[str | None] = mapped_column(String(200), unique=True)
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    product: Mapped[Product | None] = relationship()
    referrer: Mapped[Person | None] = relationship(
        foreign_keys=[referrer_id], backref=backref("invite_codes", cascade="all, delete-orphan")
    )
    person: Mapped[Person | None] = relationship(
        foreign_keys=[person_id], backref=backref("own_codes", cascade="all, delete-orphan")
    )


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(150))
    audience: Mapped[str] = mapped_column(String(30))  # a key of services/campaigns.py
    text: Mapped[str] = mapped_column(Text)  # as written, with its {نام} and {کد}
    code_id: Mapped[int | None] = mapped_column(
        ForeignKey("discount_codes.id", ondelete="SET NULL")
    )
    recipients: Mapped[int] = mapped_column(default=0)
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    code: Mapped[DiscountCode | None] = relationship(backref=backref("campaigns"))
