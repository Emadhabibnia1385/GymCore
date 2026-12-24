"""A nutrition plan: the daily target the coach worked out, and the week of meals he wrote for it.

Only what the coach typed is stored; the figures are computed from it every time
(services/nutrition.py). The person's age, height and weight are copied onto the row, so
an old plan keeps saying what it said that day. For the same reason every food of the week
carries its own figures, copied from the food bank when it was picked.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Enum, Float, ForeignKey, String, func
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.db.base import Base
from app.models.body import Gender
from app.models.person import Person
from app.models.plan_assignment import PlanAssignment


class Food(Base):
    """A food of the bank: figures per 100 grams, and the measures it is written in."""

    __tablename__ = "foods"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    # [{"name": "لیوان", "grams": 245}, …], the usual one first. Grams always work, so they are
    # not listed: an empty list is a food that is only weighed.
    units: Mapped[list[dict]] = mapped_column(JSON, default=list)
    # NULL is not known; such a food can be written but adds nothing to the day.
    kcal: Mapped[float | None] = mapped_column(Float)
    protein: Mapped[float | None] = mapped_column(Float)
    carbs: Mapped[float | None] = mapped_column(Float)
    fat: Mapped[float | None] = mapped_column(Float)


class NutritionPlan(Base):
    __tablename__ = "nutrition_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), index=True
    )
    # Set once sent; NULL is only the coach's.
    assignment_id: Mapped[int | None] = mapped_column(
        ForeignKey("plan_assignments.id", ondelete="SET NULL"), unique=True, index=True
    )
    made_on: Mapped[date] = mapped_column(Date)
    gender: Mapped[Gender] = mapped_column(Enum(Gender, native_enum=False, length=10))
    age: Mapped[int] = mapped_column()
    height_cm: Mapped[float] = mapped_column(Float)
    weight: Mapped[float] = mapped_column(Float)
    body_fat: Mapped[float | None] = mapped_column(Float)  # percent; NULL is not measured
    # The coach's four figures for a training day …
    activity: Mapped[float] = mapped_column(Float)
    change: Mapped[float] = mapped_column(Float)  # percent, negative to lose weight
    protein: Mapped[float] = mapped_column(Float)  # grams per kilo
    fat: Mapped[float] = mapped_column(Float)  # percent of the calories
    # … and for a rest day; all NULL when every day is the same.
    rest_activity: Mapped[float | None] = mapped_column(Float)
    rest_change: Mapped[float | None] = mapped_column(Float)
    rest_protein: Mapped[float | None] = mapped_column(Float)
    rest_fat: Mapped[float | None] = mapped_column(Float)
    # The coach's formula of that day (services/nutrition_rules.py); NULL is Mifflin-St Jeor.
    formula: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    note: Mapped[str | None] = mapped_column(String(1000))
    title: Mapped[str | None] = mapped_column(String(150))
    # The seven days, read and written whole (shape: services/meals.py). NULL: figures only.
    week: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    person: Mapped[Person] = relationship(
        backref=backref("nutrition_plans", cascade="all, delete-orphan")
    )
    assignment: Mapped[PlanAssignment | None] = relationship(
        backref=backref("nutrition", uselist=False)
    )
