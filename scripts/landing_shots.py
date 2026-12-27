"""Cut the pictures of the landing page (web/landing/img) from the README's demo screenshots.

    python scripts/landing_shots.py

Run it after scripts/readme_shots/run.sh, when a screen it shows has changed.
"""

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SHOTS, OUT = ROOT / "assets" / "screenshots", ROOT / "web" / "landing" / "img"
CONTENT = 1735  # where the panel's own menu begins; the page shows only what is beside it

# name: (screenshot, how much of its height)
WIDE = {
    "dashboard": ("coach-dashboard", 1300), "attendance": ("coach-attendance", 940),
    "nutrition": ("coach-nutrition", 1560), "money": ("coach-analysis", 1560),
}
TOP = {"dashboard": 560, "attendance": 230}
PHONES = {
    "phone-course": "mobile-student-course", "phone-live": "mobile-student-live",
    "phone-chat": "mobile-student-chat",
}

OUT.mkdir(parents=True, exist_ok=True)
for name, (shot, height) in WIDE.items():
    picture = Image.open(SHOTS / f"{shot}.png").convert("RGB").crop((0, 0, CONTENT, height))
    picture.resize((1400, round(height * 1400 / CONTENT))).save(OUT / f"{name}.webp", quality=82)
# On a phone the whole screen would be too small to read, so it gets the corner reading starts from.
SMALL = 900
for name, (shot, _) in WIDE.items():
    top = TOP.get(name, 0)
    Image.open(SHOTS / f"{shot}.png").convert("RGB").crop(
        (CONTENT - SMALL, top, CONTENT, top + SMALL)
    ).save(OUT / f"{name}-small.webp", quality=80)
for name, shot in PHONES.items():
    picture = Image.open(SHOTS / f"{shot}.png").convert("RGB")
    picture.resize((600, round(picture.height * 600 / picture.width))).save(
        OUT / f"{name}.webp", quality=84)
