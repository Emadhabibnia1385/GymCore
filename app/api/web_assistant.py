"""The assistant over HTTP: talking (answers arrive as one JSON object per line), the coach's
settings for it, what it learned, and the meals it counted for a student."""

from __future__ import annotations

import json
import logging
import queue
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.assistant_panel import ApiPanel
from app.api.web_deps import current_person, require_admin
from app.copy import assistant_texts as T
from app.core import clock, tenancy
from app.core.exceptions import DomainError
from app.core.jalali import format_jalali
from app.db.session import SessionLocal, get_db
from app.models import (
    AssistantChat,
    AssistantMessage,
    AssistantSide,
    MealEntry,
    Person,
    Product,
    Role,
    WebSession,
)
from app.services import ai, hearing
from app.services import persons as persons_service
from app.services.assistant import config, engine, meals, notes

logger = logging.getLogger(__name__)

admin = APIRouter(
    prefix="/api/admin/assistant", tags=["assistant"], dependencies=[Depends(require_admin)]
)
student = APIRouter(prefix="/api/me/assistant", tags=["assistant"])
meals_admin = APIRouter(
    prefix="/api/admin", tags=["assistant"], dependencies=[Depends(require_admin)]
)

COACH, STUDENT = AssistantSide.COACH, AssistantSide.STUDENT
_PING = 15.0  # seconds of silence after which a line keeps the connection open


# --- schemas ---


class Done(BaseModel):
    ok: bool = True
    message: str


class ToolView(BaseModel):
    title: str
    ok: bool


class OfferView(BaseModel):
    id: int
    title: str
    price: int


class MessageView(BaseModel):
    id: int
    at: datetime
    role: Literal["user", "assistant"]
    text: str
    photos: int = 0
    tools: list[ToolView] = []
    offer: OfferView | None = None
    rating: str | None = None


class CardView(BaseModel):
    title: str
    details: list[list[str]]


class ChatRow(BaseModel):
    id: int
    title: str
    at: datetime


class ChatView(ChatRow):
    messages: list[MessageView]
    pending: list[CardView]


class Heard(BaseModel):
    text: str


class RateIn(BaseModel):
    rating: Literal["good", "wrong", "incomplete", "misunderstood", "not_done"]
    text: str = Field(default="", max_length=300)


class DecideIn(BaseModel):
    approve: bool


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=notes.LONGEST)


class NoteView(BaseModel):
    id: int
    text: str
    date: str


class UsageView(BaseModel):
    questions: int
    tokens_in: int
    tokens_cached: int
    tokens_out: int


class ConfigView(BaseModel):
    ready: bool
    has_key: bool
    key_hint: str
    has_voice_key: bool
    voice_key_hint: str
    provider: str
    model: str
    student_model: str
    default_model: str
    default_student_model: str
    base_url: str
    name: str
    rules: str
    students: bool
    daily: int
    monthly: int
    coach_usage: UsageView
    student_usage: UsageView


class ConfigIn(BaseModel):
    provider: Literal["anthropic", "openai"]
    model: str = Field(default="", max_length=100)
    student_model: str = Field(default="", max_length=100)
    base_url: str = Field(default="", max_length=300)
    key: str | None = Field(default=None, max_length=500)  # None: as it is; empty: remove
    voice_key: str | None = Field(default=None, max_length=500)  # the same, for Gemini
    name: str = Field(default="", max_length=60)
    rules: str = Field(default="", max_length=3000)
    students: bool = False
    daily: int = Field(default=config.DAILY, ge=1, le=500)
    monthly: int = Field(default=config.MONTHLY, ge=1, le=1_000_000)


class CoachState(BaseModel):
    ready: bool
    hears: bool  # a recording can be sent to be written down
    name: str
    chats: list[ChatRow]


class MealView(BaseModel):
    id: int
    title: str
    date: str
    items: list[dict]
    kcal: int
    protein: int
    carbs: int
    fat: int


class Figures(BaseModel):
    kcal: int
    protein: int
    carbs: int
    fat: int


class DayView(BaseModel):
    meals: list[MealView]
    total: Figures
    target: Figures | None


