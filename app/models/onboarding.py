"""Before the first session: the health questionnaire and the contract.

Both are kept as they were answered or signed. A new questionnaire or contract is a new row; what
an athlete once said or agreed to is never edited.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, Text, func, true
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.person import Person


class HealthForm(Base):
    __tablename__ = "health_forms"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    # NULL while the coach is waiting for it.
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Codes of copy/onboarding_texts.py answered «yes», one space between; empty is «no» to all.
    yes: Mapped[str] = mapped_column(String(200), default="", server_default="")
    details: Mapped[str | None] = mapped_column(Text)
    injuries: Mapped[str | None] = mapped_column(Text)
    medicines: Mapped[str | None] = mapped_column(Text)
    emergency_name: Mapped[str | None] = mapped_column(String(80))
    emergency_phone: Mapped[str | None] = mapped_column(String(20))
    # What the coach decided after a «yes»: a doctor allowed it, or a word about how to train.
    review: Mapped[str | None] = mapped_column(String(500))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("health_forms", cascade="all, delete-orphan")
    )


class ContractTemplate(Base):
    __tablename__ = "contract_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ContractStatus(str, enum.Enum):
    WAITING = "WAITING"
    SIGNED = "SIGNED"
    CANCELLED = "CANCELLED"


class Contract(Base):
    """The text one athlete was given, with the names and dates already in it."""

    __tablename__ = "contracts"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[ContractStatus] = mapped_column(
        Enum(ContractStatus, native_enum=False, length=10), default=ContractStatus.WAITING
    )
    signed_name: Mapped[str | None] = mapped_column(String(150))
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # SHA-256 of the title, the text, the name and the moment: a later change to any of them shows.
    seal: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("contracts", cascade="all, delete-orphan")
    )
