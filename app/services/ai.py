"""The one door to a language model: the coach's key, and a question asked with it.

Two kinds of service are spoken to: Claude, and anything that speaks OpenAI's chat API (OpenAI
itself, or a gateway with its own address). Messages are kept in Claude's shape, blocks of text,
image, tool_use and tool_result; `_openai` translates them.

The key is made for sending, so it cannot be a hash like the website's: it is encrypted with
SECRET_KEY, never sent back to a browser, and only its last four letters are shown.
"""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import logging
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import anthropic
import httpx
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app.copy import assistant_texts as T
from app.core.config import get_settings
from app.core.exceptions import UnavailableError, ValidationError
from app.models.setting import (
    KEY_AI_BASE_URL,
    KEY_AI_KEY,
    KEY_AI_MODEL,
    KEY_AI_PROVIDER,
    KEY_AI_STUDENT_MODEL,
)
from app.services import settings as settings_service

logger = logging.getLogger(__name__)

PROVIDERS = ("anthropic", "openai")
DEFAULT_MODEL = "claude-sonnet-5-6"
DEFAULT_STUDENT_MODEL = "claude-haiku-5-5"  # answers from what it is given; see docs/assistant.md
_OPENAI_URL = "https://api.openai.com/v1"
_MAX_TOKENS = 16_000
_TIMEOUT = 90.0
_WAITS = (1.5, 3, 5)  # seconds between tries while the service is busy
# When a safety check stops an answer, Claude's own service lets another model finish it.
_FALLBACK = "server-side-fallback-2026-07-01"
_WITH_FALLBACK = ("claude-opus-5", "claude-sonnet-5-", "claude-fable-5-")


@dataclass(frozen=True)
class Connection:
    provider: str
    key: str
    model: str
    base_url: str  # empty: the provider's own


@dataclass
class Reply:
    content: list[dict]  # goes back to the model as it is, within the same answer
    done: bool  # nothing more to run
    problem: str | None = None  # why the answer is not whole, in Persian
    tokens_in: int = 0
    tokens_cached: int = 0  # the part of tokens_in the provider had kept
    tokens_out: int = 0
    calls: list[dict] = field(default_factory=list)  # the tool_use blocks that may run

    @property
    def text(self) -> str:
        return "".join(b["text"] for b in self.content if b["type"] == "text").strip()


# --- the key and where it leads ---


def _box() -> Fernet:
    secret = hashlib.sha256(b"gymcore-ai-key:" + get_settings().secret_key.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(secret))


def key(db: Session) -> str:
    """The key itself; empty when there is none, or SECRET_KEY changed since it was saved."""
    kept = settings_service.get_value(db, KEY_AI_KEY)
    if not kept:
        return ""
    try:
        return _box().decrypt(kept.encode()).decode()
    except InvalidToken:
        logger.warning("the saved AI key cannot be read: SECRET_KEY has changed")
        return ""


def set_key(db: Session, value: str) -> None:
    value = value.strip()
    if value and not (8 <= len(value) <= 500 and value.isascii() and value.isprintable()):
        raise ValidationError(T.BAD_KEY)
    settings_service.set_value(
        db, KEY_AI_KEY, _box().encrypt(value.encode()).decode() if value else ""
    )


def _check_address(url: str) -> None:
    """A public https service only: a typed address must not reach the server's own network."""
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.query:
        raise ValidationError(T.BAD_URL)
    try:
        found = {row[4][0] for row in socket.getaddrinfo(parts.hostname, parts.port or 443)}
    except (OSError, ValueError):
        raise ValidationError(T.URL_UNKNOWN) from None
    if not all(ipaddress.ip_address(address).is_global for address in found):
        raise ValidationError(T.BAD_URL)


def set_service(
    db: Session, provider: str, model: str, student_model: str, base_url: str
) -> None:
    provider, base_url = provider.strip(), base_url.strip().rstrip("/")
    if provider not in PROVIDERS:
        raise ValidationError(T.BAD_PROVIDER)
    if base_url:
        _check_address(base_url)
    old = base_url_of(db), provider_of(db)
    if key(db) and old != (base_url, provider):
        # A key belongs to one service: never send it to another address by itself.
        set_key(db, "")
    settings_service.set_value(db, KEY_AI_PROVIDER, provider)
    settings_service.set_value(db, KEY_AI_MODEL, model.strip())
    settings_service.set_value(db, KEY_AI_STUDENT_MODEL, student_model.strip())
    settings_service.set_value(db, KEY_AI_BASE_URL, base_url)