class StudentState(BaseModel):
    open: bool
    hears: bool
    name: str
    left: int
    chats: list[ChatRow]
    day: DayView


# --- views ---


def _row(chat: AssistantChat) -> ChatRow:
    return ChatRow(id=chat.id, title=chat.title, at=clock.local_now(chat.updated_at))


def _message(db: Session, row: AssistantMessage, tools: list[dict]) -> MessageView:
    offered = row.shown.get("offer")
    product = db.get(Product, offered) if offered else None
    return MessageView(
        id=row.id, at=clock.local_now(row.created_at), role="user" if row.asked else "assistant",
        text=row.shown.get("text", "") if row.asked else engine.shown_text(db, row),
        photos=row.shown.get("photos", 0), rating=row.rating,
        tools=[ToolView(title=t["title"], ok=t["ok"]) for t in tools],
        offer=OfferView(id=product.id, title=product.title, price=product.price)
        if product and product.active else None,
    )


def _chat(db: Session, chat: AssistantChat) -> ChatView:
    """The talk as people read it: the work between a question and its answer is one line."""
    views: list[MessageView] = []
    tools: list[dict] = []
    for row in chat.messages:
        tools += row.shown.get("tools", [])
        calls = any(b["type"] != "text" for b in row.content)
        if row.asked or (row.role == "assistant" and not calls):
            views.append(_message(db, row, [] if row.asked else tools))
            tools = []
    return ChatView(
        **_row(chat).model_dump(), messages=views,
        pending=[CardView(title=p["title"], details=p["details"]) for p in chat.pending],
    )


def _meal(row: MealEntry) -> MealView:
    return MealView(
        id=row.id, title=row.title, date=format_jalali(row.eaten_on), items=row.items,
        **{key: round(getattr(row, key)) for key in meals.FIGURES},
    )


def _day(db: Session, person_id: int) -> DayView:
    rows = meals.of_day(db, person_id)
    return DayView(
        meals=[_meal(row) for row in rows], total=Figures(**meals.totals(rows)),
        target=meals.target(db, person_id),
    )


# --- an answer, line by line ---


def _line(event: dict) -> str:
    return json.dumps(event, ensure_ascii=False) + "\n"


