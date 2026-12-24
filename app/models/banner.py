"""The coach's slides: on the first page, beside the sign-in form and on the order page."""

from __future__ import annotations

import enum

from sqlalchemy import Enum, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class BannerPlace(enum.StrEnum):
    HOME = "HOME"  # a wide slide on the student's first page
    LOGIN = "LOGIN"  # a tall one beside the sign-in form
    ORDER = "ORDER"  # a designed picture, words and all, above the courses for sale


class Banner(Base):
    __tablename__ = "banners"

    id: Mapped[int] = mapped_column(primary_key=True)
    place: Mapped[BannerPlace] = mapped_column(Enum(BannerPlace, native_enum=False, length=20))
    title: Mapped[str] = mapped_column(String(80))
    text: Mapped[str | None] = mapped_column(String(200))
    # Where the slide's button goes: a page of the panel («/order») or an https address.
    button: Mapped[str | None] = mapped_column(String(30))
    link: Mapped[str | None] = mapped_column(String(500))
    # The picture's version; 0 means none, and the slide is drawn in the brand's colour.
    image_version: Mapped[int] = mapped_column(default=0)
    active: Mapped[bool] = mapped_column(default=True)
    sort_order: Mapped[int] = mapped_column(default=0)
