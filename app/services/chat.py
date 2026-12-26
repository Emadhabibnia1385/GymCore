"""Conversations inside the panel, and the videos an athlete sends to have their form checked.

- Each athlete has one conversation with the coach; groups are the coach's. Whatever an athlete
  asks for is looked up through their own membership, so another's conversation does not exist.
- Unread is counted from one number per member. The bot tells a reader once, when the first
  unread message arrives, and is quiet until they have looked.
- Photos are re-encoded without their metadata. A video is kept as it was sent, which may hold
  the place it was filmed, so videos go to the coach alone, never to a group. They are deleted
  after `VIDEO_DAYS`.
"""

from __future__ import annotations

import shutil
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import BinaryIO

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.copy import chat_texts as T
from app.core.config import get_settings
from app.core.exceptions import (
    ConflictError,
    NotFoundError,
    UnavailableError,
    ValidationError,
)
from app.models import (
    ChatKind,
    ChatMember,
    ChatMessage,
    Conversation,
    FormVerdict,
    Person,
    Role,
)
from app.models.setting import KEY_CHAT_ON
from app.services import notifications, pictures
from app.services import settings as settings_service

MAX_TEXT = 4000
MAX_VIDEO_MB = 20  # deploy/nginx/gymcore.conf lets 22 MB through
VIDEO_DAYS = 90
PAGE = 40
PER_MINUTE = 20
_EXCERPT = 300
_ROOM = 1024**3  # what must stay free on the disk after a video
TYPES = {
    ".webp": "image/webp", ".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
}


def is_on(db: Session) -> bool:
    return settings_service.get_bool(db, KEY_CHAT_ON)


def set_on(db: Session, on: bool) -> None:
    settings_service.set_value(db, KEY_CHAT_ON, "1" if on else "0")


def folder() -> Path:
    return get_settings().upload_dir / "chat"


def path_of(message: ChatMessage) -> Path:
    path = folder() / message.file if message.file and not message.removed else None
    if path is None or not path.is_file():
        raise NotFoundError(T.FILE_MISSING)
    return path


# --- who is in what ---


def _student(db: Session, person_id: int) -> Person:
    person = db.get(Person, person_id)
    if person is None or person.role != Role.CLIENT:
        raise NotFoundError(T.STUDENT_NOT_FOUND)
    return person


def direct(db: Session, person_id: int) -> Conversation:
    """The athlete's conversation with the coach, made the first time it is needed."""
    person = _student(db, person_id)
    where = select(Conversation).where(Conversation.person_id == person.id)
    row = db.scalar(where)
    if row is None:
        row = Conversation(kind=ChatKind.DIRECT, person_id=person.id)
        row.members = [ChatMember(person_id=person.id)]
        db.add(row)
        try:
            db.commit()
        except IntegrityError:  # opened from two places at once
            db.rollback()
            row = db.scalar(where)
    return row


def for_athlete(db: Session, conversation_id: int, person_id: int) -> Conversation:
    """The conversation, if this athlete is in it."""
    if not is_on(db):
        raise NotFoundError(T.OFF)
    row = db.scalar(
        select(Conversation).join(ChatMember).where(
            Conversation.id == conversation_id, ChatMember.person_id == person_id
        )
    )
    if row is None:
        raise NotFoundError(T.NOT_FOUND)
    return row


def for_coach(db: Session, conversation_id: int) -> Conversation:
    row = db.get(Conversation, conversation_id)
    if row is None:
        raise NotFoundError(T.NOT_FOUND)
    return row


def _athlete_ids(db: Session, ids: list[int]) -> set[int]:
    wanted = set(ids)
    if not wanted:
        raise ValidationError(T.NO_MEMBERS)
    found = set(db.scalars(
        select(Person.id).where(Person.id.in_(wanted), Person.role == Role.CLIENT)
    ))
    if found != wanted:
        raise NotFoundError(T.STUDENT_NOT_FOUND)
    return found


def _group_title(raw: str | None) -> str:
    title = " ".join((raw or "").split())[:80]
    if not title:
        raise ValidationError(T.TITLE)
    return title


def create_group(
    db: Session, title: str, member_ids: list[int], members_write: bool = True
) -> Conversation:
    row = Conversation(
        kind=ChatKind.GROUP, title=_group_title(title), members_write=members_write,
        members=[ChatMember(person_id=i) for i in _athlete_ids(db, member_ids)],
    )
    db.add(row)
    db.commit()
    return row


def group(db: Session, conversation_id: int) -> Conversation:
    row = for_coach(db, conversation_id)
    if row.kind != ChatKind.GROUP:
        raise NotFoundError(T.NOT_FOUND)
    return row


