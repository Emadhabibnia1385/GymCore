"""The web panel's identity: its name, its browser-tab title, and two logos.

- the slogan, the contacts and the faint background the PDFs are drawn with;
- a wide logo (login page and the menu's header) and a square icon (browser tab, the icon
  installed on a phone);
- stored as processed PNGs under `<upload_dir>/brand/`. An upload is never kept as sent:
  it is opened as an image, size-limited, and re-encoded, so a file that merely claims to be
  an image (or hides a script in an SVG) can't reach a visitor;
- `brand_version` changes with every logo edit and rides in the logo URLs, so browsers refetch.

The name is the existing `gym_name` setting (default «GymCore»). Beside it the coach chooses the
accent colour, the words of the sign-in page, the ways to reach him that strangers see (sign-in
page, shared programs, the foot of a PDF) and which pages his students have.
"""

from __future__ import annotations

import io
import json
import re
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session, object_session

from app.copy.workouts_texts import CONTACT_NAMES
from app.core.config import get_settings
from app.core.exceptions import ValidationError
from app.core.phone import normalize_phone
from app.models.setting import (
    KEY_ACCENT,
    KEY_BRAND_VERSION,
    KEY_GYM_NAME,
    KEY_HIDDEN_SECTIONS,
    KEY_LOGIN_TEXT,
    KEY_LOGIN_TITLE,
    KEY_PDF_BACK,
    KEY_PUBLIC_CONTACTS,
    KEY_SITE_TITLE,
    KEY_SLOGAN,
)
from app.services import contact_links
from app.services import settings as settings_service

KINDS = ("wide", "icon", "pdf")  # «pdf» is a picture only for the background of a PDF
_ALLOWED = {"PNG", "JPEG", "WEBP"}
MAX_BYTES = 5 * 1024 * 1024
_MAX_SIDE = 4096
_WIDE_MAX = (800, 240)
_PDF_MAX = (1200, 1200)
_ICON_SIZES = {"512": 512, "192": 192, "180": 180}
_NAME_MAX = 60
_TITLE_MAX = 80
MAX_CONTACTS = 8  # what the foot of a PDF has room for
# What is faint behind a PDF: the logo (or name), the coach's own words, his own picture, nothing.
BACKS = ("brand", "text", "image", "none")
_BLACK = (0, 0, 0, 255)  # the splash colour a maskable icon sits on
LIME = "#b2f828"  # the product's own accent
# Pages of a student's menu the coach may take out; the first page always stays.
SECTIONS = ("order", "courses", "programs", "payments", "progress", "calories")
# The kinds of contact shown to strangers, and where a handle leads.
CONTACT_KINDS = {
    "website": "https://", "instagram": "https://instagram.com/", "telegram": "https://t.me/",
    "bale": "https://ble.ir/", "phone": "tel:", "email": "mailto:",
    "whatsapp": "https://wa.me/", "eitaa": "https://eitaa.com/", "rubika": "https://rubika.ir/",
    "youtube": "https://youtube.com/@", "aparat": "https://aparat.com/",
    "linkedin": "https://linkedin.com/in/", "address": "", "other": "https://",
}


@dataclass(frozen=True)
class Contact:
    kind: str
    title: str  # «تلگرام», or the coach's own word
    label: str  # «@name», the number, the address
    url: str  # empty for a postal address


@dataclass(frozen=True)
class Back:
    """The faint mark behind a PDF."""

    kind: str = "brand"
    text: str = ""
    strength: int = 2  # 1 barely there, 3 clear


@dataclass(frozen=True)
class Brand:
    name: str
    title: str
    wide: bool
    icon: bool
    version: int
    accent: str  # «#rrggbb», or empty for the product's own
    login_title: str
    login_text: str
    hidden: tuple[str, ...]
    contacts: tuple[Contact, ...]
    slogan: str
    back: Back
    back_image: bool


@dataclass(frozen=True)
class Look:
    """What a PDF needs to wear the brand."""

    name: str
    accent: tuple[int, int, int]
    wide: Path | None
    icon: Path | None
    contacts: tuple[Contact, ...]
    slogan: str = ""
    back: Back = Back()
    back_image: Path | None = None


def _dir() -> Path:
    path = get_settings().upload_dir / "brand"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _file(name: str) -> Path:
    return _dir() / name


