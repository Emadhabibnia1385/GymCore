"""The coach's website: the key it signs its forms with, and the WordPress plugin to install.

The key is made in the panel and shown once; the database holds only its SHA-256 (it is 256
random bits, so a slow hash adds nothing). A `SITE_API_KEY` in `.env` works beside it, for
installs made before the panel could do this.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import secrets
import zipfile
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.models import SiteRegistration
from app.models.setting import KEY_SITE_KEY
from app.services import settings as settings_service

PLUGIN = Path(__file__).resolve().parents[2] / "integrations" / "wordpress" / "gymcore-forms"


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def is_open(db: Session) -> bool:
    return bool(get_settings().site_api_key or settings_service.get_value(db, KEY_SITE_KEY))


def fits(db: Session, key: str) -> bool:
    fixed, kept = get_settings().site_api_key, settings_service.get_value(db, KEY_SITE_KEY)
    return bool(
        (fixed and hmac.compare_digest(key.encode(), fixed.encode()))
        or (kept and hmac.compare_digest(_hash(key), kept))
    )


def new_key(db: Session) -> str:
    key = secrets.token_hex(32)
    settings_service.set_value(db, KEY_SITE_KEY, _hash(key))
    return key


def remove_key(db: Session) -> None:
    settings_service.set_value(db, KEY_SITE_KEY, "")


def last_form(db: Session) -> SiteRegistration | None:
    """The newest form that came from the website rather than from the panel's own order page."""
    return db.scalar(
        select(SiteRegistration).where(SiteRegistration.mode != "panel")
        .order_by(SiteRegistration.id.desc()).limit(1)
    )


def plugin_zip() -> bytes:
    """The plugin as WordPress wants it: a zip with the plugin's folder inside."""
    files = sorted(path for path in PLUGIN.rglob("*") if path.is_file())
    if not files:
        raise NotFoundError("فایل افزونه روی سرور نیست")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, f"{PLUGIN.name}/{path.relative_to(PLUGIN).as_posix()}")
    return buffer.getvalue()
