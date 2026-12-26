"""The assistant's own tables: conversations, what it was taught, what it cost, and the meals a
student had counted from a photo. A picture itself is never kept."""

from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Enum, Float, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.person import Person


class AssistantSide(enum.StrEnum):
    COACH = "COACH"
    STUDENT = "STUDENT"


class AssistantChat(Base):
    __tablename__ = "assistant_chats"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    side: Mapped[AssistantSide] = mapped_column(Enum(AssistantSide, native_enum=False, length=10))
    title: Mapped[str] = mapped_column(String(120))
    # Actions held until the person presses «confirm»: [{name, arguments, title, details}].
    pending: Mapped[list[dict]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("assistant_chats", cascade="all, delete-orphan")
    )
    messages: Mapped[list["AssistantMessage"]] = relationship(
        cascade="all, delete-orphan", order_by="AssistantMessage.id"
    )


class AssistantMessage(Base):
    """One turn, as the model reads it again: text, tool_use and tool_result blocks."""

    __tablename__ = "assistant_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(
        ForeignKey("assistant_chats.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(10))  # user | assistant
    # Typed by the person, rather than a tool's answer or a note of the panel.
    asked: Mapped[bool] = mapped_column(default=False)
    content: Mapped[list[dict]] = mapped_column(JSON)
    rating: Mapped[str | None] = mapped_column(String(20))  # good | wrong | incomplete | …
    # What the page shows beside the words: the tools that ran, an offered product, photo count.
    shown: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AssistantNote(Base):
    """Something the coach's assistant learned from the coach; read before every answer."""

    __tablename__ = "assistant_notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(String(400))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AssistantUsage(Base):
    """One question and its cost: the student's daily limit and the coach's bill count these."""

    __tablename__ = "assistant_usage"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    side: Mapped[AssistantSide] = mapped_column(Enum(AssistantSide, native_enum=False, length=10))
    day: Mapped[date] = mapped_column(Date, index=True)
    tokens_in: Mapped[int] = mapped_column(default=0)  # all that was sent …
    tokens_cached: Mapped[int] = mapped_column(default=0)  # … and how much of it was a cache read
    tokens_out: Mapped[int] = mapped_column(default=0)

    person: Mapped[Person] = relationship(
        backref=backref("assistant_usage", cascade="all, delete-orphan")
    )


class AssistantKept(Base):
    """An answer with nothing personal in it, found again by everything the model saw."""

    __tablename__ = "assistant_kept"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)  # SHA-256
    text: Mapped[str] = mapped_column(Text)
    offer: Mapped[int | None] = mapped_column()  # the product its button leads to
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class MealEntry(Base):
    """A meal the student ate, as estimated from a photo or a description."""

    __tablename__ = "meal_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    eaten_on: Mapped[date] = mapped_column(Date, index=True)
    title: Mapped[str] = mapped_column(String(120))
    # [{"name", "grams", "kcal", "protein", "carbs", "fat"}]; the totals are their sum.
    items: Mapped[list[dict]] = mapped_column(JSON)
    kcal: Mapped[float] = mapped_column(Float)
    protein: Mapped[float] = mapped_column(Float)
    carbs: Mapped[float] = mapped_column(Float)
    fat: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("meal_entries", cascade="all, delete-orphan")
    )
