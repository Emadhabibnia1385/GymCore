"""The assistant in the bots: the same talk as in the panel, by text, voice and picture.

Whoever writes, says or shows something outside a menu's own steps is asking the assistant, if it
is open to them. An answer takes seconds to minutes, so it is made on a thread of its own and the
bot goes on serving everyone else. One chat has one such thread: what arrives meanwhile waits, and
an album, which comes as a message for each picture, becomes one question.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.bots.common import callbacks as cb
from app.bots.common import client_flow, keyboards
from app.bots.common.client import BotApiError
from app.bots.common.context import BotContext
from app.copy import assistant_texts as T
from app.copy import texts
from app.core import tenancy
from app.core.config import get_settings
from app.core.exceptions import DomainError, UnavailableError, ValidationError
from app.db.session import session_scope
from app.models import (
    AssistantChat,
    AssistantMessage,
    AssistantSide,
    Person,
    Platform,
    Product,
    WebSession,
)
from app.services import auth, hearing
from app.services.assistant import config, engine

logger = logging.getLogger(__name__)

GATHER = 2.0  # seconds without another message, after a picture
_SAME_TALK = 6 * 3600  # seconds; a question after that starts a new conversation


def side_of(is_admin: bool) -> AssistantSide:
    return AssistantSide.COACH if is_admin else AssistantSide.STUDENT


def is_open(db: Session, is_admin: bool) -> bool:
    access = tenancy.current().access
    allowed = access == tenancy.OPEN if is_admin else access != tenancy.CLOSED
    return allowed and engine.is_open(db, side_of(is_admin))


def _picture(message: dict) -> dict | None:
    if message.get("photo"):
        sizes = message["photo"]  # one picture, from small to large
        fitting = [p for p in sizes if max(p.get("width", 0), p.get("height", 0)) <= 1600]
        return (fitting or sizes)[-1]
    document = message.get("document") or {}
    return document if (document.get("mime_type") or "").startswith("image/") else None


def _recording(message: dict) -> dict | None:
    return message.get("voice") or message.get("audio")


def is_question(message: dict) -> bool:
    """Something said to the assistant, not a command, a contact or a sticker."""
    text = (message.get("text") or "").strip()
    if text:
        return not text.startswith("/")
    files = ("photo", "voice", "audio", "document", "video", "video_note")
    return any(message.get(name) for name in files)


@dataclass
class _Press:
    """A card's button: which card, by the last message of its conversation then."""

    talk: int
    last: int
    approve: bool


@dataclass
class _Work:
    chat_id: object
    user_id: str
    person_id: int
    waiting: deque = field(default_factory=deque)
    seen: int = 0  # how many of an album had come at the last look


