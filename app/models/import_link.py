"""Which row of an imported system became which row here, so an import can run twice."""

from __future__ import annotations

from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ImportLink(Base):
    __tablename__ = "import_links"
    __table_args__ = (UniqueConstraint("source", "kind", "old_id", name="uq_import_link"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(40))
    old_id: Mapped[int] = mapped_column()
    new_id: Mapped[int] = mapped_column()
