"""Secrets kept to be used again (a gateway's merchant code, an SMS panel's key).

They are made for sending, so they cannot be hashes: they are encrypted with SECRET_KEY, and never
go back to a browser. `purpose` separates one kind from another, so a value cannot be moved.
"""

from __future__ import annotations

import base64
import hashlib
import logging

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _box(purpose: str) -> Fernet:
    secret = f"gymcore-{purpose}:{get_settings().secret_key}".encode()
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret).digest()))


def seal(text: str, purpose: str) -> str:
    return _box(purpose).encrypt(text.encode()).decode() if text else ""


def open_sealed(text: str, purpose: str) -> str:
    """Empty when there is nothing, or it cannot be read because SECRET_KEY has changed."""
    if not text:
        return ""
    try:
        return _box(purpose).decrypt(text.encode()).decode()
    except InvalidToken:
        logger.warning("a saved secret (%s) cannot be read: SECRET_KEY has changed", purpose)
        return ""
