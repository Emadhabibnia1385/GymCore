"""What the menu needs to know: which pages exist for this person, and what waits for them."""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.core import clock
from app.db.session import get_db
from app.models import ContractStatus, Person
from app.services import chat, group_classes, habits, onboarding

admin = APIRouter(prefix="/api/admin", tags=["menu"], dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me", tags=["menu"])


class ContractLink(BaseModel):
    id: int
    title: str


class MyWaiting(BaseModel):
    chat: bool
    unread: int  # conversations with something new
    habits: bool
    classes: bool
    health: bool  # the coach asked for the questionnaire
    contracts: list[ContractLink]  # waiting for a signature


class CoachWaiting(BaseModel):
    unread: int
    forms: int  # exercise videos without a verdict
    health: int  # a «yes» nobody has looked at


@student.get("/waiting", response_model=MyWaiting, operation_id="me_waiting",
             summary="چه چیزی منتظر من است")
def mine(person: Person = Depends(current_person), db: Session = Depends(get_db)) -> MyWaiting:
    """Which of the optional pages are open, and what the coach is waiting for."""
    today = clock.today()
    return MyWaiting(
        chat=chat.is_on(db), unread=chat.unread(db, person, coach=False),
        habits=habits.is_on(db),
        classes=bool(group_classes.between(db, today, today + timedelta(days=28), False)),
        health=onboarding.waiting_form(db, person.id) is not None,
        contracts=[ContractLink(id=c.id, title=c.title)
                   for c in onboarding.contracts_of(db, person.id)
                   if c.status == ContractStatus.WAITING],
    )


@admin.get("/waiting", response_model=CoachWaiting, operation_id="coach_waiting",
           summary="پیام‌ها و پرسش‌نامه‌های منتظر")
def coach(person: Person = Depends(current_person), db: Session = Depends(get_db)) -> CoachWaiting:
    """How many conversations, exercise videos and health answers the coach has not seen."""
    return CoachWaiting(
        unread=chat.unread(db, person, coach=True), forms=len(chat.forms(db)),
        health=len(onboarding.to_review(db)),
    )
