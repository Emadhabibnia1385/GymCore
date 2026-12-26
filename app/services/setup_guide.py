"""What a new gym still has to do before its first student can use the panel.

Every step is read from the data itself, never ticked by hand, so the list cannot claim
something that is not there; a gym that has done them all never sees it.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.bots.common.client import token_of
from app.copy.system_texts import STEPS
from app.core import tenancy
from app.models import ClassType, Course, Person, Platform, Role
from app.models.setting import KEY_CARD_NUMBER, KEY_GYM_NAME, KEY_SETUP_HIDDEN
from app.services import branding, contact_links
from app.services import settings as settings_service

# Where each step is done, in the panel.
_PAGES = {
    "bot": "/channels",
    "brand": "/appearance", "contacts": "/settings", "card": "/settings", "classes": "/classes",
    "student": "/students", "course": "/students",
}


@dataclass(frozen=True)
class Step:
    key: str
    title: str
    hint: str
    to: str
    done: bool


def steps(db: Session) -> list[Step]:
    name = settings_service.get_value(db, KEY_GYM_NAME).strip()
    done = {
        "brand": name != settings_service.default_value(KEY_GYM_NAME)
        or branding.logo_path("wide") is not None,
        "contacts": bool(contact_links.list_active(db)) and not contact_links.shows_makers(db),
        "card": bool(settings_service.get_value(db, KEY_CARD_NUMBER).strip()),
        "classes": bool(db.scalar(select(exists().where(ClassType.active.is_(True))))),
        "student": bool(db.scalar(select(exists().where(Person.role == Role.CLIENT)))),
        "course": bool(db.scalar(select(exists().where(Course.id.is_not(None))))),
    }
    # The installation's own bots are set in `.env`, by whoever installs it.
    if not tenancy.current().is_main:
        done["bot"] = bool(token_of(Platform.TELEGRAM) or token_of(Platform.BALE))
    return [Step(key, *STEPS[key], _PAGES[key], done[key]) for key in STEPS if key in done]


def is_shown(db: Session, found: list[Step]) -> bool:
    return not all(s.done for s in found) and not settings_service.get_bool(db, KEY_SETUP_HIDDEN)


def hide(db: Session) -> None:
    settings_service.set_value(db, KEY_SETUP_HIDDEN, "1")
