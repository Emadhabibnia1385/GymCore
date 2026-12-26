"""«اتصال و API»: the coach's keys for other programs and agents, and the papers that explain
the API to them. The keys themselves are for people only: no key can make or remove one."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api import api_docs
from app.api.web_deps import current_session, require_admin
from app.copy import api_texts as T
from app.core import clock
from app.core.exceptions import NotFoundError, ValidationError
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import ApiKey, Person, Role, WebSession
from app.services import api_keys, web_auth

admin = APIRouter(
    prefix="/api/admin/api-keys", tags=["api keys"], dependencies=[Depends(require_admin)]
)
docs = APIRouter(prefix="/api", tags=["api docs"])


class KeyView(BaseModel):
    id: int
    name: str
    hint: str  # its last characters
    person_id: int
    person: str
    coach: bool  # acts as a coach, not as one student
    can_write: bool
    created: str
    expires: str | None
    expired: bool
    last_used: str | None


class KeyIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    can_write: bool = False
    days: int | None = Field(default=None, ge=1, le=api_keys.MAX_DAYS)
    person_id: int | None = Field(default=None, description="a student; the coach when left out")


class NewKey(BaseModel):
    id: int
    key: str
    message: str


class Saved(BaseModel):
    ok: bool = True
    message: str


def _day(moment) -> str | None:
    return format_jalali(clock.local_date(moment)) if moment else None


def _view(row: ApiKey) -> KeyView:
    return KeyView(
        id=row.id, name=row.name, hint=row.hint, person_id=row.person_id, person=row.person.name,
        coach=row.telegram_user_id is not None or row.person.role != Role.CLIENT,
        can_write=row.can_write, created=_day(row.created_at), expires=_day(row.expires_at),
        expired=api_keys.is_expired(row), last_used=_day(row.last_used_at),
    )


@admin.get("", response_model=list[KeyView], operation_id="api_keys_list")
def list_keys(db: Session = Depends(get_db)) -> list[KeyView]:
    return [_view(row) for row in api_keys.list_all(db)]


@admin.post("", response_model=NewKey, operation_id="api_key_create")
def create_key(
    body: KeyIn, response: Response, session: WebSession = Depends(require_admin),
    db: Session = Depends(get_db),
) -> NewKey:
    """Shown this once: only its hash is kept. It acts as this coach, or as one student."""
    person_id, telegram = session.person_id, session.telegram_user_id
    if body.person_id is not None:
        student = db.get(Person, body.person_id)
        if student is None or student.role != Role.CLIENT:
            raise NotFoundError("ورزشکار پیدا نشد")
        if not student.is_active:
            raise ValidationError(T.KEY_PERSON_OFF)
        person_id, telegram = student.id, None
    row, key = api_keys.create(db, body.name, person_id, telegram, body.can_write, body.days)
    response.headers["Cache-Control"] = "no-store"
    return NewKey(id=row.id, key=key, message=T.KEY_CREATED)


@admin.delete("/{key_id}", response_model=Saved, operation_id="api_key_delete")
def delete_key(key_id: int, db: Session = Depends(get_db)) -> Saved:
    api_keys.delete(db, key_id)
    return Saved(message=T.KEY_DELETED)


# --- the papers, for whoever is signed in or holds a key ---


def _side(session: WebSession, db: Session) -> api_docs.Side:
    coach = web_auth.is_admin(db, session.person_id, session.telegram_user_id)
    return "coach" if coach else "student"


@docs.get("/openapi.json", include_in_schema=False)
def openapi(
    session: WebSession = Depends(current_session), db: Session = Depends(get_db)
) -> dict:
    return api_docs.openapi(_side(session, db))


@docs.get("/guide.md", include_in_schema=False)
def guide(
    session: WebSession = Depends(current_session), db: Session = Depends(get_db)
) -> Response:
    return Response(api_docs.guide(_side(session, db)), media_type="text/markdown; charset=utf-8")
