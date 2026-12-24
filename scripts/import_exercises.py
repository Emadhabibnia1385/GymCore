"""Add exercises from a table to the coach's bank, with their pictures and groups.

    python scripts/import_exercises.py [--pictures DIR] [--moving] [--apply] [exercises.csv]

Without a file it reads migrations/seed/exercises.csv: the list of liftmanual.com, used with the
site's permission. Columns: name,file,category,muscles,equipment. A picture is DIR/<file>.webp or
.gif; without DIR, or without its picture, the exercise is added with none. Without --apply it
only counts.

An exercise the bank already has keeps its name and picture, also when the two differ only in
case, hyphens, a plural or the order of the words («Bent-over barbell row», «Barbell Bent Over
Row»). With --moving, a picture of it that stands still gives way to the table's moving one.
Every exercise with no group gets the table's; one the table lacks gets the muscles of the most
similar name there, or what its own words say, and equipment only when its name says so. Groups
the coach chose are never touched. Running it twice changes nothing.
"""

import argparse
import csv
import io
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image  # noqa: E402

from app.core.exceptions import ValidationError  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.services import exercises  # noqa: E402

BANK = Path(__file__).resolve().parent.parent / "migrations" / "seed" / "exercises.csv"
_JOINED = re.compile(r"\b(push|pull|sit|chin|step) (ups?|downs?)\b")
# Words that say nothing of the movement, and two names of one thing.
_IDLE = {"male", "female", "the", "a", "with", "on", "of", "to", "and", "for", "from", "in"}
_SAME = {"tricep": "triceps", "bicep": "biceps", "single": "one", "lever": "machine",
         "resistance": "", "bodyweight": "", "legged": "leg", "armed": "arm"}
_ALIKE = 0.45  # below this a similar name is no guide
_VERSION = re.compile(r"\(?\bversions? ?\d+\)?|\(\d+\)|\(?\bplate loaded\)?", re.I)
_SAYS_MUSCLES = (
    (r"stretch|pose", "STRETCH"), (r"crunch|sit ?up|plank|bug|twist|woodchop|wood chop|wiper|jack"
     r"knife|pike|abdominal|torso|v up|hundred|core|side bridge|hollow|hallow|body ?saw", "ABS"),
    (r"tricep|push ?down|jm press|dip", "TRICEPS"),
    (r"(?<!leg )(?<!hamstring )(?<!wrist )\bcurls?\b(?!.*(leg|hamstring|wrist))", "BICEPS"),
    (r"wrist|finger", "FOREARMS"), (r"chest|bench press|push ?up|fly", "CHEST"),
    (r"\brow(s|ing)?\b|pull ?down|pull ?over|\blat\b|back|pull ?up|shrug", "BACK"),
    (r"overhead press|military|shoulder|arnold|lateral raise|front raise|rainbow", "SHOULDERS"),
    (r"calf", "CALVES"), (r"hamstring|leg curl", "HAMSTRINGS"),
    (r"squat|lunge|leg press|leg extension|wall sit", "QUADS"),
    (r"hip|glute|bridge|kick|squat|lunge|thigh|clam", "GLUTES"),
    (r"bike|run\b|jump|elliptical|ergometer|stair|spinning|skier|jacks\b|march|step", "CARDIO"),
)
_SAYS_EQUIPMENT = (
    (r"smith|machine|lever|sled|elliptical|ergometer|bike|stair", "MACHINE"),
    (r"cable|push ?down|lat pull", "CABLE"), (r"dumbbell", "DUMBBELL"),
    (r"(?<!trap )barbell|ez bar|trap bar|landmine", "BARBELL"), (r"kettlebell", "KETTLEBELL"),
    (r"\bbands?\b|loop", "BAND"), (r"suspen|trx", "SUSPENSION"),
    (r"ball\b|plate(?! loaded)|roller|rope(?! )|towel|stick", "OTHER"),
)


def same_name(name: str) -> str:
    """What two spellings of one exercise share."""
    words = re.sub(r"[\W_]+", " ", name.lower().replace("&", " and "))
    words = _JOINED.sub(r"\1\2", words).split()
    return " ".join(w[:-1] if len(w) > 3 and w[-1] == "s" and w[-2] != "s" else w for w in words)


def words_of(name: str) -> frozenset[str]:
    words = re.sub(r"(ch|sh)es\b", r"\1", name.lower())
    return frozenset(_SAME.get(w, w) for w in same_name(words).split() if w not in _IDLE) - {""}