class AssistantTalk:
    def __init__(self, ctx: BotContext):
        self.ctx = ctx
        self._lock = threading.Lock()
        self._working: dict[str, _Work] = {}
        self._talks: dict[str, tuple[int, float]] = {}  # the conversation each chat is in

    # --- in ---

    def take(self, chat_id: object, user_id: str, person: Person, item: dict | _Press) -> None:
        with self._lock:
            work = self._working.get(str(chat_id))
            if work is not None:
                work.waiting.append(item)
                return
            work = _Work(chat_id, user_id, person.id, deque([item]))
            self._working[str(chat_id)] = work
        tenancy.start_thread(lambda: self._run(work), "bot-assistant")

    def button(
        self, db: Session, chat_id: object, user_id: str, person: Person, rest: str | None
    ) -> None:
        action, _, args = (rest or "").partition(cb.SEP)
        is_admin = auth.is_admin(db, self.ctx.platform, user_id)
        if action == "menu":  # a new message: the answer above it stays
            client_flow.show_menu(self.ctx, db, chat_id, user_id, person)
        elif not is_open(db, is_admin):
            self.ctx.send(chat_id, T.CLOSED, keyboards.back_to_menu())
        elif action == "new":
            self._talks.pop(str(chat_id), None)
            self._say(chat_id, T.NEW_TALK)
        elif action in ("yes", "no"):
            talk, _, last = args.partition(cb.SEP)
            press = _Press(cb.parse_int(talk) or 0, cb.parse_int(last) or 0, action == "yes")
            self.take(chat_id, user_id, person, press)
        else:
            hello = T.BOT_HELLO_COACH if is_admin else T.BOT_HELLO_STUDENT
            voice = T.BOT_HELLO_VOICE if hearing.is_ready(db) else ""
            self._say(chat_id, hello.format(name=config.name(db), voice=voice))

    # --- one chat's thread ---

    def _next(self, work: _Work) -> list[dict] | _Press | None:
        """What belongs to one question, or a press; None when nothing waits any more."""
        while True:
            with self._lock:
                items = work.waiting
                if not items:
                    del self._working[str(work.chat_id)]
                    return None
                if isinstance(items[0], _Press):
                    return items.popleft()
                batch = []
                for item in items:
                    if isinstance(item, _Press):
                        break
                    batch.append(item)
                if not any(_picture(m) for m in batch) or len(batch) == work.seen:
                    for _ in batch:
                        items.popleft()
                    work.seen = 0
                    # An album does not always arrive in its own order.
                    return sorted(batch, key=lambda m: m.get("message_id") or 0)
                work.seen = len(batch)
            time.sleep(GATHER)

    def _run(self, work: _Work) -> None:
        while (item := self._next(work)) is not None:
            try:
                with engine.turn(work.person_id), session_scope() as db:
                    self._do(db, work, item)
            except DomainError as exc:
                self._tell(work.chat_id, str(exc))
            except Exception:
                logger.exception("the assistant failed in the bot")
                self._tell(work.chat_id, T.FAILED)

    def _do(self, db: Session, work: _Work, item: list[dict] | _Press) -> None:
        person = db.get(Person, work.person_id)
        # Asked again here: a role or a switch may have changed since the message came.
        is_admin = auth.is_admin(db, self.ctx.platform, work.user_id)
        if person is None or not is_open(db, is_admin):
            raise UnavailableError(T.CLOSED)
        side, panel = side_of(is_admin), self._panel(person, work.user_id) if is_admin else None
        self._typing(work.chat_id)
        if isinstance(item, _Press):
            self._decide(db, work, person, side, panel, item)
            return
        engine.allow(db, person, side)  # before anything is downloaded or heard
        text, photos, heard, first = self._open(db, work, item, is_admin)
        talk = self._talk(db, work, person, side)
        last = self._last_id(db, talk)

        def send(event: dict) -> None:
            nonlocal talk
            if event["type"] == "chat":
                talk = event["id"]
            self._typing(work.chat_id, event)

        problem = None
        try:
            engine.ask(
                db, person, side, talk, text, photos, send, panel, heard=heard,
                outside=any(m.get("forward_origin") or m.get("forward_date") for m in item),
            )
        except DomainError as exc:
            problem = str(exc)
        self._answer(db, work, talk, last, problem, first)

    def _panel(self, person: Person, user_id: str):
        # Here, not above: the operations are read from the whole API, which only this needs.
        from app.api import main  # noqa: F401
        from app.api.assistant_panel import ApiPanel

        is_telegram = self.ctx.platform == Platform.TELEGRAM
        return ApiPanel(WebSession(
            person_id=person.id, telegram_user_id=user_id if is_telegram else None
        ))

    def _talk(
        self, db: Session, work: _Work, person: Person, side: AssistantSide
    ) -> int | None:
        talk, at = self._talks.get(str(work.chat_id), (0, 0.0))
        chat = db.get(AssistantChat, talk) if time.monotonic() - at <= _SAME_TALK else None
        fits = chat is not None and chat.person_id == person.id and chat.side == side
        return talk if fits else None

    @staticmethod
    def _last_id(db: Session, talk: int | None) -> int:
        chat = db.get(AssistantChat, talk) if talk else None
        return chat.messages[-1].id if chat and chat.messages else 0

    # --- opening what was sent ---

    def _fetch(self, file: dict, most: int, too_big: str) -> bytes:
        if (file.get("file_size") or 0) > most:
            raise ValidationError(too_big)
        try:
            path = self.ctx.client.get_file(file["file_id"])["file_path"]
            return self.ctx.client.download_file(path)
        except (BotApiError, KeyError, TypeError):
            raise UnavailableError(T.BOT_NOT_OPENED) from None

    def _open(
        self, db: Session, work: _Work, messages: list[dict], is_admin: bool
    ) -> tuple[str, list[bytes], bool, str]:
        """The words, the pictures, whether a machine wrote words down, and a line for the person.
        When one thing of several cannot be read, the rest is still answered."""
        said, photos, heard, problems = [], [], [], []
        pictures = [p for m in messages if (p := _picture(m))]
        for message in messages:
            words = (message.get("text") or message.get("caption") or "").strip()
            if words:
                said.append(words)
            sound = _recording(message)
            try:
                if sound:
                    if (sound.get("duration") or 0) > hearing.MAX_SECONDS:
                        raise ValidationError(T.VOICE_LONG)
                    if not hearing.is_ready(db):
                        raise UnavailableError(T.VOICE_OFF)
                    if not is_admin:
                        hearing.count(work.person_id, config.daily(db))
                    text = hearing.hear(db, self._fetch(sound, hearing.MAX_BYTES, T.VOICE_LONG))
                    heard.append(text)
                    said.append(text)
                elif not _picture(message) and not message.get("text"):
                    voice = T.BOT_UNREAD_VOICE if hearing.is_ready(db) else ""
                    raise ValidationError(T.BOT_UNREAD.format(voice=voice))
            except DomainError as exc:
                problems.append(str(exc))
        for picture in pictures[:engine.MAX_PHOTOS]:
            try:
                content = self._fetch(picture, engine.MAX_PHOTO_BYTES, T.PHOTO_BIG)
                engine.photo(content)  # a wrong one is told here, and the others still go
                photos.append(content)
            except DomainError as exc:
                problems.append(str(exc))
        if len(pictures) > engine.MAX_PHOTOS:
            problems.append(T.BOT_FIRST_PHOTOS.format(n=engine.MAX_PHOTOS))
        first = "\n".join(dict.fromkeys(problems))
        if not said and not photos:
            raise ValidationError(first or T.SAY_SOMETHING)
        if heard:  # at once, so a name heard wrong is seen
            self._tell(work.chat_id, T.BOT_HEARD.format(text="\n".join(heard)), quiet=True)
        return "\n".join(said), photos, bool(heard), first

    # --- out ---

    def _decide(self, db, work: _Work, person: Person, side, panel, press: _Press) -> None:
        chat = engine.get(db, person.id, side, press.talk)
        if not chat.pending or self._last_id(db, chat.id) != press.last:
            raise ValidationError(T.BOT_OLD_CARD)
        problem = None
        try:
            engine.decide(
                db, person, side, chat.id, press.approve,
                lambda event: self._typing(work.chat_id, event), panel,
            )
        except DomainError as exc:
            problem = str(exc)
        self._answer(db, work, chat.id, press.last, problem)

    def _answer(
        self, db: Session, work: _Work, talk: int | None, after: int, problem: str | None,
        first: str = "",
    ) -> None:
        chat = db.get(AssistantChat, talk) if talk else None
        if chat is None:
            raise UnavailableError(problem or T.FAILED)
        db.refresh(chat)
        self._talks[str(work.chat_id)] = (chat.id, time.monotonic())
        answer: AssistantMessage | None = next((
            m for m in reversed(chat.messages)
            if m.id > after and m.role == "assistant"
            and all(b["type"] == "text" for b in m.content)
        ), None)
        parts = [first, engine.shown_text(db, answer) if answer else "", problem or ""]
        rows = []
        if answer is not None and answer.shown.get("offer"):
            product = db.get(Product, answer.shown["offer"])
            url = f"{get_settings().app_base_url}/order?product={answer.shown['offer']}"
            if product and product.active and keyboards.is_button_url(url):
                rows.append([keyboards.url_button(product.title, url, keyboards.STYLE_PRIMARY)])
        if chat.pending:
            for card in chat.pending:
                lines = [T.BOT_CARD.format(title=card["title"])]
                lines += [f"{label}: {value}" for label, value in card["details"]]
                parts.append("\n".join(lines))
            mark = (chat.id, chat.messages[-1].id)
            rows.append([
                keyboards.button(T.BTN_YES, cb.assistant("yes", *mark), keyboards.STYLE_SUCCESS),
                keyboards.button(T.BTN_NO, cb.assistant("no", *mark), keyboards.STYLE_DANGER),
            ])
        self._say(work.chat_id, "\n\n".join(p for p in parts if p) or T.NO_ANSWER, rows)

    def _say(self, chat_id: object, text: str, rows: list[list[dict]] | None = None) -> None:
        """A message that stays in the chat, with the ways on under its last piece."""
        *before, last = client_flow.chunks(text)
        for piece in before:
            self.ctx.send(chat_id, piece, track=False)
        self.ctx.send(chat_id, last, {"inline_keyboard": [*(rows or []), [
            keyboards.button(T.BTN_NEW_TALK, cb.assistant("new")),
            keyboards.button(texts.BTN_HOME, cb.assistant("menu")),
        ]]}, track=False)

    def _tell(self, chat_id: object, text: str, quiet: bool = False) -> None:
        try:
            if quiet:
                for piece in client_flow.chunks(text):
                    self.ctx.send(chat_id, piece, track=False)
            else:
                self._say(chat_id, text)
        except BotApiError:
            logger.warning("the assistant could not reach a chat")

    def _typing(self, chat_id: object, event: dict | None = None) -> None:
        if event is not None and event["type"] != "tool":
            return
        try:
            self.ctx.client.call("sendChatAction", {"chat_id": chat_id, "action": "typing"})
        except BotApiError:
            pass