def provider_of(db: Session) -> str:
    kept = settings_service.get_value(db, KEY_AI_PROVIDER)
    return kept if kept in PROVIDERS else PROVIDERS[0]


def models_typed(db: Session) -> dict[str, str]:
    """The models as the coach typed them; empty means the default."""
    return {
        "model": settings_service.get_value(db, KEY_AI_MODEL),
        "student_model": settings_service.get_value(db, KEY_AI_STUDENT_MODEL),
    }


def base_url_of(db: Session) -> str:
    return settings_service.get_value(db, KEY_AI_BASE_URL)


def model_of(db: Session, student: bool = False) -> str:
    own = provider_of(db) == "anthropic"
    model = settings_service.get_value(db, KEY_AI_MODEL) or (DEFAULT_MODEL if own else "")
    if not student:
        return model
    kept = settings_service.get_value(db, KEY_AI_STUDENT_MODEL)
    return kept or (DEFAULT_STUDENT_MODEL if own else model)


def connection(db: Session, student: bool = False) -> Connection | None:
    """What is needed to ask; None until the coach has set it up."""
    secret, model = key(db), model_of(db, student)
    if not secret or not model:
        return None
    return Connection(
        provider_of(db), secret, model, base_url_of(db)
    )


def is_ready(db: Session) -> bool:
    return connection(db) is not None


# --- asking ---


def complete(db: Session, system: str, user: str, student: bool = False) -> str:
    """One question, one answer, no tools. UnavailableError without a key or an answer."""
    to = connection(db, student)
    if to is None:
        raise UnavailableError(T.NOT_READY)
    reply = ask(to, [system], [{"role": "user", "content": [{"type": "text", "text": user}]}])
    if reply.problem or not reply.text:
        raise UnavailableError(reply.problem or T.NO_ANSWER)
    return reply.text


def ask(
    to: Connection, system: list[str], messages: list[dict], tools: list[dict] | None = None,
    on_text: Callable[[str], None] = lambda text: None,
) -> Reply:
    """`system` from the most lasting part to the least; all but the last are kept by the provider
    for an hour, since one gym asks too seldom for five minutes."""
    call = _claude if to.provider == "anthropic" else _openai
    return call(to, system, messages, tools or [], on_text)


def _no_credit(status: int, said: str) -> bool:
    """Services say it with different numbers: 402, 400 (Claude) or 429 (OpenAI)."""
    return status == 402 or "credit balance" in said or "insufficient_quota" in said


def _claude(
    to: Connection, system: list[str], messages: list[dict], tools: list[dict],
    on_text: Callable[[str], None],
) -> Reply:
    client = anthropic.Anthropic(
        api_key=to.key, base_url=to.base_url or "https://api.anthropic.com", timeout=_TIMEOUT,
        max_retries=len(_WAITS),
    )
    blocks: list[dict] = [{"type": "text", "text": part} for part in system]
    for block in blocks[:-1] or blocks:
        block["cache_control"] = {"type": "ephemeral", "ttl": "1h"}
    more: dict = {}
    if not to.base_url and to.model.startswith(_WITH_FALLBACK):  # a gateway may not know it
        more = {"betas": [_FALLBACK], "fallbacks": "default"}
    if tools:
        more["tools"] = tools
    try:
        with client.beta.messages.stream(
            model=to.model, max_tokens=_MAX_TOKENS, system=blocks, messages=messages,
            cache_control={"type": "ephemeral"}, **more,
        ) as stream:
            for text in stream.text_stream:
                on_text(text)
            answer = stream.get_final_message()
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as exc:
        raise UnavailableError(T.KEY_REFUSED) from exc
    except anthropic.NotFoundError as exc:
        raise UnavailableError(T.MODEL_UNKNOWN) from exc
    except anthropic.APIStatusError as exc:
        if _no_credit(exc.status_code, exc.message):
            raise UnavailableError(T.NO_CREDIT) from exc
        if exc.status_code == 429:
            raise UnavailableError(T.BUSY) from exc
        logger.warning("the model refused a request: %s %s", exc.status_code, exc.message)
        raise UnavailableError(T.BUSY if exc.status_code >= 500 else T.NOT_ACCEPTED) from exc
    except anthropic.APIConnectionError as exc:
        raise UnavailableError(T.NO_CONNECTION) from exc
    content = _kept([block.to_dict() for block in answer.content])
    usage = answer.usage
    problem = {
        "end_turn": None, "tool_use": None, "refusal": T.REFUSED, "max_tokens": T.TOO_LONG,
    }.get(answer.stop_reason or "", T.NOT_WHOLE)
    runs = answer.stop_reason == "tool_use"
    return Reply(
        content=content, done=not runs, problem=problem,
        calls=[b for b in content if b["type"] == "tool_use"] if runs else [],
        tokens_cached=usage.cache_read_input_tokens or 0,
        tokens_in=usage.input_tokens + (usage.cache_read_input_tokens or 0)
        + (usage.cache_creation_input_tokens or 0),
        tokens_out=usage.output_tokens,
    )


