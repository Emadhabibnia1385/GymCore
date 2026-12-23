"""Join records that are the same human: a trial run first, the real one with --apply.

    .venv/bin/python scripts/merge_persons.py KEEP EXTRA [EXTRA ...] [--apply]

KEEP stays, with its name and role; each EXTRA gives it everything and is removed. The
accounts it gains get its role: merging into a coach gives them coach access. Back up first.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.exceptions import DomainError  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.services import person_merge  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keep", type=int)
    parser.add_argument("extra", type=int, nargs="+")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with SessionLocal() as db:
        for extra in args.extra:
            try:
                moved = person_merge.merge(db, args.keep, extra, apply=args.apply)
            except DomainError as exc:
                sys.exit(f"{extra} → {args.keep}: {exc}")
            print(f"{extra} → {args.keep}: {dict(moved)}")
    print("Merged." if args.apply else "Trial run: nothing was saved.")


if __name__ == "__main__":
    main()
