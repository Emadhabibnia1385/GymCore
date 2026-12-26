"""How many athletes a coach's subscription covers: those with a running course.

Someone without one costs nothing and is never counted, so a coach can keep every past athlete.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import tenancy
from app.core.exceptions import ConflictError
from app.models import Course, CourseStatus

FULL = (
    "اشتراکت برای {n} ورزشکار با دورهٔ فعال است و پر شده. "
    "از «اشتراک من» پلن بزرگ‌تری بگیر یا یک دورهٔ تمام‌شده را ببند."
)


def used(db: Session, except_person: int | None = None) -> int:
    stmt = select(func.count(func.distinct(Course.client_id))).where(
        Course.status == CourseStatus.ACTIVE
    )
    if except_person is not None:
        stmt = stmt.where(Course.client_id != except_person)
    return db.scalar(stmt) or 0


def check_room(db: Session, person_id: int) -> None:
    """Before a course starts. Another course for someone who is training is always fine."""
    limit = tenancy.current().athletes
    if limit is None or used(db, except_person=person_id) < limit:
        return
    raise ConflictError(FULL.format(n=limit))
