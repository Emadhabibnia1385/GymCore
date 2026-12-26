"""Person — the shared human identity (client / coach / admin).

A Person owns all data (courses, plans, attendance, payments). Messaging
accounts are attached via ChannelIdentity, so one person can use Telegram and
Bale interchangeably.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Enum, String, false, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import Role, StudentType


class Person(Base):
    __tablename__ = "persons"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    phone: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    # Optional second contact number (not used for account linking).
    phone2: Mapped[str | None] = mapped_column(String(20))
    role: Mapped[Role] = mapped_column(Enum(Role), default=Role.CLIENT, index=True)
    # حضوری / غیرحضوری — splits the admin student list. Plain VARCHAR rather than
    # a native enum, so a later type needs no Postgres ALTER TYPE.
    student_type: Mapped[StudentType] = mapped_column(
        Enum(StudentType, native_enum=False, length=20),
        default=StudentType.IN_PERSON,
        server_default=StudentType.IN_PERSON.value,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(default=True)
    # The profile photo's version (services/avatars.py); 0 means none.
    avatar_version: Mapped[int] = mapped_column(default=0, server_default="0")
    # The drawn athlete they picked, like "female-7"; NULL lets their gender decide.
    avatar_character: Mapped[str | None] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(String(500))
    # They asked for no campaigns; messages about their own courses still come.
    no_campaigns: Mapped[bool] = mapped_column(default=False, server_default=false())
    # They asked for no text messages, or the coach did for them.
    no_sms: Mapped[bool] = mapped_column(default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    identities: Mapped[list["ChannelIdentity"]] = relationship(  # noqa: F821
        back_populates="person", cascade="all, delete-orphan"
    )
    courses: Mapped[list["Course"]] = relationship(  # noqa: F821
        back_populates="client", foreign_keys="Course.client_id"
    )

    def __repr__(self) -> str:
        return f"<Person {self.id} {self.name} {self.role.value}>"