def get(db: Session) -> Brand:
    name = settings_service.get_value(db, KEY_GYM_NAME).strip() or "GymCore"
    return Brand(
        name=name,
        title=settings_service.get_value(db, KEY_SITE_TITLE).strip() or name,
        wide=_file("wide.png").is_file(),
        icon=_file("icon-512.png").is_file(),
        version=settings_service.get_int(db, KEY_BRAND_VERSION, 0),
        accent=settings_service.get_value(db, KEY_ACCENT),
        login_title=settings_service.get_value(db, KEY_LOGIN_TITLE),
        login_text=settings_service.get_value(db, KEY_LOGIN_TEXT),
        hidden=tuple(
            key for key in settings_service.get_value(db, KEY_HIDDEN_SECTIONS).split(",")
            if key in SECTIONS
        ),
        contacts=public_contacts(db),
        slogan=settings_service.get_value(db, KEY_SLOGAN),
        back=_back(db),
        back_image=_file("pdf.png").is_file(),
    )


# --- how strangers reach the coach ---


def _kind_of(url: str) -> str:
    if url.startswith("tel:"):
        return "phone"
    if url.startswith("mailto:"):
        return "email"
    host = re.sub(r"^https?://(www\.)?", "", url.lower()).split("/")[0]
    known = {"instagram.com": "instagram", "t.me": "telegram", "ble.ir": "bale"}
    known |= {
        "wa.me": "whatsapp", "linkedin.com": "linkedin", "youtube.com": "youtube",
        "aparat.com": "aparat", "eitaa.com": "eitaa", "rubika.ir": "rubika", "x.com": "other",
    }
    return known.get(host, "website")


def _label(kind: str, url: str) -> str:
    if kind in ("phone", "email"):
        return url.split(":", 1)[1]
    if kind == "whatsapp":
        rest = url.split("wa.me/")[-1].strip("/")
        return f"+{rest}" if rest.isdigit() else rest
    rest = re.sub(r"^https?://(www\.)?", "", url).strip("/")
    return rest if kind in ("website", "other") else f"@{rest.split('/')[-1].split('?')[0]}"


def _rows(db: Session) -> list[dict]:
    saved = settings_service.get_value(db, KEY_PUBLIC_CONTACTS)
    if not saved:
        found: dict[str, str] = {}
        for link in contact_links.list_active(db):
            found.setdefault(_kind_of(link.url), link.url)
        return [{"kind": k, "title": "", "url": found[k]} for k in CONTACT_KINDS if k in found]
    rows = json.loads(saved)
    if isinstance(rows, dict):  # as it was first kept: {kind: url}
        return [{"kind": k, "title": "", "url": rows[k]} for k in CONTACT_KINDS if rows.get(k)]
    return rows


def public_contacts(db: Session) -> tuple[Contact, ...]:
    return tuple(
        Contact(
            row["kind"], row["title"] or CONTACT_NAMES[row["kind"]],
            row["url"] if row["kind"] == "address" else _label(row["kind"], row["url"]),
            "" if row["kind"] == "address" else row["url"],
        )
        for row in _rows(db)[:MAX_CONTACTS]
    )


def _contact_url(kind: str, typed: str) -> str:
    """«@name», «example.com» and «0912…» are as good as a whole address."""
    typed = " ".join(typed.split())
    if kind == "address":
        return typed[:120]
    if kind == "whatsapp" and "/" not in typed:
        number = re.sub(r"\D", "", normalize_phone(typed))
        typed = "98" + number[1:] if number.startswith("0") else number
        if not 8 <= len(typed) <= 15:
            raise ValidationError("شمارهٔ واتساپ درست نیست")
    if kind == "phone":
        number = normalize_phone(typed.removeprefix("tel:"))
        if not 4 <= len(number) <= 16:
            raise ValidationError("شمارهٔ تلفن درست نیست")
        return "tel:" + number
    if kind == "email":
        typed = typed.removeprefix("mailto:")
        if not re.fullmatch(r"[^@\s<>\"]+@[^@\s<>\"]+\.[^@\s<>\"]+", typed):
            raise ValidationError("ایمیل درست نیست")
        return "mailto:" + typed
    if not re.match(r"https?://", typed):
        if "/" in typed or kind in ("website", "other"):
            typed = "https://" + typed
        else:
            typed = CONTACT_KINDS[kind] + typed.lstrip("@")
    address = r"https?://[^\s<>\"/:@]+\.[^\s<>\"/:@.]+(/[^\s<>\"]*)?"
    if not re.fullmatch(address, typed) or len(typed) > 300:
        raise ValidationError("نشانی درست نیست")
    return typed


