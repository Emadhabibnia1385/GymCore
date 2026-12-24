"""Add exercises from a table to the coach's bank, with their pictures.

    python scripts/import_exercises.py [--pictures DIR] [--apply] [exercises.csv]

Without a file it reads migrations/seed/exercises.csv: the list of liftmanual.com, used with the
site's permission. Columns: name,file,category. A picture is DIR/<file>.webp or .gif; without DIR,
or without its picture, the exercise is added with none. Without --apply it only counts.

An exercise the bank already has is left as it is, name and picture, and so is one that differs
only in case, hyphens or a plural («Push-ups» and «Push Up»). Running it twice changes nothing.
"""

import argparse
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.exceptions import ValidationError  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.services import exercises  # noqa: E402

BANK = Path(__file__).resolve().parent.parent / "migrations" / "seed" / "exercises.csv"
_JOINED = re.compile(r"\b(push|pull|sit|chin|step) (ups?)\b")


def same_name(name: str) -> str:
    """What two spellings of one exercise share."""
    words = re.sub(r"[\W_]+", " ", name.lower().replace("&", " and "))
    words = _JOINED.sub(r"\1\2", words).split()
    return " ".join(w[:-1] if len(w) > 3 and w[-1] == "s" and w[-2] != "s" else w for w in words)


def _picture(folder: Path | None, file: str) -> bytes | None:
    for kind in ("webp", "gif") if folder else ():
        path = folder / f"{file}.{kind}"
        if path.is_file():
            return path.read_bytes()
    return None


def run(db, path: Path, pictures: Path | None = None, apply: bool = False) -> dict[str, int]:
    known = {same_name(e.name) for e in exercises.list_all(db)}
    count = {"added": 0, "already there": 0, "without picture": 0}
    with open(path, encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            key = same_name(row["name"])
            if key in known:
                count["already there"] += 1
                continue
            known.add(key)
            count["added"] += 1
            content = _picture(pictures, row["file"])
            made = exercises.create(db, row["name"]) if apply else None
            try:
                if content and made:
                    exercises.set_image(db, made.id, content)
            except ValidationError:
                content = None
            count["without picture"] += content is None
    return count


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("file", nargs="?", type=Path, default=BANK)
    args.add_argument("--pictures", type=Path)
    args.add_argument("--apply", action="store_true")
    given = args.parse_args()
    with SessionLocal() as session:
        result = run(session, given.file, given.pictures, given.apply)
    print(", ".join(f"{k} {v}" for k, v in result.items()), "" if given.apply else "(trial)")
