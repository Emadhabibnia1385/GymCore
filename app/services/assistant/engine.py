"""A conversation with the assistant: ask the model, run what it calls, and repeat.

Every step is saved as it happens, so a closed page loses nothing. A call that needs the
person's word is not run: it is stored, shown as a card, and `decide` runs exactly what was
stored, once. The system text goes from what never changes to what changes daily, because the
provider keeps what a request begins with and reads it again for a fraction of the price.
"""

from __future__ import annotations

import base64
import hashlib
import io
import logging
import re
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import delete as sql_delete
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.copy import assistant_texts as T
from app.core import clock, tenancy
from app.core.exceptions import (
    ConflictError,
    NotFoundError,
    UnavailableError,
    ValidationError,
)
from app.models import (
    AssistantChat,
    AssistantKept,
    AssistantMessage,
    AssistantSide,
    AssistantUsage,
    Person,
    Product,
)
from app.models.setting import KEY_COACH_NAME
from app.services import ai
from app.services import settings as settings_service
from app.services.assistant import coach_tools, config, notes, student_tools
from app.services.assistant.tools import Call, Tool

logger = logging.getLogger(__name__)

Send = Callable[[dict], None]

MAX_ASK = 4000
MAX_PHOTOS = 6
MAX_PHOTO_BYTES = 8 * 1024 * 1024
_PHOTO_SIDE = 1280
_MAX_PIXELS = 50_000_000
_STEPS = {AssistantSide.COACH: 16, AssistantSide.STUDENT: 8}
_HISTORY = {AssistantSide.COACH: 160_000, AssistantSide.STUDENT: 40_000}  # characters
_RESULT = 24_000  # characters: every later step reads a result again
_KEPT_DAYS = 180
_COPY = Path(__file__).resolve().parents[2] / "copy"
_SIGN = re.compile(r"\[\[[A-Z]+(\d*)\]\]")
_QUOTE = "<<<STUDENT_MESSAGE>>>"


# --- one answer at a time for each person ---

_busy: set[tuple] = set()
_lock = threading.Lock()


@contextmanager
def turn(person_id: int):
    who = tenancy.key(person_id)
    with _lock:
        if who in _busy:
            raise ConflictError(T.ONE_AT_A_TIME)
        _busy.add(who)
    try:
        yield
    finally:
        with _lock:
            _busy.discard(who)


# --- conversations ---


def chats(db: Session, person_id: int, side: AssistantSide, limit: int = 30) -> list[AssistantChat]:
    return list(db.scalars(
        select(AssistantChat).where(
            AssistantChat.person_id == person_id, AssistantChat.side == side
        ).order_by(AssistantChat.updated_at.desc(), AssistantChat.id.desc()).limit(limit)
    ))


def get(db: Session, person_id: int, side: AssistantSide, chat_id: int) -> AssistantChat:
    chat = db.get(AssistantChat, chat_id)
    if chat is None or chat.person_id != person_id or chat.side != side:
        raise NotFoundError(T.CHAT_NOT_FOUND)
    return chat


def delete(db: Session, person_id: int, side: AssistantSide, chat_id: int) -> None:
    chat = get(db, person_id, side, chat_id)
    with _lock:
        for row in chat.messages:
            _pictures.pop(tenancy.key(row.id), None)
    db.delete(chat)
    db.commit()


def rate(
    db: Session, person_id: int, side: AssistantSide, message_id: int, rating: str, text: str
) -> None:
    """👍, or 👎 with its reason. What the coach writes under a wrong answer is remembered."""
    row = db.get(AssistantMessage, message_id)
    if row is None or row.role != "assistant":
        raise NotFoundError(T.MESSAGE_NOT_FOUND)
    chat = get(db, person_id, side, row.chat_id)
    if text.strip() and side == AssistantSide.COACH and rating != "good":
        asked = next((m for m in reversed(chat.messages) if m.asked and m.id < row.id), None)
        about = asked.shown.get("text", "")[:80] if asked else ""
        notes.add(db, T.CORRECTION.format(ask=about, text=text.strip()))
    row.rating = rating
    db.commit()


