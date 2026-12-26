"""Conversations on the web. An athlete reaches only their own; another's id is a 404."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.copy import chat_texts as T
from app.db.session import get_db
from app.models import ChatKind, ChatMessage, Conversation, FormVerdict, Person
from app.services import chat as service
from app.services import pictures

admin = APIRouter(prefix="/api/admin", tags=["chat"], dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me", tags=["chat"])


class ChatRow(BaseModel):
    id: int
    kind: ChatKind
    title: str
    person_id: int | None
    avatar: int = 0
    last: str | None
    at: str | None
    unread: int
    closed: bool
    can_write: bool


class ChatList(BaseModel):
    on: bool
    rows: list[ChatRow]


class MessageView(BaseModel):
    id: int
    mine: bool
    from_coach: bool
    author: str
    text: str | None
    file: str | None  # photo · video
    gone: bool  # it had a video, deleted by age
    exercise: str | None
    verdict: FormVerdict | None
    removed: bool
    at: str


class Thread(BaseModel):
    chat: ChatRow
    messages: list[MessageView]  # oldest first
    older: bool


class TextIn(BaseModel):
    text: str = Field(max_length=service.MAX_TEXT)


class ReadIn(BaseModel):
    up_to: int


class GroupIn(BaseModel):
    title: str = Field(max_length=200)
    member_ids: list[int] = Field(max_length=500)
    members_write: bool = True
    closed: bool = False


class MemberView(BaseModel):
    id: int
    name: str


class GroupView(GroupIn):
    members: list[MemberView]


class FormRow(BaseModel):
    chat_id: int
    student: str
    message: MessageView


class VerdictIn(BaseModel):
    verdict: FormVerdict
    text: str | None = Field(default=None, max_length=2000)


class SwitchIn(BaseModel):
    on: bool


class Done(BaseModel):
    ok: bool = True
    message: str


def _moment(value: datetime) -> str:
    return (value if value.tzinfo else value.replace(tzinfo=UTC)).isoformat()


def _row(line: service.Line, coach: bool) -> ChatRow:
    chat = line.conversation
    group = chat.kind == ChatKind.GROUP
    title = chat.title if group else chat.person.name if coach else T.COACH
    return ChatRow(
        id=chat.id, kind=chat.kind, title=title, person_id=chat.person_id if coach else None,
        avatar=chat.person.avatar_version if coach and not group else 0,
        last=service.excerpt(line.last)[:120] if line.last else None,
        at=_moment(line.last.created_at) if line.last else None, unread=line.unread,
        closed=chat.closed, can_write=not chat.closed and (coach or not group or chat.members_write)
    )


def _message(m: ChatMessage, reader: Person) -> MessageView:
    return MessageView(
        id=m.id, mine=m.author_id == reader.id, from_coach=m.from_coach, author=m.author.name,
        text=m.text, file=m.file_kind if m.file else None,
        gone=m.file_kind == "video" and m.file is None and not m.removed, exercise=m.exercise,
        verdict=m.verdict, removed=m.removed, at=_moment(m.created_at),
    )


def _thread(
    db: Session, chat: Conversation, reader: Person, coach: bool, before: int | None = None
) -> Thread:
    rows, older = service.messages(db, chat, reader.id, before)
    line = service.lines(db, [chat], reader.id)[0]
    return Thread(
        chat=_row(line, coach), messages=[_message(m, reader) for m in rows], older=older
    )


def _file(message: ChatMessage) -> FileResponse:
    path = service.path_of(message)
    return FileResponse(path, media_type=service.TYPES[path.suffix], headers={
        "Cache-Control": "private, max-age=604800", "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f'inline; filename="gymcore{path.suffix}"',
    })


def _send_file(
    db: Session, chat: Conversation, person: Person, file: UploadFile, text: str, kind: str,
    exercise: str, coach: bool,
) -> None:
    if kind == "video":
        service.say_video(db, chat, person, file.file, text, coach, exercise)
    else:
        content = file.file.read(pictures.MAX_BYTES + 1)
        service.say_photo(db, chat, person, content, text, coach)


# --- the athlete ---


@student.get("/chats", response_model=ChatList, operation_id="me_chats")
def my_chats(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> ChatList:
    return ChatList(
        on=service.is_on(db), rows=[_row(line, False) for line in service.of_athlete(db, person)]
    )


@student.get("/chats/{chat_id}", response_model=Thread, operation_id="me_chat")
def my_chat(
    chat_id: int, before: int | None = None, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Thread:
    return _thread(db, service.for_athlete(db, chat_id, person.id), person, False, before)


@student.post("/chats/{chat_id}/messages", response_model=Thread, operation_id="me_chat_send")
def send(
    chat_id: int, body: TextIn, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Thread:
    chat = service.for_athlete(db, chat_id, person.id)
    service.say(db, chat, person, body.text)
    return _thread(db, chat, person, False)


@student.post("/chats/{chat_id}/files", response_model=Thread, operation_id="me_chat_send_file")
def send_file(
    chat_id: int, file: UploadFile = File(), text: str = Form(default=""),
    kind: str = Form(default="photo"), exercise: str = Form(default="", max_length=200),
    person: Person = Depends(current_person), db: Session = Depends(get_db),
) -> Thread:
    chat = service.for_athlete(db, chat_id, person.id)
    _send_file(db, chat, person, file, text, kind, exercise, False)
    return _thread(db, chat, person, False)


@student.post("/chats/{chat_id}/read", response_model=Done, operation_id="me_chat_read")
def read(
    chat_id: int, body: ReadIn, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Done:
    service.mark_read(db, service.for_athlete(db, chat_id, person.id), person.id, body.up_to)
    return Done(message="")


@student.post("/chats/{chat_id}/leave", response_model=Done, operation_id="me_chat_leave")
def leave(
    chat_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Done:
    service.leave(db, chat_id, person.id)
    return Done(message=T.LEFT)


@student.delete(
    "/chats/{chat_id}/messages/{message_id}", response_model=Done, operation_id="me_chat_delete"
)
def take_back(
    chat_id: int, message_id: int, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Done:
    chat = service.for_athlete(db, chat_id, person.id)
    service.take_back(db, chat, message_id, person, False)
    return Done(message=T.DELETED)


@student.get("/chats/{chat_id}/messages/{message_id}/file", operation_id="me_chat_file")
def my_file(
    chat_id: int, message_id: int, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> FileResponse:
    chat = service.for_athlete(db, chat_id, person.id)
    answer = _file(service.message(db, chat, message_id, person.id))
    db.close()  # a slow phone must not hold the database while it downloads
    return answer


# --- the coach ---


@admin.get("/chats", response_model=ChatList, operation_id="chats_list")
def chats(person: Person = Depends(current_person), db: Session = Depends(get_db)) -> ChatList:
    return ChatList(
        on=service.is_on(db), rows=[_row(line, True) for line in service.of_coach(db, person.id)]
    )


@admin.put("/chats/switch", response_model=Done, operation_id="chats_switch")
def switch(body: SwitchIn, db: Session = Depends(get_db)) -> Done:
    service.set_on(db, body.on)
    return Done(message="")


@admin.get("/chats/forms", response_model=list[FormRow], operation_id="chats_forms")
def forms(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> list[FormRow]:
    return [
        FormRow(chat_id=m.conversation_id, student=m.author.name, message=_message(m, person))
        for m in service.forms(db)
    ]


@admin.post(
    "/chats/forms/{message_id}", response_model=Done, operation_id="chats_form_verdict"
)
def judge(
    message_id: int, body: VerdictIn, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Done:
    service.judge(db, message_id, person, body.verdict, body.text)
    return Done(message="")


@admin.post("/chats/students/{person_id}", response_model=ChatRow, operation_id="chat_open")
def open_chat(
    person_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> ChatRow:
    chat = service.direct(db, person_id)
    return _row(service.lines(db, [chat], person.id)[0], True)


@admin.post("/chats/groups", response_model=ChatRow, operation_id="chat_group_create")
def create_group(
    body: GroupIn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> ChatRow:
    chat = service.create_group(db, body.title, body.member_ids, body.members_write)
    return _row(service.lines(db, [chat], person.id)[0], True)


@admin.get("/chats/groups/{chat_id}", response_model=GroupView, operation_id="chat_group_get")
def get_group(chat_id: int, db: Session = Depends(get_db)) -> GroupView:
    chat = service.group(db, chat_id)
    people = service.members(db, chat)
    return GroupView(
        title=chat.title, member_ids=[p.id for p in people], members_write=chat.members_write,
        closed=chat.closed, members=[MemberView(id=p.id, name=p.name) for p in people],
    )


@admin.put("/chats/groups/{chat_id}", response_model=GroupView, operation_id="chat_group_edit")
def edit_group(chat_id: int, body: GroupIn, db: Session = Depends(get_db)) -> GroupView:
    service.edit_group(db, chat_id, **body.model_dump())
    return get_group(chat_id, db)


@admin.delete("/chats/groups/{chat_id}", response_model=Done, operation_id="chat_group_delete")
def delete_group(chat_id: int, db: Session = Depends(get_db)) -> Done:
    service.delete_group(db, chat_id)
    return Done(message=T.GROUP_DELETED)


@admin.get("/chats/{chat_id}", response_model=Thread, operation_id="chat_get")
def chat(
    chat_id: int, before: int | None = None, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Thread:
    return _thread(db, service.for_coach(db, chat_id), person, True, before)


@admin.post("/chats/{chat_id}/messages", response_model=Thread, operation_id="chat_send")
def coach_send(
    chat_id: int, body: TextIn, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Thread:
    row = service.for_coach(db, chat_id)
    service.say(db, row, person, body.text, coach=True)
    return _thread(db, row, person, True)


@admin.post("/chats/{chat_id}/files", response_model=Thread, operation_id="chat_send_file")
def coach_send_file(
    chat_id: int, file: UploadFile = File(), text: str = Form(default=""),
    kind: str = Form(default="photo"), person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Thread:
    row = service.for_coach(db, chat_id)
    _send_file(db, row, person, file, text, kind, "", True)
    return _thread(db, row, person, True)


@admin.post("/chats/{chat_id}/read", response_model=Done, operation_id="chat_read")
def coach_read(
    chat_id: int, body: ReadIn, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Done:
    service.mark_read(db, service.for_coach(db, chat_id), person.id, body.up_to)
    return Done(message="")


@admin.delete(
    "/chats/{chat_id}/messages/{message_id}", response_model=Done, operation_id="chat_delete"
)
def coach_take_back(
    chat_id: int, message_id: int, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> Done:
    service.take_back(db, service.for_coach(db, chat_id), message_id, person, True)
    return Done(message=T.DELETED)


@admin.get("/chats/{chat_id}/messages/{message_id}/file", operation_id="chat_file")
def coach_file(
    chat_id: int, message_id: int, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> FileResponse:
    answer = _file(service.message(db, service.for_coach(db, chat_id), message_id, person.id))
    db.close()
    return answer
