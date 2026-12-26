"""What a coach writes once and uses for many: automatic messages and program templates.

- A **MessageSequence** is the coach's own steps for one trigger; what was sent is in the
  notification ledger (`seq:<trigger>:<step>:<event>`), so delivery is not kept twice.
- A **ProgramTemplate** is a program of one or more days without a student. Exercises are kept
  by id and by name: a coach who re-makes one in the bank does not lose the template.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Date, DateTime, String, Text, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MessageSequence(Base):
    __tablename__ = "message_sequences"

    trigger: Mapped[str] = mapped_column(String(20), primary_key=True)
    active: Mapped[bool] = mapped_column(default=False, server_default=false())
    # Only what happened since it was turned on: turning it on never writes to old customers.
    active_since: Mapped[date | None] = mapped_column(Date)
    steps: Mapped[list[dict[str, Any]]] = mapped_column(JSON)  # [{id, day, text}], by day


class ProgramTemplate(Base):
    __tablename__ = "program_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(150), unique=True)
    note: Mapped[str | None] = mapped_column(Text)  # for the coach: whom it suits
    days: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
