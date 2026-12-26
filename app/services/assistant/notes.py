"""What the coach's assistant learned, as short sentences the coach can read and delete.

Nothing trains a model: the sentences go into its prompt. They come only from the coach's own
words, by the assistant's `remember` or by a correction he writes under a wrong answer.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.copy import assistant_texts as T
from app.core.exceptions import NotFoundError, ValidationError
from app.models import AssistantNote

MOST = 100  # the oldest gives way
LONGEST = 400
_PRIVATE = re.compile(r"[\d۰-۹٠-٩][\d۰-۹٠-٩ \-]{7,}[\d۰-۹٠-٩]|https?://|\bsk-")


def list_all(db: Session) -> list[AssistantNote]:
    return list(db.scalars(select(AssistantNote).order_by(AssistantNote.id)))


def add(db: Session, text: str) -> AssistantNote:
    text = " ".join(text.split())[:LONGEST]
    if not text:
        raise ValidationError(T.NOTE_EMPTY)
    if _PRIVATE.search(text):
        raise ValidationError(T.NOTE_PRIVATE)
    rows = list_all(db)
    same = next((row for row in rows if row.text == text), None)
    if same is not None:
        return same
    for old in rows[:max(len(rows) - MOST + 1, 0)]:
        db.delete(old)
    row = AssistantNote(text=text)
    db.add(row)
    db.commit()
    return row


def delete(db: Session, note_id: int) -> None:
    row = db.get(AssistantNote, note_id)
    if row is None:
        raise NotFoundError(T.NOTE_NOT_FOUND)
    db.delete(row)
    db.commit()