def edit_group(
    db: Session, conversation_id: int, title: str, member_ids: list[int],
    members_write: bool, closed: bool = False,
) -> Conversation:
    row = group(db, conversation_id)
    wanted = _athlete_ids(db, member_ids)
    row.title, row.members_write, row.closed = _group_title(title), members_write, closed
    now = {m.person_id: m for m in row.members if m.person.role == Role.CLIENT}
    for person_id in now.keys() - wanted:
        row.members.remove(now[person_id])
    # A newcomer starts at the end: what was said before they came is not theirs to read.
    row.members += [
        ChatMember(person_id=i, last_read_id=row.last_id, from_id=row.last_id)
        for i in wanted - now.keys()
    ]
    db.commit()
    return row


def delete_group(db: Session, conversation_id: int) -> None:
    row = group(db, conversation_id)
    files = _files(row.messages)
    db.delete(row)
    db.commit()
    _remove(files)


def leave(db: Session, conversation_id: int, person_id: int) -> None:
    row = for_athlete(db, conversation_id, person_id)
    if row.kind != ChatKind.GROUP:
        raise NotFoundError(T.NOT_FOUND)
    db.execute(delete(ChatMember).where(
        ChatMember.conversation_id == row.id, ChatMember.person_id == person_id
    ))
    db.commit()


# --- the lists ---


@dataclass(frozen=True)
class Line:
    conversation: Conversation
    last: ChatMessage | None
    unread: int


def lines(db: Session, rows: list[Conversation], reader_id: int) -> list[Line]:
    if not rows:
        return []
    ids = [row.id for row in rows]
    places = {
        m.conversation_id: m for m in db.scalars(select(ChatMember).where(
            ChatMember.person_id == reader_id, ChatMember.conversation_id.in_(ids)))
    }
    last = {
        m.id: m for m in db.scalars(
            select(ChatMessage).options(selectinload(ChatMessage.author))
            .where(ChatMessage.id.in_([row.last_id for row in rows if row.last_id]))
        )
    }
    found = []
    for row in rows:
        place = places.get(row.id)
        read = place.last_read_id if place else 0
        unread = 0
        if row.last_id > read:
            unread = db.scalar(select(func.count(ChatMessage.id)).where(
                ChatMessage.conversation_id == row.id, ChatMessage.id > read,
                ChatMessage.author_id != reader_id, ChatMessage.removed.is_(False),
            ))
        newest = last.get(row.last_id)
        if place and newest is not None and newest.id <= place.from_id:
            newest = None
        found.append(Line(row, newest, unread))
    return found


def of_athlete(db: Session, person: Person) -> list[Line]:
    """The coach first, then the groups, the newest on top."""
    if not is_on(db):
        return []
    if person.role == Role.CLIENT:
        direct(db, person.id)
    rows = db.scalars(
        select(Conversation).join(ChatMember).where(ChatMember.person_id == person.id)
        .order_by(Conversation.last_id.desc(), Conversation.id.desc())
    ).all()
    return sorted(lines(db, rows, person.id), key=lambda line: line.conversation.kind.value)


def of_coach(db: Session, coach_id: int) -> list[Line]:
    """Every group, and every athlete a word was exchanged with; the newest on top."""
    rows = db.scalars(
        select(Conversation).options(selectinload(Conversation.person))
        .where((Conversation.last_id > 0) | (Conversation.kind == ChatKind.GROUP))
        .order_by(Conversation.last_id.desc(), Conversation.id.desc())
    ).all()
    return lines(db, rows, coach_id)


def unread(db: Session, person: Person, coach: bool) -> int:
    if not is_on(db):
        return 0
    rows = of_coach(db, person.id) if coach else of_athlete(db, person)
    return sum(1 for line in rows if line.unread)


def members(db: Session, row: Conversation) -> list[Person]:
    return list(db.scalars(
        select(Person).join(ChatMember, ChatMember.person_id == Person.id)
        .where(ChatMember.conversation_id == row.id, Person.role == Role.CLIENT)
        .order_by(Person.name)
    ))


# --- the messages ---


def _place(db: Session, row: Conversation, person_id: int) -> ChatMember | None:
    return db.scalar(select(ChatMember).where(
        ChatMember.conversation_id == row.id, ChatMember.person_id == person_id
    ))


def messages(
    db: Session, row: Conversation, reader_id: int, before: int | None = None
) -> tuple[list[ChatMessage], bool]:
    """Oldest first, at most a page ending before `before`; and whether older ones remain."""
    place = _place(db, row, reader_id)
    stmt = (
        select(ChatMessage).options(selectinload(ChatMessage.author))
        .where(ChatMessage.conversation_id == row.id,
               ChatMessage.id > (place.from_id if place else 0))
        .order_by(ChatMessage.id.desc()).limit(PAGE + 1)
    )
    if before is not None:
        stmt = stmt.where(ChatMessage.id < before)
    found = db.scalars(stmt).all()
    return list(reversed(found[:PAGE])), len(found) > PAGE


