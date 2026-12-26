"""Conversations inside the panel: one between each athlete and the coach, and the coach's groups.

What a member has read is one number, the last message's id, so «unread» is never stored per
message. A video sent for the coach to look at the form is a message with an exercise and a verdict.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.person import Person


class ChatKind(str, enum.Enum):
    DIRECT = "DIRECT"
    GROUP = "GROUP"


class FormVerdict(str, enum.Enum):
    WAITING = "WAITING"
    GOOD = "GOOD"
    FIX = "FIX"


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[ChatKind] = mapped_column(Enum(ChatKind, native_enum=False, length=10))
    # The athlete of a direct conversation; NULL for a group.
    person_id: Mapped[int | None] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), unique=True, index=True
    )
    title: Mapped[str | None] = mapped_column(String(80))
    # Off: only the coach writes in this group.
    members_write: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    closed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # The newest message's id, to put the busiest conversation first without counting.
    last_id: Mapped[int] = mapped_column(default=0, server_default="0", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person | None] = relationship(
        backref=backref("conversation", uselist=False, cascade="all, delete-orphan",
                        single_parent=True)
    )
    members: Mapped[list["ChatMember"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )
    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="ChatMessage.id"
    )


class ChatMember(Base):
    __tablename__ = "chat_members"
    __table_args__ = (UniqueConstraint("conversation_id", "person_id", name="uq_chat_member"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    last_read_id: Mapped[int] = mapped_column(default=0, server_default="0")
    # What was said up to this message came before they joined, and is not shown to them.
    from_id: Mapped[int] = mapped_column(default=0, server_default="0")

    conversation: Mapped[Conversation] = relationship(back_populates="members")
    person: Mapped[Person] = relationship(
        backref=backref("chat_members", cascade="all, delete-orphan")
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    author_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    from_coach: Mapped[bool] = mapped_column(Boolean)
    text: Mapped[str | None] = mapped_column(Text)
    # A random name under <upload_dir>/chat; the type comes from its ending.
    file: Mapped[str | None] = mapped_column(String(80))
    file_kind: Mapped[str | None] = mapped_column(String(10))  # photo · video
    # Set on a video of an exercise: what it is, and what the coach said of it.
    exercise: Mapped[str | None] = mapped_column(String(150))
    verdict: Mapped[FormVerdict | None] = mapped_column(
        Enum(FormVerdict, native_enum=False, length=10), index=True
    )
    # Taken back by its author: the row stays so nobody's place in the conversation moves.
    removed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    conversation: Mapped[Conversation] = relationship(back_populates="messages")
    author: Mapped[Person] = relationship(
        backref=backref("chat_messages", cascade="all, delete-orphan")
    )
