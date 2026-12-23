"""Import the old Laravel panel: a trial run first, the real one with --apply.

    .venv/bin/python scripts/import_laravel.py dump.sql [--photos FOLDER] [--report FILE]
        [--same OLD_ID=PERSON_ID ...] [--apply]

--same joins an old student to a person here when the phone cannot tell.
The report names students: keep it private, and delete the dump once the import is done.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.session import SessionLocal  # noqa: E402
from app.services import laravel_import, notifications  # noqa: E402


def _pair(raw: str) -> tuple[int, int]:
    old, person = raw.split("=")
    return int(old), int(person)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dump", type=Path)
    parser.add_argument("--photos", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--same", type=_pair, action="append", default=[])
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    notifications.enabled = False
    dump = args.dump.read_text(encoding="utf-8")
    with SessionLocal() as db:
        report = laravel_import.run(db, dump, args.photos, apply=args.apply, same=dict(args.same))
    text = report.text()
    if args.report:
        with open(os.open(args.report, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w",
                  encoding="utf-8") as file:
            file.write(text + "\n")
        print("\n".join(text.split("\n\n")[:2]))
        print(f"\nFull report: {args.report}")
    else:
        print(text)
    print("\nImported." if args.apply else "\nTrial run: nothing was saved.")


if __name__ == "__main__":
    main()