def shown_text(db: Session, message: AssistantMessage) -> str:
    """An answer as the person reads it: today's prices in, every other sign out."""
    text = "".join(b["text"] for b in message.content if b["type"] == "text")
    return finish(db, text)


def finish(db: Session, text: str) -> str:
    if "[[OFF]]" in text:
        return T.OFF_TOPIC.format(name=config.name(db))

    def put(sign: re.Match) -> str:
        product = db.get(Product, int(sign[1])) if sign[0].startswith("[[P") and sign[1] else None
        return f"{product.price:,} تومان" if product else ""

    return _SIGN.sub(put, text).strip()


# --- photos ---


def photo(content: bytes) -> dict:
    """An upload as the model gets it: upright, small, and without where it was taken."""
    if len(content) > MAX_PHOTO_BYTES:
        raise ValidationError(T.PHOTO_BIG)
    try:
        with Image.open(io.BytesIO(content), formats=("PNG", "JPEG", "WEBP")) as image:
            if image.width * image.height > _MAX_PIXELS:
                raise ValidationError(T.PHOTO_BIG)
            upright = ImageOps.exif_transpose(image).convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValidationError(T.PHOTO_BAD) from exc
    upright.thumbnail((_PHOTO_SIDE, _PHOTO_SIDE), Image.Resampling.LANCZOS)
    clean = io.BytesIO()
    upright.info.clear()
    upright.save(clean, "JPEG", quality=85)
    data = base64.b64encode(clean.getvalue()).decode()
    return {
        "type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}
    }


# A question often follows its picture. Only in memory, for the last few messages, never on disk.
_PHOTO_SECONDS = 600
_MOST_KEPT = 30  # messages with pictures, in this process
_MOST_AGAIN = 12  # pictures sent again with one question
_pictures: dict[tuple, tuple[float, list[dict]]] = {}


def _keep_photos(message_id: int, images: list[dict]) -> None:
    now = time.monotonic()
    with _lock:
        _pictures[tenancy.key(message_id)] = (now, images)
        for old in list(_pictures)[:-_MOST_KEPT]:
            del _pictures[old]
        for old in [k for k, (at, _) in _pictures.items() if now - at > _PHOTO_SECONDS]:
            del _pictures[old]


def _photos_of(message_id: int) -> list[dict]:
    with _lock:
        at, images = _pictures.get(tenancy.key(message_id), (0.0, []))
    return images if images and time.monotonic() - at <= _PHOTO_SECONDS else []


# --- what the model is told ---


@lru_cache
def _rules(side: AssistantSide) -> str:
    return (_COPY / f"assistant_{side.value.lower()}.md").read_text(encoding="utf-8")


def _who(db: Session) -> str:
    parts = [T.WHO.format(
        name=config.name(db), gym=config.gym(db),
        coach=settings_service.get_value(db, KEY_COACH_NAME),
    )]
    if config.rules(db):
        parts.append(T.COACH_RULES.format(text=config.rules(db)))
    return "\n\n".join(parts)


def _system(
    db: Session, person: Person, side: AssistantSide, panel: coach_tools.Panel | None
) -> list[str]:
    """From the most lasting to the least; what is this person's or today's is the last part."""
    if side == AssistantSide.STUDENT:
        has = student_tools.has_program(db, person.id)
        return [
            _rules(side), _who(db),
            f"{T.HAS_PROGRAM if has else T.NO_PROGRAM}\n{student_tools.today_line()}",
        ]
    learned = notes.list_all(db)
    lines = "\n".join(f"- {row.id}. {row.text}" for row in learned)
    return [
        f"{_rules(side)}\n{coach_tools.catalog(panel)}",
        "\n\n".join([_who(db), *([T.NOTES.format(lines=lines)] if learned else [])]),
        student_tools.today_line(),
    ]