def _said(name: str, rules: tuple[tuple[str, str], ...]) -> list[str]:
    return [code for pattern, code in rules if re.search(pattern, name.lower().replace("-", " "))]


class Table:
    """The rows, found by an exercise's name."""

    def __init__(self, rows: list[dict[str, str]]):
        self.rows = rows
        self.by_name: dict[str, dict] = {}
        self.by_words: dict[frozenset, list[dict]] = defaultdict(list)
        for row in rows:
            self.by_name.setdefault(same_name(row["name"]), row)
            self.by_words[words_of(row["name"])].append(row)
        seen = Counter(w for words in self.by_words for w in words)
        self.weight = {w: math.log(1 + len(self.by_words) / n) for w, n in seen.items()}
        self.rare = math.log(1 + len(self.by_words))

    def same(self, name: str) -> dict | None:
        """The row of this very exercise; when two could be meant, none."""
        if found := self.by_name.get(same_name(name)):
            return found
        rows = self.by_words.get(words_of(name), [])
        return rows[0] if len(rows) == 1 else None

    def _size(self, words: frozenset[str]) -> float:
        return sum(self.weight.get(w, self.rare) for w in words)

    def alike(self, name: str, but: dict | None = None) -> dict | None:
        """The row whose name shares the most telling words."""
        wanted, best, score = words_of(name), None, _ALIKE
        for words, rows in self.by_words.items():
            if not (common := wanted & words) or rows[0] is but:
                continue
            now = self._size(common) / self._size(wanted | words)
            if now > score:
                best, score = rows[0], now
        return best


def _picture(folder: Path | None, file: str) -> bytes | None:
    for kind in ("webp", "gif") if folder else ():
        path = folder / f"{file}.{kind}"
        if path.is_file():
            return path.read_bytes()
    return None


def _moves(content: bytes | None) -> bool:
    if not content:
        return False
    try:
        with Image.open(io.BytesIO(content)) as image:
            return getattr(image, "n_frames", 1) > 1
    except OSError:
        return False


def _guess(table: Table, name: str) -> dict[str, list[str]]:
    name = _VERSION.sub("", name)
    row = table.same(name) or table.alike(name)
    muscles = _groups(row)["muscles"] if row else _said(name, _SAYS_MUSCLES)
    return {"muscles": muscles, "equipment": _said(name, _SAYS_EQUIPMENT)}


def _groups(row: dict) -> dict[str, list[str]]:
    return {key: (row.get(key) or "").split() for key in ("muscles", "equipment")}


def run(
    db, path: Path, pictures: Path | None = None, apply: bool = False, moving: bool = False
) -> dict[str, int]:
    with open(path, encoding="utf-8-sig", newline="") as file:
        table = Table(list(csv.DictReader(file)))
    bank = exercises.list_all(db)
    count = {"added": 0, "already there": 0, "without picture": 0, "now moving": 0,
             "grouped": 0, "without group": 0}
    for exercise in bank:
        row = table.same(exercise.name)
        own = exercises.path_of(exercise.id)
        has = exercise.moving or (own.is_file() and _moves(own.read_bytes()))
        if has and not exercise.moving and apply:
            exercise.moving = True  # a picture from before this was recorded
            db.commit()
        if moving and row and not has and _moves(content := _picture(pictures, row["file"])):
            count["now moving"] += 1
            if apply:
                exercises.set_image(db, exercise.id, content)
        if exercise.muscles or exercise.equipment:
            continue
        groups = _groups(row) if row else _guess(table, exercise.name)
        count["grouped" if groups["muscles"] else "without group"] += 1
        if apply and any(groups.values()):
            exercises.update(db, exercise.id, **groups)

    known = {same_name(e.name) for e in bank}
    for row in table.rows:
        key = same_name(row["name"])
        if key in known:
            count["already there"] += 1
            continue
        known.add(key)
        count["added"] += 1
        content = _picture(pictures, row["file"])
        made = exercises.create(db, row["name"], **_groups(row)) if apply else None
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
    args.add_argument("--moving", action="store_true", help="replace pictures that stand still")
    args.add_argument("--apply", action="store_true")
    given = args.parse_args()
    with SessionLocal() as session:
        result = run(session, given.file, given.pictures, given.apply, given.moving)
    print(", ".join(f"{k} {v}" for k, v in result.items()), "" if given.apply else "(trial)")
