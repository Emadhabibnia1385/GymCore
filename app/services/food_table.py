"""The food bank as a table: out to a file Excel opens, and back in from the coach's own.

One row a food, figures per 100 grams, empty when not known. Units are «لیوان:245|قاشق:15», the
usual one first. A name already in the bank is updated, any other is added.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.copy import nutrition_texts as N
from app.core.exceptions import ValidationError
from app.models import Food
from app.services.foods import FIGURES

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 20_000
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫٬", "01234567890123456789.,")
_ARABIC = str.maketrans("يك", "یک")
_NAMES = {
    "name": ("name", "نام", "نام غذا", "غذا", "اسم"),
    "units": ("units", "واحدها", "واحد"),
    "kcal": ("kcal", "کالری", "انرژی", "calories"),
    "protein": ("protein", "پروتئین"),
    "carbs": ("carbs", "کربوهیدرات", "کربو", "carbohydrate"),
    "fat": ("fat", "چربی"),
}


@dataclass(frozen=True)
class Done:
    added: int
    changed: int
    skipped: int
    first_bad: int  # its row in the file, as Excel numbers them


def write(db: Session) -> bytes:
    out = io.StringIO()
    table = csv.writer(out)
    table.writerow(N.TABLE_COLUMNS)
    for food in db.scalars(select(Food).order_by(Food.name)):
        units = "|".join(f"{unit['name']}:{unit['grams']:g}" for unit in food.units)
        figures = (getattr(food, key) for key in FIGURES)
        table.writerow([food.name, units, *("" if v is None else f"{v:g}" for v in figures)])
    return out.getvalue().encode("utf-8-sig")  # the mark tells Excel it is Persian


def _text(content: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1256"):  # Excel's plain «CSV» on a Persian Windows
        try:
            return content.decode(encoding).translate(_ARABIC)
        except UnicodeDecodeError:
            continue
    raise ValidationError(N.TABLE_BAD)


def _number(text: str, top: float) -> float | None:
    text = text.strip().translate(_DIGITS).replace(",", "")
    if not text:
        return None
    value = float(text)
    if not 0 <= value <= top:
        raise ValueError(text)
    return value


def _units(text: str) -> list[dict]:
    units = []
    for part in filter(None, (one.strip() for one in text.split("|"))):
        name, _, grams = part.rpartition(":")
        weight = _number(grams, 5000)
        if not name.strip() or len(name.strip()) > 30 or not weight:
            raise ValueError(part)
        units.append({"name": name.strip(), "grams": weight})
    if len(units) > 8:
        raise ValueError(text)
    return units


def _columns(head: list[str]) -> dict[str, int]:
    said = [" ".join(cell.split()).lower() for cell in head]
    return {
        key: next(i for i, cell in enumerate(said) if cell in names)
        for key, names in _NAMES.items() if any(cell in names for cell in said)
    }


def read(db: Session, content: bytes) -> Done:
    text = _text(content).replace("\x00", "")
    first = text.partition("\n")[0]
    split = max(",;\t", key=first.count)
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter=split))
    except csv.Error:
        raise ValidationError(N.TABLE_BAD) from None
    columns = _columns(rows[0]) if rows else {}
    if "name" not in columns or len(rows) > MAX_ROWS:
        raise ValidationError(N.TABLE_BAD)
    bank = {food.name.lower(): food for food in db.scalars(select(Food))}
    added = changed = skipped = first_bad = 0
    for number, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        cells = {key: row[at] if at < len(row) else "" for key, at in columns.items()}
        name = " ".join(cells["name"].split())
        try:
            if not name or len(name) > 120:
                raise ValueError(name)
            figures = {key: _number(cells[key], 1000) for key in FIGURES if key in cells}
            if "units" in cells:
                figures["units"] = _units(cells["units"])
        except ValueError:
            skipped += 1
            first_bad = first_bad or number
            continue
        food = bank.get(name.lower())
        if food is None:
            food = bank[name.lower()] = Food(name=name, units=[])
            db.add(food)
            added += 1
        else:
            changed += 1
        for key, value in figures.items():
            setattr(food, key, value)
    db.commit()
    return Done(added, changed, skipped, first_bad)