def _kept(content: list[dict]) -> list[dict]:
    """After a second model took over, the first one's thinking and calls must not be repeated."""
    cut = max((i for i, b in enumerate(content) if b["type"] == "fallback"), default=0)
    first_only = ("thinking", "redacted_thinking", "tool_use")
    return [b for i, b in enumerate(content) if i >= cut or b["type"] not in first_only]


def _openai_messages(system: list[str], messages: list[dict]) -> list[dict]:
    out: list[dict] = [{"role": "system", "content": "\n\n".join(system)}]
    for message in messages:
        blocks = message["content"]
        if message["role"] == "assistant":
            turn: dict = {
                "role": "assistant",
                "content": "".join(b["text"] for b in blocks if b["type"] == "text") or None,
            }
            calls = [
                {"id": b["id"], "type": "function", "function": {
                    "name": b["name"], "arguments": json.dumps(b["input"], ensure_ascii=False)}}
                for b in blocks if b["type"] == "tool_use"
            ]
            out.append({**turn, "tool_calls": calls} if calls else turn)
            continue
        out += [
            {"role": "tool", "tool_call_id": b["tool_use_id"], "content": b["content"]}
            for b in blocks if b["type"] == "tool_result"
        ]
        parts = [
            {"type": "text", "text": b["text"]} if b["type"] == "text" else {
                "type": "image_url", "image_url": {
                    "url": f"data:{b['source']['media_type']};base64,{b['source']['data']}"}}
            for b in blocks if b["type"] in ("text", "image")
        ]
        if parts:
            out.append({"role": "user", "content": parts})
    return out


def _openai(
    to: Connection, system: list[str], messages: list[dict], tools: list[dict],
    on_text: Callable[[str], None],
) -> Reply:
    body: dict = {"model": to.model, "messages": _openai_messages(system, messages)}
    if tools:
        body["tools"] = [
            {"type": "function", "function": {
                "name": t["name"], "description": t["description"],
                "parameters": t["input_schema"]}}
            for t in tools
        ]
    for wait in (*_WAITS, None):
        try:
            response = httpx.post(
                f"{to.base_url or _OPENAI_URL}/chat/completions", json=body, timeout=_TIMEOUT,
                headers={"Authorization": f"Bearer {to.key}"},
            )
        except httpx.HTTPError as exc:
            raise UnavailableError(T.NO_CONNECTION) from exc
        if _no_credit(response.status_code, response.text if response.status_code != 200 else ""):
            raise UnavailableError(T.NO_CREDIT)
        if response.status_code not in (429, 503) or wait is None:
            break
        time.sleep(wait)
    if response.status_code != 200:
        logger.warning("the model refused a request: %s", response.status_code)
        raise UnavailableError({
            401: T.KEY_REFUSED, 403: T.KEY_REFUSED, 404: T.MODEL_UNKNOWN, 429: T.BUSY,
        }.get(response.status_code, T.BUSY if response.status_code >= 500 else T.NOT_ACCEPTED))
    try:
        data = response.json()
        choice = data["choices"][0]
        message = choice["message"]
        content: list[dict] = []
        if message.get("content"):
            content.append({"type": "text", "text": message["content"]})
        for call in message.get("tool_calls") or []:
            content.append({
                "type": "tool_use", "id": call["id"], "name": call["function"]["name"],
                "input": json.loads(call["function"]["arguments"] or "{}"),
            })
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise UnavailableError(T.NO_ANSWER) from exc
    if message.get("content"):
        on_text(message["content"])
    cut = choice.get("finish_reason") == "length"
    refused = choice.get("finish_reason") == "content_filter"
    calls = [] if cut or refused else [b for b in content if b["type"] == "tool_use"]
    usage = data.get("usage") or {}
    return Reply(
        content=content, done=not calls, calls=calls,
        problem=T.TOO_LONG if cut else T.REFUSED if refused else None,
        tokens_cached=(usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0,
        tokens_in=usage.get("prompt_tokens") or 0, tokens_out=usage.get("completion_tokens") or 0,
    )