def _stream(person_id: int, work: Callable[[Session, Person, engine.Send], None]):
    """Run `work` on its own thread and session, and pass on what it says.

    A closed page does not stop it: what was asked is finished and waits in the conversation.
    """
    events: queue.Queue[dict | None] = queue.Queue()

    def body() -> None:
        try:
            with engine.turn(person_id), SessionLocal() as db:
                work(db, db.get(Person, person_id), events.put)
            events.put({"type": "done"})
        except DomainError as exc:
            events.put({"type": "error", "message": str(exc)})
        except Exception:
            logger.exception("the assistant failed")
            events.put({"type": "error", "message": T.FAILED})
        finally:
            events.put(None)

    def lines() -> Iterator[str]:
        tenancy.start_thread(body, "assistant")
        while True:
            try:
                event = events.get(timeout=_PING)
            except queue.Empty:
                yield _line({"type": "ping"})
                continue
            if event is None:
                return
            yield _line(event)

    return StreamingResponse(
        lines(), media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


def _photos(files: list[UploadFile]) -> list[bytes]:
    if len(files) > engine.MAX_PHOTOS:
        raise HTTPException(422, T.TOO_MANY_PHOTOS.format(n=engine.MAX_PHOTOS))
    return [file.file.read(engine.MAX_PHOTO_BYTES + 1) for file in files]


def _hear(db: Session, sound: UploadFile) -> Heard:
    return Heard(text=hearing.hear(db, sound.file.read(hearing.MAX_BYTES + 1)))


# --- the coach: talking ---


@admin.get("", response_model=CoachState, operation_id="assistant_state")
def coach_state(
    session: WebSession = Depends(require_admin), db: Session = Depends(get_db)
) -> CoachState:
    return CoachState(
        ready=ai.is_ready(db), hears=hearing.is_ready(db), name=config.name(db),
        chats=[_row(chat) for chat in engine.chats(db, session.person_id, COACH)],
    )


@admin.post("/ask", operation_id="assistant_ask")
def coach_ask(
    text: str = Form(default=""), chat_id: int | None = Form(default=None),
    photos: list[UploadFile] = File(default=[]), session: WebSession = Depends(require_admin),
) -> StreamingResponse:
    content, panel = _photos(photos), ApiPanel(session)
    return _stream(session.person_id, lambda db, person, send: engine.ask(
        db, person, COACH, chat_id, text, content, send, panel))


@admin.post("/voice", response_model=Heard, operation_id="assistant_voice")
def coach_voice(sound: UploadFile = File(), db: Session = Depends(get_db)) -> Heard:
    return _hear(db, sound)


@admin.get("/chats/{chat_id}", response_model=ChatView, operation_id="assistant_chat")
def coach_chat(
    chat_id: int, session: WebSession = Depends(require_admin), db: Session = Depends(get_db)
) -> ChatView:
    return _chat(db, engine.get(db, session.person_id, COACH, chat_id))


@admin.post("/chats/{chat_id}/decide", operation_id="assistant_decide")
def coach_decide(
    chat_id: int, body: DecideIn, session: WebSession = Depends(require_admin)
) -> StreamingResponse:
    panel = ApiPanel(session)
    return _stream(session.person_id, lambda db, person, send: engine.decide(
        db, person, COACH, chat_id, body.approve, send, panel))


@admin.delete("/chats/{chat_id}", response_model=Done, operation_id="assistant_chat_delete")
def coach_forget_chat(
    chat_id: int, session: WebSession = Depends(require_admin), db: Session = Depends(get_db)
) -> Done:
    engine.delete(db, session.person_id, COACH, chat_id)
    return Done(message=T.DONE)


@admin.post("/messages/{message_id}/rate", response_model=Done, operation_id="assistant_rate")
def coach_rate(
    message_id: int, body: RateIn, session: WebSession = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Done:
    engine.rate(db, session.person_id, COACH, message_id, body.rating, body.text)
    return Done(message=T.DONE)


# --- the coach: setting it up ---


def _usage(db: Session, side: AssistantSide) -> UsageView:
    asked, sent, cached, answered = config.usage(db, side)
    return UsageView(questions=asked, tokens_in=sent, tokens_cached=cached, tokens_out=answered)


@admin.get("/config", response_model=ConfigView, operation_id="assistant_config")
def get_config(db: Session = Depends(get_db)) -> ConfigView:
    key, voice_key = ai.key(db), hearing.key(db)
    return ConfigView(
        ready=ai.is_ready(db), has_key=bool(key), key_hint=key[-4:],
        has_voice_key=bool(voice_key), voice_key_hint=voice_key[-4:],
        provider=ai.provider_of(db), **ai.models_typed(db), default_model=ai.DEFAULT_MODEL,
        default_student_model=ai.DEFAULT_STUDENT_MODEL, base_url=ai.base_url_of(db),
        name=config.name(db), rules=config.rules(db), students=config.for_students(db),
        daily=config.daily(db), monthly=config.monthly(db),
        coach_usage=_usage(db, COACH), student_usage=_usage(db, STUDENT),
    )


@admin.put("/config", response_model=ConfigView, operation_id="assistant_config_save")
def save_config(body: ConfigIn, db: Session = Depends(get_db)) -> ConfigView:
    ai.set_service(db, body.provider, body.model, body.student_model, body.base_url)
    if body.key is not None:
        ai.set_key(db, body.key)
    if body.voice_key is not None:
        hearing.set_key(db, body.voice_key)
    config.save(
        db, name=body.name, rules=body.rules, students=body.students, daily=body.daily,
        monthly=body.monthly,
    )
    return get_config(db)


@admin.post("/config/test", response_model=Done, operation_id="assistant_config_test")
def test_config(db: Session = Depends(get_db)) -> Done:
    """One tiny question to each model, so a wrong key shows here and not in a talk."""
    ai.complete(db, T.TEST_SYSTEM, T.TEST_ASK)
    if ai.model_of(db, student=True) != ai.model_of(db):
        ai.complete(db, T.TEST_SYSTEM, T.TEST_ASK, student=True)
    if not hearing.is_ready(db):
        return Done(message=T.TEST_OK)
    hearing.check(db)
    return Done(message=T.TEST_BOTH_OK)


@admin.get("/notes", response_model=list[NoteView], operation_id="assistant_notes")
def list_notes(db: Session = Depends(get_db)) -> list[NoteView]:
    return [
        NoteView(id=n.id, text=n.text, date=format_jalali(clock.local_date(n.created_at)))
        for n in reversed(notes.list_all(db))
    ]


@admin.post("/notes", response_model=list[NoteView], operation_id="assistant_note_add")
def add_note(body: NoteIn, db: Session = Depends(get_db)) -> list[NoteView]:
    notes.add(db, body.text)
    return list_notes(db)


@admin.delete(
    "/notes/{note_id}", response_model=list[NoteView], operation_id="assistant_note_delete"
)
def delete_note(note_id: int, db: Session = Depends(get_db)) -> list[NoteView]:
    notes.delete(db, note_id)
    return list_notes(db)


# --- the coach: what a student ate ---


@meals_admin.get(
    "/students/{person_id}/meals", response_model=list[MealView], operation_id="student_meals",
    summary="وعده‌های ثبت‌شدهٔ یک ورزشکار",
)
def student_meals(
    person_id: int, days: int = 7, db: Session = Depends(get_db)
) -> list[MealView]:
    """Meals a student logged in the last `days` days (1 to 60), newest first, with estimates of
    calories and macros made from photos or descriptions."""
    person = persons_service.get(db, person_id)
    if person.role != Role.CLIENT:
        raise HTTPException(404, "موردی پیدا نشد")
    today = clock.today()
    first = today - timedelta(days=min(max(days, 1), 60) - 1)
    return [_meal(row) for row in meals.between(db, person.id, first, today)]


# --- the student ---


@student.get("", response_model=StudentState, operation_id="me_assistant")
def student_state(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> StudentState:
    return StudentState(
        open=engine.is_open(db, STUDENT), hears=hearing.is_ready(db), name=config.name(db),
        left=config.left_today(db, person.id),
        chats=[_row(chat) for chat in engine.chats(db, person.id, STUDENT, 10)],
        day=_day(db, person.id),
    )


@student.post("/ask", operation_id="me_assistant_ask")
def student_ask(
    text: str = Form(default=""), chat_id: int | None = Form(default=None),
    photos: list[UploadFile] = File(default=[]), person: Person = Depends(current_person),
) -> StreamingResponse:
    content = _photos(photos)
    return _stream(person.id, lambda db, me, send: engine.ask(
        db, me, STUDENT, chat_id, text, content, send))


@student.post("/voice", response_model=Heard, operation_id="me_assistant_voice")
def student_voice(
    sound: UploadFile = File(), person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Heard:
    engine.allow(db, person, STUDENT)
    if hearing.is_ready(db):
        hearing.count(person.id, config.daily(db))
    return _hear(db, sound)


@student.get("/chats/{chat_id}", response_model=ChatView, operation_id="me_assistant_chat")
def student_chat(
    chat_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> ChatView:
    return _chat(db, engine.get(db, person.id, STUDENT, chat_id))


@student.post("/chats/{chat_id}/decide", operation_id="me_assistant_decide")
def student_decide(
    chat_id: int, body: DecideIn, person: Person = Depends(current_person)
) -> StreamingResponse:
    return _stream(person.id, lambda db, me, send: engine.decide(
        db, me, STUDENT, chat_id, body.approve, send))


@student.delete(
    "/chats/{chat_id}", response_model=Done, operation_id="me_assistant_chat_delete"
)
def student_forget_chat(
    chat_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Done:
    engine.delete(db, person.id, STUDENT, chat_id)
    return Done(message=T.DONE)


@student.post(
    "/messages/{message_id}/rate", response_model=Done, operation_id="me_assistant_rate"
)
def student_rate(
    message_id: int, body: RateIn, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Done:
    engine.rate(db, person.id, STUDENT, message_id, body.rating, body.text)
    return Done(message=T.DONE)


@student.delete("/meals/{meal_id}", response_model=DayView, operation_id="me_meal_delete")
def delete_meal(
    meal_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> DayView:
    meals.delete(db, person.id, meal_id)
    return _day(db, person.id)