def message(db: Session, row: Conversation, message_id: int, reader_id: int) -> ChatMessage:
    found = db.get(ChatMessage, message_id)
    place = _place(db, row, reader_id)
    if (
        found is None or found.conversation_id != row.id
        or (place is not None and found.id <= place.from_id)
    ):
        raise NotFoundError(T.MESSAGE_NOT_FOUND)
    return found


def mark_read(db: Session, row: Conversation, person_id: int, up_to: int) -> None:
    """Up to the message on the reader's screen, never one that arrived meanwhile."""
    up_to = min(up_to, row.last_id)
    place = _place(db, row, person_id)
    if place is None:  # the coach's own place in a conversation, made when he first opens it
        db.add(ChatMember(conversation_id=row.id, person_id=person_id, last_read_id=up_to))
    elif place.last_read_id < up_to:
        place.last_read_id = up_to
    else:
        return
    try:
        db.commit()
    except IntegrityError:
        db.rollback()


def _may_write(row: Conversation, coach: bool) -> None:
    if row.closed:
        raise ConflictError(T.CLOSED)
    if not coach and row.kind == ChatKind.GROUP and not row.members_write:
        raise ConflictError(T.READ_ONLY)


def _not_flooding(db: Session, author: Person, coach: bool) -> None:
    if coach:
        return
    since = datetime.now(UTC) - timedelta(minutes=1)
    if db.scalar(select(func.count(ChatMessage.id)).where(
        ChatMessage.author_id == author.id, ChatMessage.created_at >= since
    )) >= PER_MINUTE:
        raise ConflictError(T.TOO_FAST)


def _text(raw: str | None) -> str | None:
    text = (raw or "").strip()
    if len(text) > MAX_TEXT:
        raise ValidationError(T.TOO_LONG.format(n=MAX_TEXT))
    return text or None


def say(
    db: Session, row: Conversation, author: Person, text: str | None, coach: bool = False,
    file: str | None = None, file_kind: str | None = None, exercise: str | None = None,
) -> ChatMessage:
    text = _text(text)
    if text is None and file is None:
        raise ValidationError(T.EMPTY)
    _may_write(row, coach)
    _not_flooding(db, author, coach)
    found = ChatMessage(
        conversation_id=row.id, author_id=author.id, from_coach=coach, text=text, file=file,
        file_kind=file_kind, exercise=exercise,
        verdict=FormVerdict.WAITING if exercise else None, created_at=datetime.now(UTC),
    )
    waiting = _quiet(db, row, author, coach)
    db.add(found)
    db.flush()
    db.execute(update(Conversation).where(
        Conversation.id == row.id, Conversation.last_id < found.id
    ).values(last_id=found.id))
    db.commit()
    db.refresh(row)
    _announce(db, row, found, waiting)
    return found


def say_photo(
    db: Session, row: Conversation, author: Person, content: bytes, text: str | None = None,
    coach: bool = False,
) -> ChatMessage:
    _may_write(row, coach)
    name = f"{uuid.uuid4().hex}.webp"
    path = folder() / name
    pictures.save(content, path, 1600)
    try:
        return say(db, row, author, text, coach, name, "photo")
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def _video_ending(head: bytes) -> str:
    """What the file really is, whatever it is called."""
    if head[4:8] == b"ftyp":
        return ".mov" if head[8:12] == b"qt  " else ".mp4"
    if head[:4] == b"\x1a\x45\xdf\xa3" and b"webm" in head[:64]:
        return ".webm"
    raise ValidationError(T.VIDEO_KIND)


def say_video(
    db: Session, row: Conversation, author: Person, source: BinaryIO, text: str | None = None,
    coach: bool = False, exercise: str | None = None,
) -> ChatMessage:
    """A video, and with `exercise` one the coach is asked to judge."""
    if row.kind != ChatKind.DIRECT:
        raise ValidationError(T.VIDEO_GROUP)
    _may_write(row, coach)
    exercise = " ".join((exercise or "").split())[:150] or None
    head = source.read(64)
    name = f"{uuid.uuid4().hex}{_video_ending(head)}"
    folder().mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(folder()).free < _ROOM:
        raise UnavailableError(T.DISK)
    path = folder() / name
    try:
        size = len(head)
        with path.open("wb") as out:
            out.write(head)
            while part := source.read(1024 * 1024):
                size += len(part)
                if size > MAX_VIDEO_MB * 1024 * 1024:
                    raise ValidationError(T.VIDEO_LARGE.format(n=MAX_VIDEO_MB))
                out.write(part)
        return say(db, row, author, text, coach, name, "video", None if coach else exercise)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def take_back(db: Session, row: Conversation, message_id: int, person: Person, coach: bool) -> None:
    """The author's own message; the coach may also take one out of a group."""
    found = message(db, row, message_id, person.id)
    if found.author_id != person.id and not (coach and row.kind == ChatKind.GROUP):
        raise ConflictError(T.NOT_YOURS)
    files = _files([found])
    found.removed, found.text, found.file, found.verdict = True, None, None, None
    db.commit()
    _remove(files)


