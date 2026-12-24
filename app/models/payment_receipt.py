"""A transfer a student says they made: the picture and the amount, until the coach has looked.

It is a claim, not money: a `Payment` is written only when the coach approves it.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, String, false, func
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.course import Course
from app.models.payment import Payment
from app.models.person import Person


class ReceiptStatus(str, enum.Enum):
    WAITING = "WAITING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class PaymentReceipt(Base):
    __tablename__ = "payment_receipts"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    course_id: Mapped[int | None] = mapped_column(
        ForeignKey("courses.id", ondelete="SET NULL"), index=True
    )
    # It pays for the period after `course_id`; approving it opens that period.
    for_next: Mapped[bool] = mapped_column(default=False, server_default=false())
    amount: Mapped[int] = mapped_column(BigInteger)  # Toman, as the student wrote it
    file: Mapped[str] = mapped_column(String(80))  # under <upload_dir>/receipts
    status: Mapped[ReceiptStatus] = mapped_column(
        Enum(ReceiptStatus, native_enum=False, length=20),
        default=ReceiptStatus.WAITING, server_default=ReceiptStatus.WAITING.value, index=True,
    )
    reject_reason: Mapped[str | None] = mapped_column(String(300))
    payment_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"))
    reviewed_by: Mapped[str | None] = mapped_column(String(64))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("payment_receipts", cascade="all, delete-orphan")
    )
    course: Mapped[Course | None] = relationship()
    payment: Mapped[Payment | None] = relationship()
