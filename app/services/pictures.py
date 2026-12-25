"""Pictures people upload (an exercise's, a body photo): checked, shrunk and re-encoded.

An upload is never kept as sent: it is opened as an image, size-limited, turned upright,
stripped of its metadata (a phone writes the place a photo was taken) and saved as WebP.
"""

from __future__ import annotations

import io
import secrets
from pathlib import Path

from PIL import Image, ImageChops, ImageOps, ImageSequence, ImageStat, UnidentifiedImageError

from app.core.exceptions import ValidationError

MAX_BYTES = 15 * 1024 * 1024
_MAX_PIXELS = 50_000_000
_MAX_FRAMES = 120
_COMPARED = 40  # frames looked at to find the two ends of a movement
_STANDS_STILL = 1.5  # mean difference (of 255) under which nothing really moved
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


def still(path: Path, to: Path, side: int) -> None:
    """The first frame of a kept picture, small and standing still, for lists."""
    with Image.open(path) as image:
        small = _fit(image, side)
    part = to.with_suffix(f".{secrets.token_hex(4)}")
    small.save(part, "WEBP", quality=80)
    part.replace(to)


def _fit(image: Image.Image, side: int) -> Image.Image:
    upright = ImageOps.exif_transpose(image).convert("RGBA")
    upright.thumbnail((side, side), Image.Resampling.LANCZOS)
    upright.info.clear()
    return upright


def ends(path: Path) -> list[Image.Image]:
    """The start and the peak of a moving picture: its two frames furthest apart, the start being
    the one nearer the first frame. Both cut to the same box around the figure. One if it barely
    moves."""
    with Image.open(path) as image:
        count = getattr(image, "n_frames", 1)
        frames = []
        for n in range(0, count, max(1, -(-count // _COMPARED))):
            image.seek(n)
            frames.append(_on_white(image))
    small = [f.convert("L").resize((48, 48), Image.Resampling.BILINEAR) for f in frames]

    def apart(a: int, b: int) -> float:
        return ImageStat.Stat(ImageChops.difference(small[a], small[b])).mean[0]

    # Frames between two poses are often faint blends of both: solid ink says which are not.
    ink = [sum(f.histogram()[:90]) for f in small]
    solid = [n / (max(ink) or 1) for n in ink]
    size = range(len(frames))
    pairs = ((apart(a, b) * (solid[a] * solid[b]) ** 2, a, b) for a in size for b in size if a < b)
    _, a, b = max(pairs, key=lambda pair: pair[0], default=(0, 0, 0))
    far = apart(a, b)
    if apart(0, b) < apart(0, a):
        a, b = b, a
    chosen = [frames[a], frames[b]] if far >= _STANDS_STILL else [frames[0]]
    boxes = [box for f in chosen if (box := _figure(f))]
    if not boxes:
        return chosen
    left, top, right, bottom = zip(*boxes, strict=True)
    edge = 6
    box = (max(min(left) - edge, 0), max(min(top) - edge, 0),
           min(max(right) + edge, chosen[0].width), min(max(bottom) + edge, chosen[0].height))
    return [f.crop(box) for f in chosen]


def _on_white(image: Image.Image) -> Image.Image:
    shown = image.convert("RGBA")
    page = Image.new("RGBA", shown.size, (255, 255, 255, 255))
    return Image.alpha_composite(page, shown).convert("RGB")


def _figure(image: Image.Image) -> tuple[int, int, int, int] | None:
    """The box of everything that is not the white page."""
    return image.convert("L").point(lambda v: 255 if v < 240 else 0).getbbox()
