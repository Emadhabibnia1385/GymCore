"""The assistant's name, the coach's own rules for it, and how much students may ask."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.copy import assistant_texts as T
from app.core import clock
from app.models import AssistantSide, AssistantUsage
from app.models.setting import (
    KEY_ASSISTANT_DAILY,
    KEY_ASSISTANT_MONTHLY,
    KEY_ASSISTANT_NAME,
    KEY_ASSISTANT_RULES,
    KEY_ASSISTANT_STUDENTS,
    KEY_GYM_NAME,
)
from app.services import settings as settings_service

DAILY, MONTHLY = 30, 2000  # until the coach sets his own


def gym(db: Session) -> str:
    return settings_service.get_value(db, KEY_GYM_NAME).strip() or "GymCore"


def name(db: Session) -> str:
    kept = settings_service.get_value(db, KEY_ASSISTANT_NAME)
    here = gym(db)
    # The product's own name reads as Persian inside a Persian sentence.
    return kept or T.NAME.format(gym=T.PRODUCT if here == "GymCore" else here)


def rules(db: Session) -> str:
    return settings_service.get_value(db, KEY_ASSISTANT_RULES)


def for_students(db: Session) -> bool:
    """Off until the coach turns it on: nobody finds a bill he did not press for."""
    return settings_service.get_bool(db, KEY_ASSISTANT_STUDENTS, False)


def daily(db: Session) -> int:
    return settings_service.get_int(db, KEY_ASSISTANT_DAILY, DAILY)


def monthly(db: Session) -> int:
    return settings_service.get_int(db, KEY_ASSISTANT_MONTHLY, MONTHLY)


def save(
    db: Session, *, name: str, rules: str, students: bool, daily: int, monthly: int
) -> None:
    for key, value in (
        (KEY_ASSISTANT_NAME, " ".join(name.split())), (KEY_ASSISTANT_RULES, rules.strip()),
        (KEY_ASSISTANT_STUDENTS, "1" if students else "0"),
        (KEY_ASSISTANT_DAILY, str(daily)), (KEY_ASSISTANT_MONTHLY, str(monthly)),
    ):
        settings_service.set_value(db, key, value)


def asked_today(db: Session, person_id: int) -> int:
    return db.scalar(
        select(func.count()).select_from(AssistantUsage).where(
            AssistantUsage.person_id == person_id, AssistantUsage.day == clock.today(),
            AssistantUsage.side == AssistantSide.STUDENT,
        )
    ) or 0


def left_today(db: Session, person_id: int) -> int:
    return max(daily(db) - asked_today(db, person_id), 0)


def usage(db: Session, side: AssistantSide) -> tuple[int, int, int, int]:
    """The last 30 days: questions, tokens sent, how many of them from cache, tokens answered."""
    row = db.execute(
        select(
            func.count(), func.coalesce(func.sum(AssistantUsage.tokens_in), 0),
            func.coalesce(func.sum(AssistantUsage.tokens_cached), 0),
            func.coalesce(func.sum(AssistantUsage.tokens_out), 0),
        ).where(
            AssistantUsage.side == side,
            AssistantUsage.day > clock.today() - timedelta(days=30),
        )
    ).one()
    return tuple(int(value) for value in row)
