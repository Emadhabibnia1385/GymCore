"""A form sent by the coach's own website: who asked, what they answered, what they ordered.

Nothing here names a site, a form or a product: the website says what a form is for
(`intent`), and its answers are kept as it sent them. The phone is what someone typed on a
public form, so it stays here as a claim and is never copied to a Person by itself.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.growth import DiscountCode
from app.models.person import Person


class SiteIntent(str, enum.Enum):
    LEAD = "LEAD"  # asked to be contacted; no account
    SIGNUP = "SIGNUP"
    RENEWAL = "RENEWAL"  # says they are already a student


class OrderStatus(str, enum.Enum):
    FREE = "FREE"
    PENDING = "PENDING"
    RECEIPT_SENT = "RECEIPT_SENT"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"  # by the student, before it was paid


class SiteRegistration(Base):
    __tablename__ = "site_registrations"

    id: Mapped[int] = mapped_column(primary_key=True)
    # The website's Idempotency-Key: the same form sent twice is one row.
    source_key: Mapped[str] = mapped_column(String(200), unique=True)
    intent: Mapped[SiteIntent] = mapped_column(
        Enum(SiteIntent, native_enum=False, length=20), index=True
    )
    form_title: Mapped[str | None] = mapped_column(String(200))
    # "panel": ordered in the panel. "live": someone is waiting for the
    # answer; "retry" / "import": nobody is.
    mode: Mapped[str] = mapped_column(String(10))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    name: Mapped[str] = mapped_column(String(150))
    claimed_phone: Mapped[str | None] = mapped_column(String(40), index=True)
    payload: Mapped[str] = mapped_column(Text)  # the request as JSON

    person_id: Mapped[int | None] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    # False: only the typed phone points at this person; the coach has not agreed.
    confirmed: Mapped[bool] = mapped_column(default=False)
    # The person was made from this form, so the coach may still say it is a student he has.
    made_person: Mapped[bool] = mapped_column(default=False)
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("leads.id", ondelete="SET NULL"))

    # What it was ordered from; the title and amount below are the order's own copy.
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"))
    product: Mapped[str | None] = mapped_column(String(200))
    amount: Mapped[int | None] = mapped_column(BigInteger)  # Toman, after the discount
    # The panel's own code used on it, and what it took off.
    code_id: Mapped[int | None] = mapped_column(
        ForeignKey("discount_codes.id", ondelete="SET NULL"), index=True
    )
    discount: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    order_status: Mapped[OrderStatus | None] = mapped_column(
        Enum(OrderStatus, native_enum=False, length=20), index=True
    )
    receipt_file: Mapped[str | None] = mapped_column(String(80))  # under <upload_dir>/receipts
    reject_reason: Mapped[str | None] = mapped_column(String(300))
    package_id: Mapped[int | None] = mapped_column(
        ForeignKey("program_packages.id", ondelete="SET NULL")
    )
    payment_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"))
    reviewed_by: Mapped[str | None] = mapped_column(String(64))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # The sizes sent with it, so the photos of an order join them.
    measurement_id: Mapped[int | None] = mapped_column(
        ForeignKey("body_measurements.id", ondelete="SET NULL")
    )

    # The bot link shown once on the website; only its SHA-256 is kept. One answer per platform.
    link_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    link_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    telegram_answered: Mapped[bool] = mapped_column(default=False)
    bale_answered: Mapped[bool] = mapped_column(default=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person | None] = relationship(
        backref=backref("site_registrations", cascade="all, delete-orphan")
    )
    # No cascade: deleting a code clears the link and keeps the order.
    code: Mapped[DiscountCode | None] = relationship(backref=backref("orders"))
