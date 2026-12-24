"""The student's daily-calorie calculator; it reads their profile and changes nothing."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person
from app.db.session import get_db
from app.models import Gender, Person
from app.services import body as body_service
from app.services import calories as calories_service

router = APIRouter(prefix="/api/me", tags=["calories"])


class CalorieStart(BaseModel):
    gender: Gender | None
    age: int | None
    height_cm: float | None
    weight: float | None


class CalorieIn(BaseModel):
    gender: Gender
    age: int = Field(ge=18, le=100)
    height_cm: float = Field(ge=100, le=250)
    weight: float = Field(ge=30, le=300)
    activity: Literal["sedentary", "light", "moderate", "high", "very_high"]
    goal: Literal["loss", "maintain", "gain"]


class CalorieView(BaseModel):
    bmr: int
    maintain: int
    loss: list[int | None]
    gain: list[int]
    target: int
    protein: int
    carbs: int
    fat: int


@router.get("/calories", response_model=CalorieStart, operation_id="me_calories_start")
def start(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> CalorieStart:
    profile = body_service.profile(db, person.id)
    weights = [m.weight for m in body_service.measurements(db, person.id) if m.weight]
    return CalorieStart(
        gender=profile.gender if profile else None,
        age=body_service.age(profile.birth_date) if profile else None,
        height_cm=profile.height_cm if profile else None,
        weight=weights[-1] if weights else None,
    )


@router.post("/calories", response_model=CalorieView, operation_id="me_calories")
def calculate(body: CalorieIn, _: Person = Depends(current_person)) -> CalorieView:
    return CalorieView(**vars(calories_service.calculate(**body.model_dump())))
