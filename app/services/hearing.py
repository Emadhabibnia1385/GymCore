"""A voice into text, with Gemini Transcribe and the coach's own key: Claude takes no sound.

What was said becomes an ordinary question; from there on nothing knows it was a voice but the
label beside it. The sound itself is never kept.
"""

from __future__ import annotations

import base64
import logging
import threading

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.copy import assistant_texts as T
from app.core import clock, secret_box, tenancy
from app.core.config import get_settings
from app.core.exceptions import UnavailableError, ValidationError
from app.models import ClassType, Product
from app.models.setting import KEY_GEMINI_KEY, KEY_GYM_NAME
from app.services import settings as settings_service

logger = logging.getLogger(__name__)

MODEL = "gemini-transcribe-1"
MAX_BYTES = 10 * 1024 * 1024
MAX_SECONDS = 5 * 60
_TIMEOUT = 90.0
_MOST_WORDS = 100  # it hears short lists best
_PURPOSE = "gemini-key"


def key(db: Session) -> str:
    return secret_box.open_sealed(settings_service.get_value(db, KEY_GEMINI_KEY), _PURPOSE)


def set_key(db: Session, value: str) -> None:
    value = value.strip()
    if value and not (8 <= len(value) <= 500 and value.isascii() and value.isprintable()):
        raise ValidationError(T.BAD_KEY)
    settings_service.set_value(db, KEY_GEMINI_KEY, secret_box.seal(value, _PURPOSE))


def is_ready(db: Session) -> bool:
    return bool(key(db))


def kind(sound: bytes) -> str | None:
    """What a recording is, by its first bytes: a name or a type somebody sent proves nothing."""
    if sound[4:8] == b"ftyp":
        return "audio/m4a"
    if sound[:4] == b"RIFF" and sound[8:12] == b"WAVE":
        return "audio/wav"
    for start, name in (
        (b"OggS", "audio/ogg"), (b"ID3", "audio/mp3"), (b"fLaC", "audio/flac"),
        (b"\x1a\x45\xdf\xa3", "audio/webm"),  # what Chrome and Firefox record
    ):
        if sound.startswith(start):
            return name
    if len(sound) > 1 and sound[0] == 0xFF:
        if sound[1] & 0xF6 == 0xF0:
            return "audio/aac"
        if sound[1] & 0xE0 == 0xE0:
            return "audio/mp3"
    return None


def words(db: Session) -> list[str]:
    """The gym's own names, which a machine hears wrong first. Never an athlete's name: the list
    goes to another company."""
    found = [settings_service.get_value(db, KEY_GYM_NAME)]
    for table in (ClassType, Product):
        found += db.scalars(
            select(table.title).where(table.active.is_(True)).order_by(table.id).limit(_MOST_WORDS)
        )
    return list(dict.fromkeys(word.strip() for word in found if word.strip()))[:_MOST_WORDS]


def _ask(secret: str, path: str, body: dict | None = None) -> dict:
    """The key goes in a header: an address ends up in logs."""
    url = f"{get_settings().gemini_base.rstrip('/')}/v1beta/models/{path}"
    try:
        answer = httpx.request(
            "POST" if body else "GET", url, json=body, timeout=_TIMEOUT,
            headers={"x-goog-api-key": secret},
        )
    except httpx.HTTPError as exc:
        raise UnavailableError(T.VOICE_NO_CONNECTION) from exc
    try:
        data = answer.json()
    except ValueError:
        data = {}
    data = data if isinstance(data, dict) else {}
    if answer.status_code == 200:
        return data
    error = data.get("error")
    error = error if isinstance(error, dict) else {}
    # Google's own reason; what was said is never written down.
    logger.warning("Gemini refused: %s %s", answer.status_code, str(error.get("message"))[:200])
    if error.get("status") == "FAILED_PRECONDITION":
        raise UnavailableError(T.VOICE_COUNTRY)
    if answer.status_code in (401, 403) or "API key" in str(error.get("message")):
        raise UnavailableError(T.VOICE_KEY_REFUSED)
    raise UnavailableError(T.VOICE_BUSY if answer.status_code in (429, 500, 503)
                           else T.VOICE_FAILED)


def check(db: Session) -> None:
    """Reads the model's own page, which costs nothing; raises when the key does not work."""
    _ask(key(db), MODEL)


# --- how much one person may have heard in a day ---

_heard: dict[tuple, int] = {}
_lock = threading.Lock()


def count(person_id: int, most: int) -> None:
    """Hearing costs more than answering, so it has a limit of its own, in this process."""
    today = clock.today()
    who = tenancy.key(person_id, today)
    with _lock:
        for old in [k for k in _heard if k[-1] != today]:
            del _heard[old]
        if _heard.get(who, 0) >= most:
            raise UnavailableError(T.DAILY_DONE)
        _heard[who] = _heard.get(who, 0) + 1


def hear(db: Session, sound: bytes) -> str:
    """What is said in a recording. Raises in Persian when nothing can be made of it."""
    secret = key(db)
    if not secret:
        raise UnavailableError(T.VOICE_OFF)
    if len(sound) > MAX_BYTES:
        raise ValidationError(T.VOICE_LONG)
    type_ = kind(sound)
    if type_ is None:
        raise ValidationError(T.VOICE_BAD)
    told: dict = {"languageCodes": ["fa-IR"], "mode": "VERBATIM"}
    if known := words(db):
        told["customVocabulary"] = known
    data = _ask(secret, f"{MODEL}:generateContent", {
        "contents": [{"role": "user", "parts": [
            {"inline_data": {"mime_type": type_, "data": base64.b64encode(sound).decode()}},
        ]}],
        "generationConfig": {"audioTranscriptionConfig": told},
    })
    try:
        parts = data["candidates"][0]["content"].get("parts", [])
        said = " ".join(
            p.get("text") or (p.get("audioTranscription") or {}).get("text") or ""
            for p in parts if not p.get("thought")
        )
    except (KeyError, IndexError, TypeError, AttributeError):
        said = ""
    said = " ".join(said.split())
    if not said:
        raise UnavailableError(T.VOICE_EMPTY)
    return said
