"""Iranian SMS panels: send one message, ask what became of it, and how much credit is left.

Like services/gateways.py this knows no gym and no database. The key of one of them rides in its
address, so an address is never logged and an error is reported by its kind only.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

from app.copy import sms_texts as T
from app.core.config import base_settings
from app.core.exceptions import DomainError, UnavailableError, ValidationError
from app.core.phone import normalize_phone

logger = logging.getLogger(__name__)

KAVENEGAR, SMSIR = "kavenegar", "smsir"
PROVIDERS = (KAVENEGAR, SMSIR)
_TIMEOUT = 15.0
# Refusals about the account (key, credit, line): the next message would meet the same one.
_ACCOUNT = {KAVENEGAR: {401, 403, 407, 412, 418}, SMSIR: {10, 11, 12, 13, 14, 15, 16, 101, 102}}
_BUSY = {KAVENEGAR: {409}, SMSIR: {0, 20}}
_KAVENEGAR_DELIVERED, _KAVENEGAR_LOST = {10}, {6, 11, 13, 14, 100}
_SMSIR_DELIVERED, _SMSIR_LOST = {1}, {2, 4, 6, 7}


class Refused(DomainError):
    """This message will not go, however often it is tried."""


class Blocked(DomainError):
    """The account cannot send at all until the coach does something."""


class Unclear(DomainError):
    """The panel took the message and never answered: it may have gone."""


@dataclass(frozen=True)
class Config:
    provider: str
    key: str
    line: str


def check(provider: str, key: str, line: str) -> Config:
    """Cleaned, or refused when it cannot work."""
    key, line = key.strip(), normalize_phone(line).lstrip("+")
    if provider not in PROVIDERS:
        raise ValidationError(T.PROVIDER)
    if not 16 <= len(key) <= 300 or not key.isascii() or not key.isalnum():
        raise ValidationError(T.KEY)
    if not line.isdigit() or not 4 <= len(line) <= 20:
        raise ValidationError(T.LINE)
    return Config(provider, key, line)


def _call(method: str, url: str, **more) -> tuple[int, dict]:
    try:
        answer = httpx.request(method, url, timeout=_TIMEOUT, **more)
    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.UnsupportedProtocol):
        raise UnavailableError(T.UNREACHABLE) from None
    except httpx.HTTPError as exc:
        logger.warning("sms panel: %s", type(exc).__name__)
        raise Unclear(T.UNCLEAR) from None
    try:
        data = answer.json()
    except ValueError:
        data = None
    if not isinstance(data, dict):
        if answer.status_code >= 500:
            raise Unclear(T.UNCLEAR)
        raise UnavailableError(T.UNREACHABLE)
    return answer.status_code, data


def _kavenegar(config: Config, path: str, body: dict) -> object:
    base = base_settings().kavenegar_base.rstrip("/")
    status, data = _call("POST", f"{base}/v1/{config.key}/{path}.json", data=body)
    said = data.get("return") or {}
    _judge(KAVENEGAR, int(said.get("status") or status), 200, said.get("message"))
    return data.get("entries")


def _smsir(config: Config, method: str, path: str, body: dict | None = None) -> object:
    base = base_settings().smsir_base.rstrip("/")
    _, data = _call(method, f"{base}/v1/{path}", json=body, headers={"X-API-KEY": config.key})
    _judge(SMSIR, int(data.get("status") or 0), 1, data.get("message"))
    return data.get("data")


def _judge(provider: str, code: int, good: int, message: object) -> None:
    if code == good:
        return
    logger.warning("%s refused with code %s", provider, code)
    if code in _BUSY[provider]:
        raise UnavailableError(T.UNREACHABLE)
    text = T.REFUSED.format(why=f"{message or '—'} ({code})"[:200])
    raise Blocked(text) if code in _ACCOUNT[provider] else Refused(text)


def send(config: Config, phone: str, text: str) -> str:
    """The panel's own number for the message."""
    if config.provider == KAVENEGAR:
        rows = _kavenegar(config, "sms/send", {
            "receptor": phone, "sender": config.line, "message": text,
        })
        row = rows[0] if isinstance(rows, list) and rows else rows
        return str(row.get("messageid") or "") if isinstance(row, dict) else ""
    found = _smsir(config, "POST", "send/bulk", {
        "lineNumber": int(config.line), "messageText": text, "mobiles": [phone],
        "sendDateTime": None,
    })
    ids = found.get("messageIds") if isinstance(found, dict) else None
    # An id of its own means it was taken; without one the number is on the panel's black list.
    if not ids or not ids[0]:
        raise Refused(T.REFUSED.format(why=T.PHONE))
    return str(ids[0])


def delivered(config: Config, message_id: str) -> bool | None:
    """True it arrived, False it will not, None not known yet."""
    if config.provider == KAVENEGAR:
        rows = _kavenegar(config, "sms/status", {"messageid": message_id})
        state = rows[0].get("status") if isinstance(rows, list) and rows else None
        good, lost = _KAVENEGAR_DELIVERED, _KAVENEGAR_LOST
    else:
        found = _smsir(config, "GET", f"send/{message_id}")
        state = found.get("deliveryState") if isinstance(found, dict) else None
        good, lost = _SMSIR_DELIVERED, _SMSIR_LOST
    return True if state in good else False if state in lost else None


def credit(config: Config) -> str:
    """What is left, in the panel's own unit. Asking also proves the key."""
    if config.provider == KAVENEGAR:
        found = _kavenegar(config, "account/info", {})
        left = found.get("remaincredit") if isinstance(found, dict) else 0
        return T.CREDIT_RIAL.format(n=int(left or 0))
    return T.CREDIT_COUNT.format(n=int(float(_smsir(config, "GET", "credit") or 0)))