def _history(chat: AssistantChat) -> list[dict]:
    """The turns that fit, from a question on; a photo that is gone leaves a word. The rules about
    pictures stand beside them, so what is shared by every request stays the same bytes.

    What is too much goes half a window at a time: dropping a little on every turn would change
    how each request begins, and the provider could reuse nothing."""
    most = _HISTORY[chat.side]
    sizes = [len(str(row.content)) for row in chat.messages]
    over, half = sum(sizes) - most, most // 2
    drop, start = -(-over // half) * half if over > 0 else 0, 0
    questions = [i for i, row in enumerate(chat.messages) if row.asked]
    if drop:
        start = next((i for i in questions if sum(sizes[:i]) >= drop), questions[-1])
    shown = chat.messages[start:]
    seen: dict[int, list[dict]] = {}  # by place in `shown`
    room = _MOST_AGAIN
    for i, row in reversed(list(enumerate(shown))):
        images = _photos_of(row.id) if row.shown.get("photos") else []
        if images and len(images) <= room:
            seen[i] = images
            room -= len(images)
    turns = []
    for i, row in enumerate(shown):
        content = list(row.content)
        if i in seen:
            content = [*seen[i], *content, {"type": "text", "text": T.PHOTO_RULES}]
        elif row.shown.get("photos"):
            content.append({"type": "text", "text": T.PHOTO_GONE.format(n=row.shown["photos"])})
        turns.append({"role": row.role, "content": content})
    return turns


def _has_outside(chat: AssistantChat) -> bool:
    """A picture or a forwarded message: others may have written what is in it."""
    return any(row.shown.get("photos") or row.shown.get("outside") for row in chat.messages)


def _operations(chat: AssistantChat) -> list[str]:
    return [
        str(block["input"].get("name")) for row in chat.messages for block in row.content
        if block["type"] == "tool_use" and block["name"] == "call_operation"
    ]


# --- answers with nothing personal in them ---


_PLAIN_MARKS = str.maketrans(dict.fromkeys(".،,؛;:!؟?\u200c", " "))


def _loosened(text: str) -> str:
    """One question typed two ways. Only listed marks go: a sign the model reads and a person does
    not see must stay in the key, or a hidden sentence could plant the answer everyone gets."""
    text = text.translate(str.maketrans("يك", "یک")).translate(_PLAIN_MARKS)
    return re.sub(" +", " ", text).strip()


def _kept_key(db: Session, person: Person, model: str, system: list[str], text: str) -> str:
    """Everything the model would see but today's date, with the question's spelling loosened."""
    has = str(student_tools.has_program(db, person.id))
    parts = (model, *system[:-1], has, student_tools.banks(db), _loosened(text))
    return hashlib.sha256("\x00".join(parts).encode()).hexdigest()


# --- talking ---


def is_open(db: Session, side: AssistantSide) -> bool:
    return ai.is_ready(db) and (side == AssistantSide.COACH or config.for_students(db))


def _connect(db: Session, side: AssistantSide) -> ai.Connection:
    to = ai.connection(db, student=side == AssistantSide.STUDENT)
    if to is None:
        raise UnavailableError(T.NOT_READY)
    return to


def allow(db: Session, person: Person, side: AssistantSide) -> None:
    if side == AssistantSide.COACH:
        return
    if not config.for_students(db):
        raise UnavailableError(T.CLOSED)
    if config.left_today(db, person.id) <= 0:
        raise UnavailableError(T.DAILY_DONE)
    if config.usage(db, side)[0] >= config.monthly(db):
        raise UnavailableError(T.MONTHLY_DONE)


def ask(
    db: Session, person: Person, side: AssistantSide, chat_id: int | None, text: str,
    photos: list[bytes], send: Send, panel: coach_tools.Panel | None = None, *,
    heard: bool = False, outside: bool = False,
) -> None:
    """Answer a new message. What cannot be answered raises before anything is written.

    `heard`: a machine wrote the text down from a voice nobody read again. `outside`: the person
    passed on what someone else wrote."""
    text = text.strip()
    if not text and not photos:
        raise ValidationError(T.SAY_SOMETHING)
    if len(text) > MAX_ASK:
        raise ValidationError(T.TOO_LONG_ASK.format(n=MAX_ASK))
    if len(photos) > MAX_PHOTOS:
        raise ValidationError(T.TOO_MANY_PHOTOS.format(n=MAX_PHOTOS))
    allow(db, person, side)
    to = _connect(db, side)
    images = [photo(content) for content in photos]
    if chat_id is None:
        chat = AssistantChat(
            person_id=person.id, side=side, title=(text or T.PHOTO_TITLE)[:60], pending=[]
        )
        db.add(chat)
    else:
        chat = get(db, person.id, side, chat_id)
    is_first = not chat.messages
    words = text or T.PHOTO_TITLE
    if side == AssistantSide.STUDENT:
        words = f"{_QUOTE}\n{words.replace(_QUOTE, '')}\n{_QUOTE}"
    if heard:
        words = T.HEARD.format(text=words)
    if outside:
        words = T.FORWARDED.format(text=words)
    if chat.pending:  # going on without pressing is a no
        words = f"{T.DECLINED.format(titles=_titles(chat))}\n\n{words}"
        chat.pending = []
    asked = AssistantMessage(
        role="user", asked=True, content=[{"type": "text", "text": words}],
        shown={
            "text": T.SPOKEN.format(text=text) if heard else text, "photos": len(images),
            **({"outside": True} if outside else {}),
        },
    )
    chat.messages.append(asked)
    chat.updated_at = datetime.now(UTC)
    db.commit()
    if images:
        _keep_photos(asked.id, images)
    send({"type": "chat", "id": chat.id})

    system = _system(db, person, side, panel)
    key = None
    if side == AssistantSide.STUDENT and is_first and not images:
        key = _kept_key(db, person, to.model, system, text)
        kept = db.get(AssistantKept, key)
        if kept is not None:
            chat.messages.append(AssistantMessage(
                role="assistant", content=[{"type": "text", "text": kept.text}],
                shown={"offer": kept.offer} if kept.offer else {},
            ))
            db.add(AssistantUsage(person_id=person.id, side=side, day=clock.today()))
            db.commit()
            send({"type": "text", "text": finish(db, kept.text)})
            return
    _run(db, person, chat, to, system, send, panel, key)


def _titles(chat: AssistantChat) -> str:
    return "، ".join(row["title"] for row in chat.pending)


def decide(
    db: Session, person: Person, side: AssistantSide, chat_id: int, approve: bool, send: Send,
    panel: coach_tools.Panel | None = None,
) -> None:
    """The person's press on a card: run what was stored, or drop it, and let the model go on."""
    chat = get(db, person.id, side, chat_id)
    if not chat.pending:
        raise ConflictError(T.NOTHING_PENDING)
    to = _connect(db, side)
    waiting, titles = chat.pending, _titles(chat)
    chat.pending = []  # first: a second press finds nothing, whatever happens below
    db.commit()
    done = []
    if approve:
        tools = {tool.name: tool for tool in _tools(db, person, chat, panel)}
        results = []
        for row in waiting:
            send({"type": "tool", "title": row["title"]})
            outcome = student_tools.safely(tools[row["name"]], row["arguments"])
            results.append(f"{row['title']}: {'ok' if outcome.ok else 'failed'}\n"
                           f"{outcome.text[:_RESULT]}")
            done.append({"title": row["title"], "ok": outcome.ok})
        note = T.CONFIRMED.format(result="\n\n".join(results))
    else:
        note = T.DECLINED.format(titles=titles)
    chat.messages.append(AssistantMessage(
        role="user", content=[{"type": "text", "text": note}],
        shown={"tools": done} if approve else {"declined": titles},
    ))
    chat.updated_at = datetime.now(UTC)
    db.commit()
    _run(db, person, chat, to, _system(db, person, side, panel), send, panel, None)


def _tools(
    db: Session, person: Person, chat: AssistantChat, panel: coach_tools.Panel | None
) -> list[Tool]:
    if chat.side == AssistantSide.STUDENT:
        return student_tools.build(db, person)
    return coach_tools.build(db, panel, _operations(chat), _has_outside(chat))


def _run(
    db: Session, person: Person, chat: AssistantChat, to: ai.Connection, system: list[str],
    send: Send, panel: coach_tools.Panel | None, key: str | None,
) -> None:
    side = chat.side
    tools = {tool.name: tool for tool in _tools(db, person, chat, panel)}
    offered = [tool.for_model() for tool in tools.values()]
    messages = _history(chat)
    spent = AssistantUsage(
        person_id=person.id, side=side, day=clock.today(), tokens_in=0, tokens_cached=0,
        tokens_out=0,
    )
    db.add(spent)
    db.commit()
    # A student's answer holds signs to fill in, so it is shown whole.
    live = (lambda text: send({"type": "text", "text": text})) \
        if side == AssistantSide.COACH else (lambda text: None)
    personal, offer = False, None
    for _ in range(_STEPS[side]):
        reply = ai.ask(to, system, messages, offered, live)
        spent.tokens_in += reply.tokens_in
        spent.tokens_cached += reply.tokens_cached
        spent.tokens_out += reply.tokens_out
        words = [b for b in reply.content if b["type"] == "text" and b["text"].strip()]
        if side == AssistantSide.STUDENT and words:
            send({"type": "text", "text": finish(db, reply.text)})
        if reply.done:
            if words:
                text_only = [{"type": "text", "text": b["text"]} for b in words]
                chat.messages.append(AssistantMessage(
                    role="assistant", content=text_only, shown={"offer": offer} if offer else {},
                ))
            db.commit()
            if reply.problem:
                raise UnavailableError(reply.problem)
            if not words:
                raise UnavailableError(T.NO_ANSWER)
            if key and not personal and not chat.pending:
                _keep(db, key, reply.text, offer)
            return
        results, ran = [], []
        for call in reply.calls:  # in order: a later write often depends on an earlier one
            result, mark = _one(tools, call, chat, send)
            results.append(result["block"])
            if mark:
                ran.append(mark)
            personal = personal or result["personal"]
            offer = result["offer"] or offer
        calls = [
            {"type": "text", "text": b["text"]} if b["type"] == "text" else
            {key_: b[key_] for key_ in ("type", "id", "name", "input")}
            for b in reply.content if b["type"] == "tool_use" or b in words
        ]
        chat.messages.append(AssistantMessage(
            role="assistant", content=calls, shown={"tools": ran}))
        chat.messages.append(AssistantMessage(role="user", content=results, shown={}))
        db.commit()
        messages += [
            {"role": "assistant", "content": reply.content}, {"role": "user", "content": results}
        ]
    raise UnavailableError(T.TOO_MANY_STEPS)


def _one(
    tools: dict[str, Tool], call: dict, chat: AssistantChat, send: Send
) -> tuple[dict, dict | None]:
    """Run one call, or hold it for the person's word."""
    tool = tools.get(call["name"])
    given = call["input"] if isinstance(call["input"], dict) else {}
    mark = None
    offer, personal = None, True
    if tool is None:
        ok, text = False, "No such tool."
    else:
        look: Call = tool.look(given)
        if look.asks_first:
            chat.pending = [*chat.pending, {
                "name": tool.name, "arguments": given, "title": look.title,
                "details": look.details,
            }]
            ok, text = True, T.NEEDS_YES
        else:
            send({"type": "tool", "title": look.title})
            outcome = student_tools.safely(tool, given)
            ok, offer, personal = outcome.ok, outcome.offer, outcome.personal
            text = outcome.text
            if len(text) > _RESULT:
                text = text[:_RESULT] + T.CLIPPED
            mark = {"title": look.title, "ok": ok, "writes": look.writes}
    block = {"type": "tool_result", "tool_use_id": call["id"], "content": text}
    if not ok:
        block["is_error"] = True
    return {"block": block, "personal": personal, "offer": offer}, mark


def _keep(db: Session, key: str, text: str, offer: int | None) -> None:
    db.execute(sql_delete(AssistantKept).where(
        AssistantKept.created_at < datetime.now(UTC) - timedelta(days=_KEPT_DAYS)
    ))
    db.merge(AssistantKept(key=key, text=text, offer=offer))
    db.commit()
