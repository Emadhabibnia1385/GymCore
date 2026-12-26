"""Make two records of one human a single Person.

The same human can end up with several records: a coach signs in by owner id and never
shares a phone, then is added by phone, or writes from a second account. Merging moves
everything the extra record holds to the one that stays, then removes the extra record.

Rows are re-pointed, never edited: attendance and payments keep their dates and amounts.
The record that stays keeps its name and role; its empty fields are filled from the other.
Its role then covers every account it gains, so merging into a coach gives coach access to
the other record's Telegram and Bale accounts. That is why this is a command, not a button;
the one button is for an account a website form made, joined to a student (site_registrations.join).
"""

from __future__ import annotations

from collections import Counter

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.db.base import Base
from app.models import ApiKey, ImportLink, Person, Role
from app.services import persons as persons_service

_LINK_KINDS = ("person", "profile")  # import links whose new_id is a person


def person_columns():
    """Every column in the schema that points at a person, so a new table is never missed."""
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            if any(key.column.table is Person.__table__ for key in column.foreign_keys):
                yield table, column


def merge(db: Session, keep_id: int, extra_id: int, apply: bool = False) -> Counter:
    """Move `extra_id` into `keep_id`; returns how many rows moved, by table.

    Without `apply` everything is done and taken back. Refused when it would take a staff
    role away, lose a phone number, or when both hold something a person has only one of.
    """
    keep, extra = persons_service.get(db, keep_id), persons_service.get(db, extra_id)
    if keep.id == extra.id:
        raise ConflictError("هر دو یک نفرند")
    if extra.role != Role.CLIENT and keep.role == Role.CLIENT:
        raise ConflictError("پروندهٔ مربی باید بماند، نه پروندهٔ ورزشکار")
    phones = list(dict.fromkeys(
        p for p in (keep.phone, keep.phone2, extra.phone, extra.phone2) if p
    ))
    if len(phones) > 2:
        raise ConflictError("بیشتر از دو شماره دارند؛ اول شمارهٔ اضافه را پاک کن")
    if extra.avatar_version and not keep.avatar_version:
        raise ConflictError("عکس پروفایل روی پروندهٔ اضافه است؛ اول آن را جابه‌جا کن")
    notes = "\n".join(n for n in (keep.note, extra.note) if n)
    if len(notes) > 500:
        raise ConflictError("یادداشت‌ها روی هم جا نمی‌شوند؛ اول کوتاهشان کن")

    moved: Counter = Counter()
    try:
        extra.phone = None  # unique: free it before the other record takes it
        db.flush()
        keep.phone, keep.phone2 = (phones + [None, None])[:2]
        keep.note = notes or None
        keep.no_campaigns = keep.no_campaigns or extra.no_campaigns
        keep.no_sms = keep.no_sms or extra.no_sms
        keep.avatar_character = keep.avatar_character or extra.avatar_character
        db.flush()
        if keep.role != Role.CLIENT:  # a student's key must not wake up as the coach's
            db.execute(delete(ApiKey).where(ApiKey.person_id == extra_id))
        for table, column in person_columns():
            count = db.scalar(select(func.count()).select_from(table).where(column == extra_id))
            if count:
                db.execute(update(table).where(column == extra_id).values({column: keep_id}))
                moved[table.name] += count
        db.execute(
            update(ImportLink)
            .where(ImportLink.kind.in_(_LINK_KINDS), ImportLink.new_id == extra_id)
            .values(new_id=keep_id)
        )
        db.execute(delete(Person).where(Person.id == extra_id))
        db.commit() if apply else db.rollback()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "هر دو حساب ورود، مشخصات بدنی یا یک پکیج یکسان دارند؛ خودکار یکی نمی‌شوند"
        ) from exc
    except BaseException:
        db.rollback()
        raise
    db.expire_all()
    return moved
