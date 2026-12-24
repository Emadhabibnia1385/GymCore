"""What the coach sells online and what an order form asks. The panel and the website share it."""

from __future__ import annotations

import enum

from sqlalchemy import BigInteger, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class QuestionKind(enum.StrEnum):
    TEXT = "TEXT"
    LONG = "LONG"
    CHOICE = "CHOICE"  # one of the options
    MULTI = "MULTI"  # any of the options


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[int] = mapped_column(BigInteger)  # Toman
    # Offered first when the payment is approved.
    package_id: Mapped[int | None] = mapped_column(
        ForeignKey("program_packages.id", ondelete="SET NULL")
    )
    # How long the online course it opens runs; NULL opens none.
    days: Mapped[int | None] = mapped_column()
    active: Mapped[bool] = mapped_column(default=True)
    sort_order: Mapped[int] = mapped_column(default=0)


class OrderQuestion(Base):
    """Asked on every order, beside the body fields the panel knows by itself."""

    __tablename__ = "order_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(300))
    kind: Mapped[QuestionKind] = mapped_column(Enum(QuestionKind, native_enum=False, length=20))
    options: Mapped[str] = mapped_column(Text, default="[]")  # a JSON list of strings
    required: Mapped[bool] = mapped_column(default=False)
    active: Mapped[bool] = mapped_column(default=True)
    sort_order: Mapped[int] = mapped_column(default=0)
