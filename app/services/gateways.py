"""Iranian payment gateways, as two questions: start a payment, and was it paid.

Nothing here knows the gym, its students or the database: a caller passes the merchant code and
the amount, so a coach's students and a coach's own subscription can both pay through it.

Amounts are Toman here as everywhere; both gateways are spoken to in Rial. Whoever comes back from
the bank proves nothing: only `verify`, asked from this server, says that money moved.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

import httpx

from app.copy import gateway_texts as T
from app.core.config import base_settings
from app.core.exceptions import UnavailableError, ValidationError

logger = logging.getLogger(__name__)

ZARINPAL, ZIBAL = "zarinpal", "zibal"
PROVIDERS = (ZARINPAL, ZIBAL)
RIAL = 10
MIN_TOMAN = 1_000
_TIMEOUT = 15.0
_UUID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_ZIBAL_CODE = re.compile(r"[0-9A-Za-z_-]{8,64}")
_ZIBAL_TRIAL = "zibal"  # its shared trial code: every payment «succeeds» and no money moves
# Zarinpal: -51 the payment did not succeed, -55 no such payment; the rest is a fault, not a no.
_ZARINPAL_UNPAID = (-51, -55)
_ZIBAL_UNPAID = (202,)


@dataclass(frozen=True)
class Config:
    provider: str
    merchant: str


@dataclass(frozen=True)
class Started:
    authority: str  # the gateway's own number for this payment
    url: str  # where the payer goes


@dataclass(frozen=True)
class Verified:
    paid: bool
    reference: str = ""  # what the payer's bank shows too
    card: str = ""  # masked, as the gateway gives it


def check_merchant(provider: str, merchant: str) -> str:
    """The cleaned code, refused when it cannot be one."""
    merchant = merchant.strip()
    if provider not in PROVIDERS:
        raise ValidationError(T.PROVIDER)
    if provider == ZARINPAL:
        merchant = merchant.lower()
        if not _UUID.fullmatch(merchant):
            raise ValidationError(T.ZARINPAL_CODE)
    elif merchant.lower() == _ZIBAL_TRIAL:
        raise ValidationError(T.ZIBAL_TRIAL)
    elif not _ZIBAL_CODE.fullmatch(merchant):
        raise ValidationError(T.ZIBAL_CODE)
    return merchant


def _post(url: str, body: dict) -> dict:
    """The gateway's JSON, whatever its HTTP status: Zarinpal explains a refusal with a 4xx."""
    try:
        answer = httpx.post(url, json=body, timeout=_TIMEOUT)
        data = answer.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("payment gateway not reachable: %s", type(exc).__name__)
        raise UnavailableError(T.UNREACHABLE) from None
    if not isinstance(data, dict):
        raise UnavailableError(T.UNREACHABLE)
    return data


def _zarinpal_code(data: dict) -> int | None:
    """Its answer is in `data`, its refusal in `errors`; the empty one of the two is a list."""
    for part in (data.get("data"), data.get("errors")):
        if isinstance(part, dict) and part.get("code") is not None:
            return int(part["code"])
    return None


def _refused(provider: str, code: object) -> UnavailableError:
    logger.warning("%s refused with code %s", provider, code)
    known = T.REFUSALS.get(provider, {}).get(code)
    return UnavailableError(known or T.REFUSED.format(code=code))


def start(
    config: Config, amount_toman: int, callback_url: str, description: str,
    mobile: str | None = None,
) -> Started:
    if amount_toman < MIN_TOMAN:
        raise ValidationError(T.TOO_SMALL.format(amount=MIN_TOMAN))
    cfg = base_settings()
    if config.provider == ZARINPAL:
        base = cfg.zarinpal_base.rstrip("/")
        data = _post(f"{base}/pg/v4/payment/request.json", {
            "merchant_id": config.merchant, "amount": amount_toman * RIAL, "currency": "IRR",
            "callback_url": callback_url, "description": description[:250],
            "metadata": {"mobile": mobile} if mobile else {},
        })
        code = _zarinpal_code(data)
        authority = (data.get("data") or {}).get("authority") if code == 100 else None
        if not authority:
            raise _refused(ZARINPAL, code)
        return Started(str(authority), f"{base}/pg/StartPay/{authority}")
    base = cfg.zibal_base.rstrip("/")
    body = {
        "merchant": config.merchant, "amount": amount_toman * RIAL, "callbackUrl": callback_url,
        "description": description[:250],
    }
    data = _post(f"{base}/v1/request", body | ({"mobile": mobile} if mobile else {}))
    if data.get("result") != 100 or not data.get("trackId"):
        raise _refused(ZIBAL, data.get("result"))
    return Started(str(data["trackId"]), f"{base}/start/{data['trackId']}")


def verify(config: Config, authority: str, amount_toman: int) -> Verified:
    """Was exactly this amount paid? Asking again about a paid one says yes again.

    Raises UnavailableError when the gateway gave no clear answer: that is neither yes nor no,
    and the caller must ask again later.
    """
    cfg = base_settings()
    if config.provider == ZARINPAL:
        data = _post(f"{cfg.zarinpal_base.rstrip('/')}/pg/v4/payment/verify.json", {
            "merchant_id": config.merchant, "amount": amount_toman * RIAL, "authority": authority,
        })
        code = _zarinpal_code(data)
        if code in (100, 101):
            found = data["data"]
            return Verified(True, str(found.get("ref_id") or ""), str(found.get("card_pan") or ""))
        if code in _ZARINPAL_UNPAID:
            return Verified(False)
        raise _refused(ZARINPAL, code)
    data = _post(f"{cfg.zibal_base.rstrip('/')}/v1/verify", {
        "merchant": config.merchant, "trackId": int(authority),
    })
    code = data.get("result")
    if code in (100, 201):
        amount = data.get("amount")
        if amount is not None and int(amount) != amount_toman * RIAL:
            raise _refused(ZIBAL, "amount")
        if code == 100 and data.get("status") not in (None, 1):
            return Verified(False)
        return Verified(True, str(data.get("refNumber") or ""), str(data.get("cardNumber") or ""))
    if code in _ZIBAL_UNPAID:
        return Verified(False)
    raise _refused(ZIBAL, code)
