"""Shared plumbing for the web panel's routers: who is signed in, and who is the coach."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.copy import api_texts as T
from app.copy import platform_texts as P
from app.core import tenancy
from app.db.session import get_db
from app.models import Person, WebSession
from app.services import api_keys, web_auth

COOKIE = "gc_session"
# Where app/api/tools.py puts who it acts for. Only code in this process can set it: nothing in
# an HTTP request reaches the ASGI scope under this name.
ACTOR = "gymcore.actor"

# What no key and no agent may touch, whoever it acts as: ways in, secrets, and the keys
# themselves. The assistant's own routes are here so that it can never talk to itself; private
# conversations, health answers, a signature and standing at the door are a person's own.
_PEOPLE_ONLY = (
    "/api/auth/", "/api/admin/api-keys", "/api/admin/site-connection/key",
    "/api/admin/assistant", "/api/me/assistant",
    "/api/admin/chats", "/api/me/chats", "/api/admin/health", "/api/me/health",
    "/api/me/contracts", "/api/admin/door", "/api/me/door",
    "/api/admin/gateway", "/api/me/payments/online", "/api/me/coach-page", "/api/admin/sms",
    "/api/platform", "/api/admin/subscription", "/api/admin/channels",
)
_RENEWING = "/api/admin/subscription"  # what a coach may still do when their time is up
# Computed and stored nowhere, though they are sent with POST.
READING_POSTS = frozenset({"/api/admin/nutrition/preview", "/api/me/calories"})


@dataclass(frozen=True)
class Actor:
    """A signed-in person, for whoever calls the API without a browser."""

    person_id: int
    telegram_user_id: str | None = None
    can_write: bool = True


def people_only(path: str) -> bool:
    return path.startswith(_PEOPLE_ONLY) and path != "/api/auth/me"


def only_reads(method: str, path: str) -> bool:
    return method.upper() in ("GET", "HEAD") or path in READING_POSTS


def bearer(request: Request) -> str | None:
    kind, _, value = request.headers.get("authorization", "").partition(" ")
    return value.strip() if kind.lower() == "bearer" else None


def refuse_repeat(request: Request, twin: object | None, again: bool) -> None:
    """Money is never deleted, and an agent whose answer got lost tries again. So the same record
    twice in an hour needs to be meant. A person in the panel sees what they are doing."""
    by_agent = ACTOR in request.scope or bearer(request) is not None
    if by_agent and twin is not None and not again:
        raise HTTPException(status_code=409, detail=T.RECORDED_JUST_NOW)


def key_actor(db: Session, key: str) -> Actor:
    row = api_keys.resolve(db, key)
    if row is None:
        raise HTTPException(
            status_code=401, detail=T.BAD_KEY, headers={"WWW-Authenticate": "Bearer"}
        )
    return Actor(row.person_id, row.telegram_user_id, row.can_write)


def _actor(request: Request, db: Session) -> Actor | None:
    """Who a caller without a browser is. A bad key is refused, never passed on to the cookie."""
    actor = request.scope.get(ACTOR)
    if actor is None:
        key = bearer(request)
        actor = key_actor(db, key) if key is not None else None
    if actor is None:
        return None
    if people_only(request.url.path):
        raise HTTPException(status_code=403, detail=T.PEOPLE_ONLY)
    if not actor.can_write and not only_reads(request.method, request.url.path):
        raise HTTPException(status_code=403, detail=T.READ_ONLY)
    return actor


def current_session(request: Request, db: Session = Depends(get_db)) -> WebSession:
    actor = _actor(request, db)
    if actor is not None:  # never stored: it only says who is asking
        session = WebSession(person_id=actor.person_id, telegram_user_id=actor.telegram_user_id)
    else:
        session = web_auth.resolve_session(db, request.cookies.get(COOKIE))
    if session is None:
        raise HTTPException(status_code=401, detail="وارد نشده‌ای")
    if tenancy.current().access == tenancy.CLOSED and not web_auth.is_admin(
        db, session.person_id, session.telegram_user_id
    ):
        raise HTTPException(status_code=402, detail=P.PANEL_CLOSED)
    return session


def require_admin(
    request: Request, session: WebSession = Depends(current_session), db: Session = Depends(get_db)
) -> WebSession:
    if not web_auth.is_admin(db, session.person_id, session.telegram_user_id):
        raise HTTPException(status_code=403, detail="دسترسی به این بخش مجاز نیست")
    path = request.url.path
    if (
        tenancy.current().access != tenancy.OPEN and not only_reads(request.method, path)
        and not path.startswith(_RENEWING)
    ):
        raise HTTPException(status_code=402, detail=P.READ_ONLY)
    return session


def require_owner(
    session: WebSession = Depends(current_session), db: Session = Depends(get_db)
) -> WebSession:
    """The platform's owner: signed in to the installation's own panel, as one of the accounts
    named in `.env`. A role in a database is not enough, whoever's it is."""
    if not tenancy.is_multi() or not tenancy.current().is_main:
        raise HTTPException(status_code=403, detail=P.NOT_OWNER)
    if not web_auth.is_platform_owner(db, session.person_id, session.telegram_user_id):
        raise HTTPException(status_code=403, detail=P.NOT_OWNER)
    return session


def coach_panel() -> tenancy.Workspace:
    """A panel that has a subscription: any but the installation's own."""
    workspace = tenancy.current()
    if workspace.is_main:
        raise HTTPException(status_code=404, detail=P.NOT_HERE)
    return workspace


def current_person(
    session: WebSession = Depends(current_session), db: Session = Depends(get_db)
) -> Person:
    person = db.get(Person, session.person_id)
    if person is None:
        raise HTTPException(status_code=401, detail="وارد نشده‌ای")
    return person


def pdf_response(content: bytes, filename: str, download: bool = False) -> Response:
    shown = "attachment" if download else "inline"
    return Response(
        content, media_type="application/pdf",
        headers={
            "Content-Disposition":
                f"{shown}; filename=\"program.pdf\"; filename*=UTF-8''{quote(filename)}",
            "Cache-Control": "private, no-store",
        },
    )
