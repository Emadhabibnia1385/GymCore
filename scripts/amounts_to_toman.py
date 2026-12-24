"""Turn amounts typed in thousands of Toman (6000 for six million) into whole Toman, once.

    python scripts/amounts_to_toman.py            # what would change
    python scripts/amounts_to_toman.py --apply

Only amounts under 100,000 are touched, so running it again changes nothing. It fixes the unit
of old rows, payments included; back the database up first.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import func, select, update  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db.session import session_scope  # noqa: E402
from app.models import Course, Expense, Payment  # noqa: E402

THOUSAND = 1000
UNDER = 100_000  # no fee or payment of this gym is this small in whole Toman
COLUMNS = (Course.tuition, Course.gym_fee, Payment.amount, Expense.amount)


def run(db: Session, apply: bool = False) -> dict[str, int]:
    """How many amounts change, by column."""
    changed = {}
    for column in COLUMNS:
        small = (column != 0) & (func.abs(column) < UNDER)
        changed[str(column)] = db.scalar(select(func.count()).where(small)) or 0
        if apply:
            db.execute(
                update(column.class_).where(small).values({column.key: column * THOUSAND})
                .execution_options(synchronize_session=False)
            )
    db.commit() if apply else db.rollback()
    db.expire_all()
    return changed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with session_scope() as session:
        for name, count in run(session, args.apply).items():
            print(f"{name}: {count}")
    print("done" if args.apply else "nothing changed; add --apply")
