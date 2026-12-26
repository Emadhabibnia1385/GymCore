"""Secrets that must be readable again (a bot's token, a gateway's key), kept encrypted.

The key comes from SECRET_KEY, which differs for every coach, and from the purpose, so a sealed
text copied from one place, or from one coach's database to another's, opens nowhere else.
"""

from __future__ import annotations

import base64
import hashlib
import logging

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _box(purpose: str, secret: str | None) -> Fernet:
    secret = secret if secret is not None else get_settings().secret_key
    digest = hashlib.sha256(f"gymcore-{purpose}:{secret}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def seal(text: str, purpose: str, secret: str | None = None) -> str:
    return _box(purpose, secret).encrypt(text.encode()).decode() if text else ""


def open_sealed(text: str, purpose: str, secret: str | None = None) -> str:
    """The text again; empty when there is none, or SECRET_KEY changed since it was sealed."""
    if not text:
        return ""
    try:
        return _box(purpose, secret).decrypt(text.encode()).decode()
    except InvalidToken:
        logger.warning("a saved secret (%s) cannot be read: SECRET_KEY has changed", purpose)
        return ""
