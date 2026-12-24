"""Add foods from a table to the food bank.

    python scripts/import_foods.py [foods.csv]

Without a file it reads the starting bank, migrations/seed/foods.csv, which a migrated database
already has. Columns: name,units,kcal,protein,carbs,fat. The figures are per 100 grams, empty
when not known; units are «لیوان:245|قاشق غذاخوری:15», the usual one first, empty for grams only.
A food already in the bank is left as it is, so running it twice changes nothing.
"""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.exceptions import ConflictError  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.services import foods  # noqa: E402

BANK = Path(__file__).resolve().parent.parent / "migrations" / "seed" / "foods.csv"


def _units(text: str) -> list[dict]:
    pairs = (unit.rpartition(":") for unit in text.split("|") if unit)
    return [{"name": name, "grams": float(grams)} for name, _, grams in pairs]


def main(path: str | Path) -> None:
    added = kept = 0
    with SessionLocal() as db, open(path, encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            figures = {key: float(row[key]) if row[key] else None for key in foods.FIGURES}
            try:
                foods.save(db, None, row["name"], units=_units(row["units"]), **figures)
                added += 1
            except ConflictError:
                kept += 1
    print(f"added {added}, already there {kept}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else BANK)
