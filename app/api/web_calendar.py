"""One date in both calendars. People here speak in Jalali dates and the API in ISO ones; an
agent that converts by itself gets it wrong by a day now and then."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.api.web_deps import current_session
from app.copy import api_texts as T
from app.core import clock
from app.core.exceptions import ValidationError
from app.core.jalali import format_jalali, gregorian_to_jalali, parse_jalali
from app.services import schedule as schedule_service

router = APIRouter(prefix="/api", tags=["calendar"], dependencies=[Depends(current_session)])

_JALALI_BEFORE = 1700  # a smaller year can only be a Jalali one


class DateView(BaseModel):
    iso: date
    jalali: str
    label: str
    jy: int
    jm: int
    jd: int
    weekday: int  # شنبه = 0
    weekday_name: str
    today: bool


def _parse(raw: str) -> date | None:
    jalali = parse_jalali(raw)
    if jalali is not None and int(raw.strip()[:4]) < _JALALI_BEFORE:
        return jalali
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        return None


@router.get("/calendar", response_model=DateView, operation_id="calendar")
def calendar(
    day: str | None = Query(
        default=None, alias="date", max_length=20,
        description="1405/10/05 or 2026-12-26; today when left out",
    ),
) -> DateView:
    value = _parse(day) if day else clock.today()
    if value is None:
        raise ValidationError(T.BAD_DATE)
    jy, jm, jd = gregorian_to_jalali(value.year, value.month, value.day)
    return DateView(
        iso=value, jalali=f"{jy}/{jm:02}/{jd:02}", label=format_jalali(value), jy=jy, jm=jm, jd=jd,
        weekday=schedule_service.persian_weekday(value),
        weekday_name=schedule_service.weekday_name(value), today=value == clock.today(),
    )
