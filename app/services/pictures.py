"""Pictures people upload (an exercise's, a body photo): checked, shrunk and re-encoded.

An upload is never kept as sent: it is opened as an image, size-limited, turned upright,
stripped of its metadata (a phone writes the place a photo was taken) and saved as WebP.
"""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError

from app.core.exceptions import ValidationError

MAX_BYTES = 15 * 1024 * 1024
_MAX_PIXELS = 50_000_000
_MAX_FRAMES = 120
_FORMATS = ("PNG", "JPEG", "WEBP", "GIF")


def save(content: bytes, path: Path, side: int, animated: bool = False) -> bool:
    """Write `content` to `path` as WebP, at most `side` pixels wide or high; does it move?"""
    if len(content) > MAX_BYTES:
        raise ValidationError("حجم تصویر حداکثر ۱۵ مگابایت باشد")
    buffer = io.BytesIO()
    try:
        with Image.open(io.BytesIO(content), formats=_FORMATS) as image:
            if image.width * image.height > _MAX_PIXELS:
                raise ValidationError("ابعاد تصویر بیش از حد بزرگ است")
            frames = getattr(image, "n_frames", 1)
            moving = animated and 1 < frames <= _MAX_FRAMES
            if moving:
                duration = image.info.get("duration", 100)
                shots = [_fit(frame, side) for frame in ImageSequence.Iterator(image)]
                shots[0].save(
                    buffer, "WEBP", save_all=True, append_images=shots[1:],
                    duration=duration, loop=0, quality=75,
                )
            else:
                _fit(image, side).save(buffer, "WEBP", quality=85)
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValidationError("فایل، تصویر معتبری نیست (PNG، JPEG، WebP یا GIF)") from exc
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(buffer.getvalue())
    return moving


def _fit(image: Image.Image, side: int) -> Image.Image:
    upright = ImageOps.exif_transpose(image).convert("RGBA")
    upright.thumbnail((side, side), Image.Resampling.LANCZOS)
    upright.info.clear()
    return upright