def set_contacts(db: Session, rows: list[dict]) -> None:
    """Exactly these are shown from now on, in this order; a blank one is dropped."""
    kept = []
    for row in rows:
        if row["kind"] not in CONTACT_KINDS:
            raise ValidationError("نوع راه ارتباطی نامعتبر است")
        if row["value"].strip():
            url = _contact_url(row["kind"], row["value"])
            kept.append({"kind": row["kind"], "title": " ".join(row["title"].split()), "url": url})
    if len(kept) > MAX_CONTACTS:
        raise ValidationError(f"حداکثر {MAX_CONTACTS} راه ارتباطی جا می‌شود")
    settings_service.set_value(db, KEY_PUBLIC_CONTACTS, json.dumps(kept, ensure_ascii=False))


# --- the slogan and the background of a PDF ---


def set_slogan(db: Session, slogan: str) -> None:
    settings_service.set_value(db, KEY_SLOGAN, " ".join(slogan.split()))


def _back(db: Session) -> Back:
    saved = settings_service.get_value(db, KEY_PDF_BACK)
    return Back(**json.loads(saved)) if saved else Back()


def set_back(db: Session, kind: str, text: str, strength: int) -> None:
    text = " ".join(text.split())
    if kind not in BACKS or not 1 <= strength <= 3:
        raise ValidationError("پس‌زمینهٔ PDF نامعتبر است")
    if kind == "text" and not text:
        raise ValidationError("متن پس‌زمینه را بنویس")
    if kind == "image" and not _file("pdf.png").is_file():
        raise ValidationError("اول عکس پس‌زمینه را بارگذاری کن")
    settings_service.set_value(
        db, KEY_PDF_BACK,
        json.dumps({"kind": kind, "text": text, "strength": strength}, ensure_ascii=False),
    )


# --- the colour and the pages ---


def set_accent(db: Session, accent: str) -> None:
    accent = accent.strip().lower()
    if accent and not re.fullmatch(r"#[0-9a-f]{6}", accent):
        raise ValidationError("رنگ درست نیست")
    settings_service.set_value(db, KEY_ACCENT, "" if accent == LIME else accent)


def set_login_words(db: Session, title: str, text: str) -> None:
    settings_service.set_value(db, KEY_LOGIN_TITLE, title.strip())
    settings_service.set_value(db, KEY_LOGIN_TEXT, text.strip())


def set_hidden(db: Session, hidden: list[str]) -> None:
    settings_service.set_value(
        db, KEY_HIDDEN_SECTIONS, ",".join(key for key in SECTIONS if key in hidden)
    )