# --- the coach's eye on a movement ---


def forms(db: Session) -> list[ChatMessage]:
    """Videos waiting for a verdict, the longest waiting first."""
    return list(db.scalars(
        select(ChatMessage).options(selectinload(ChatMessage.author))
        .where(ChatMessage.verdict == FormVerdict.WAITING, ChatMessage.removed.is_(False))
        .order_by(ChatMessage.id)
    ))


def judge(
    db: Session, message_id: int, coach: Person, verdict: FormVerdict, text: str | None = None
) -> ChatMessage:
    found = db.get(ChatMessage, message_id)
    if found is None or found.exercise is None or found.removed:
        raise NotFoundError(T.NOT_A_FORM)
    if verdict == FormVerdict.WAITING:
        raise ValidationError(T.NOT_A_FORM)
    said = T.VERDICT[verdict.value].format(exercise=found.exercise)
    note = _text(text)
    answer = say(
        db, found.conversation, coach, f"{said}\n{note}"[:MAX_TEXT] if note else said, coach=True
    )
    found.verdict = verdict
    db.commit()
    return answer


# --- telling the other side ---


def excerpt(found: ChatMessage) -> str:
    if found.exercise:
        words = T.FORM.format(exercise=found.exercise)
    else:
        words = {"photo": T.PHOTO, "video": T.VIDEO}.get(found.file_kind or "", "")
    text = found.text or ""
    text = text if len(text) <= _EXCERPT else f"{text[:_EXCERPT]}…"
    return "\n".join(part for part in (words, text) if part)


def _quiet(db: Session, row: Conversation, author: Person, coach: bool) -> set[int]:
    """Readers with nothing unread yet: the ones the bot tells. Asked before the message is in."""
    readers = db.execute(
        select(ChatMember.person_id, ChatMember.last_read_id).join(Person)
        .where(ChatMember.conversation_id == row.id, ChatMember.person_id != author.id,
               (Person.role == Role.CLIENT) if coach else (Person.role != Role.CLIENT))
    ).all()
    theirs = db.scalar(select(func.max(ChatMessage.id)).where(
        ChatMessage.conversation_id == row.id, ChatMessage.from_coach.is_(coach),
        ChatMessage.removed.is_(False),
    )) or 0
    told = {person_id for person_id, read in readers if read >= theirs}
    if not coach and not readers and theirs == 0:
        told.add(0)  # the coach has never opened it, and this is its first message
    return told


def _announce(db: Session, row: Conversation, found: ChatMessage, waiting: set[int]) -> None:
    if not waiting:
        return
    base = get_settings().app_base_url.rstrip("/")
    link = T.OPEN.format(url=f"{base}/chat?c={row.id}") if base else ""
    group = row.kind == ChatKind.GROUP
    text = excerpt(found)
    if found.from_coach:
        words = (T.TO_ATHLETE_GROUP if group else T.TO_ATHLETE).format(title=row.title, text=text)
        for person in db.scalars(select(Person).where(Person.id.in_(waiting))):
            notifications.notify_person(db, person, words + link)
    else:
        words = (T.TO_COACH_GROUP if group else T.TO_COACH).format(
            title=row.title, name=found.author.name, text=text
        )
        notifications.notify_owner(words + link)


# --- files ---


def _files(rows: list[ChatMessage]) -> list[Path]:
    return [folder() / m.file for m in rows if m.file]


def _remove(files: list[Path]) -> None:
    for path in files:
        path.unlink(missing_ok=True)


def files_of(db: Session, person_id: int) -> list[Path]:
    """What goes when an athlete is deleted: their own messages, and the whole direct talk."""
    return _files(list(db.scalars(
        select(ChatMessage).join(Conversation).where(
            (ChatMessage.author_id == person_id) | (Conversation.person_id == person_id)
        )
    )))


def drop_old_videos(db: Session) -> int:
    """The worker's part: the message stays, and says that its video is gone."""
    before = datetime.now(UTC) - timedelta(days=VIDEO_DAYS)
    rows = list(db.scalars(select(ChatMessage).where(
        ChatMessage.file_kind == "video", ChatMessage.file.is_not(None),
        ChatMessage.created_at < before,
    )))
    files = _files(rows)
    for row in rows:
        row.file = None
        if row.verdict == FormVerdict.WAITING:
            row.verdict = None
    db.commit()
    _remove(files)
    return len(rows)
