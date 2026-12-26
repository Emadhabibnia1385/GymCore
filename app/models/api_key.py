"""A key another program uses the API with: Claude Code, Codex, a student app, a script.

A key acts as one person and never reaches further than they do; the rights are asked live, on
every request. Only the SHA-256 of the key is kept, so a leaked database opens nothing.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, false, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    # The coach's Telegram account when they made the key signed in with it: the owner
    # whitelist is about this number, exactly as for a browser session.
    telegram_user_id: Mapped[str | None] = mapped_column(String(32))
    can_write: Mapped[bool] = mapped_column(default=False, server_default=false())
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    hint: Mapped[str] = mapped_column(String(8))  # its last characters, to tell keys apart
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    person: Mapped["Person"] = relationship()  # noqa: F821