def on_black(accent: str) -> tuple[int, int, int]:
    """The colour, made lighter until it reads on black (and black reads on it): 4.5 to 1."""
    rgb = [int((accent or LIME)[at:at + 2], 16) for at in (1, 3, 5)]

    def light() -> float:
        parts = [c / 255 for c in rgb]
        parts = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    while (light() + 0.05) / 0.05 < 4.5:
        rgb = [min(255, c + max(1, (255 - c) // 12)) for c in rgb]
    return rgb[0], rgb[1], rgb[2]


def look_of(row: object) -> Look:
    """The look of the gym a stored row belongs to; the product's own for a row not stored."""
    db = object_session(row)
    if db is None:
        return Look("GymCore", on_black(LIME), None, None, ())
    return look(db)


def look(db: Session) -> Look:
    brand = get(db)
    return Look(
        brand.name, on_black(brand.accent), logo_path("wide"), logo_path("icon", "192"),
        brand.contacts, brand.slogan, brand.back, logo_path("pdf"),
    )


def set_texts(db: Session, name: str, title: str) -> None:
    name, title = " ".join(name.split()), " ".join(title.split())
    if not name:
        raise ValidationError("نام سایت نباید خالی باشد")
    if len(name) > _NAME_MAX or len(title) > _TITLE_MAX:
        raise ValidationError(f"نام حداکثر {_NAME_MAX} و عنوان حداکثر {_TITLE_MAX} نویسه باشد")
    settings_service.set_value(db, KEY_GYM_NAME, name)
    settings_service.set_value(db, KEY_SITE_TITLE, title or name)


def _bump(db: Session) -> None:
    settings_service.set_value(
        db, KEY_BRAND_VERSION, str(settings_service.get_int(db, KEY_BRAND_VERSION, 0) + 1)
    )


def _open(content: bytes) -> Image.Image:
    if len(content) > MAX_BYTES:
        raise ValidationError("حجم تصویر بیش از ۵ مگابایت است")
    try:
        image = Image.open(io.BytesIO(content))
        if image.format not in _ALLOWED:
            raise ValidationError("فرمت تصویر باید PNG، JPEG یا WebP باشد")
        if max(image.size) > _MAX_SIDE:
            raise ValidationError("ابعاد تصویر بیش از حد بزرگ است")
        image.load()  # decodes fully: a truncated or hostile file fails here, not later
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValidationError("این فایل تصویر معتبری نیست") from None
    return ImageOps.exif_transpose(image).convert("RGBA")


def _save(image: Image.Image, name: str) -> None:
    buffer = io.BytesIO()
    image.save(buffer, "PNG", optimize=True)
    _file(name).write_bytes(buffer.getvalue())


def _square(image: Image.Image, side: int, padding: float = 0.0, background=None) -> Image.Image:
    """The image centred on a square canvas, never cropped; padding keeps it inside a mask."""
    inner = max(1, round(side * (1 - 2 * padding)))
    fitted = ImageOps.contain(image, (inner, inner), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (side, side), background or (0, 0, 0, 0))
    canvas.paste(fitted, ((side - fitted.width) // 2, (side - fitted.height) // 2), fitted)
    return canvas


def save_logo(db: Session, kind: str, content: bytes) -> None:
    if kind not in KINDS:
        raise ValidationError("نوع لوگو نامعتبر است")
    image = _open(content)
    if kind == "wide":
        _save(ImageOps.contain(image, _WIDE_MAX, Image.Resampling.LANCZOS), "wide.png")
    elif kind == "pdf":
        image.thumbnail(_PDF_MAX, Image.Resampling.LANCZOS)
        _save(image, "pdf.png")
    else:
        for label, side in _ICON_SIZES.items():
            _save(_square(image, side), f"icon-{label}.png")
        _save(_square(image, 512, padding=0.12, background=_BLACK), "icon-maskable-512.png")
    _bump(db)


def remove_logo(db: Session, kind: str) -> None:
    if kind not in KINDS:
        raise ValidationError("نوع لوگو نامعتبر است")
    if kind == "pdf" and _back(db).kind == "image":
        set_back(db, "brand", "", _back(db).strength)
    names = [f"{kind}.png"] if kind != "icon" else [
        *(f"icon-{label}.png" for label in _ICON_SIZES), "icon-maskable-512.png",
    ]
    for name in names:
        _file(name).unlink(missing_ok=True)
    _bump(db)


def logo_path(kind: str, size: str | None = None) -> Path | None:
    """The stored PNG for a public URL, or None when none is set."""
    if kind in ("wide", "pdf"):
        name = f"{kind}.png"
    elif kind == "icon" and size in (*_ICON_SIZES, "maskable"):
        name = "icon-maskable-512.png" if size == "maskable" else f"icon-{size}.png"
    else:
        return None
    path = _file(name)
    return path if path.is_file() else None


def manifest(db: Session) -> dict:
    """The installable app's manifest, with the brand's name and icons."""
    brand = get(db)
    suffix = f"?v={brand.version}"
    icons = (
        [
            {"src": f"/api/brand/icon/192{suffix}", "sizes": "192x192", "type": "image/png"},
            {"src": f"/api/brand/icon/512{suffix}", "sizes": "512x512", "type": "image/png"},
            {"src": f"/api/brand/icon/maskable{suffix}", "sizes": "512x512",
             "type": "image/png", "purpose": "maskable"},
        ]
        if brand.icon
        else [
            {"src": "/icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "/icons/icon-maskable-512.png", "sizes": "512x512",
             "type": "image/png", "purpose": "maskable"},
        ]
    )
    return {
        "name": brand.title, "short_name": brand.name[:12], "lang": "fa", "dir": "rtl",
        "start_url": "/", "scope": "/", "display": "standalone",
        "background_color": "#000000", "theme_color": "#000000", "icons": icons,
    }
