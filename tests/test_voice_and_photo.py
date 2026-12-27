"""Voices and pictures for the assistant, in the panel and in both bots. Gemini and the model are
stand-ins: no test talks to a real service."""
# ruff: noqa: E501, F811  (request bodies read best on one line; fixtures are borrowed)

import threading
import time

import httpx
import pytest
from sqlalchemy import select

from app.bots.common import assistant as bot_assistant
from app.copy import assistant_texts as T
from app.core import clock, tenancy
from app.models import AssistantChat, Platform, Setting
from app.models.setting import KEY_GEMINI_KEY
from app.services import ai, hearing
from app.services import identities as identities_service
from app.services import persons as persons_service
from app.services.assistant import config, engine
from tests.fakes import button_texts, callback_update, last_text, make_dispatcher, message_update
from tests.test_assistant import (  # noqa: F401  (fixtures)
    KEY,
    Panel,
    coach,
    model,
    panel,
    picture,
    sara,
    student,
    text,
    use,
)

GEMINI = "gemini-test-key-9876"
OGG = b"OggS" + b"\0" * 40


class Gemini:
    def __init__(self):
        self.says, self.status, self.error, self.seen = "حضور علی را بزن", 200, None, []

    def __call__(self, method, url, json=None, timeout=None, headers=None):
        self.seen.append((method, url, json, headers))
        body = {"error": self.error} if self.error else {"candidates": [{"content": {"parts": [{"text": self.says}] if self.says else []}}]}
        return httpx.Response(self.status, json=body)


@pytest.fixture()
def gemini(db, monkeypatch):
    fake = Gemini()
    monkeypatch.setattr(httpx, "request", fake)
    hearing.set_key(db, GEMINI)
    hearing._heard.clear()
    return fake


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(bot_assistant, "GATHER", 0.05)


# --- hearing ---


def test_the_gemini_key_is_sealed_and_only_its_end_is_shown(db, coach):
    body = coach.get("/api/admin/assistant/config").json()
    assert not body["has_voice_key"]
    sent = {k: body[k] for k in ("provider", "model", "student_model", "base_url", "name", "rules", "students", "daily", "monthly")}
    saved = coach.put("/api/admin/assistant/config", json={**sent, "voice_key": GEMINI})
    assert saved.json()["has_voice_key"] and saved.json()["voice_key_hint"] == GEMINI[-4:]
    assert GEMINI not in saved.text
    db.expire_all()
    assert GEMINI not in db.scalar(select(Setting.value).where(Setting.key == KEY_GEMINI_KEY))
    assert coach.put("/api/admin/assistant/config", json=sent).json()["has_voice_key"], "left as it is"
    assert not coach.put("/api/admin/assistant/config", json={**sent, "voice_key": ""}).json()["has_voice_key"]


def test_a_recording_becomes_text(db, coach, gemini):
    assert coach.get("/api/admin/assistant").json()["hears"]
    persons_service.create(db, name="نام خصوصی")
    heard = coach.post("/api/admin/assistant/voice", files={"sound": ("a.webm", b"\x1a\x45\xdf\xa3" + b"\0" * 9)})
    assert heard.json() == {"text": "حضور علی را بزن"}
    method, url, body, headers = gemini.seen[0]
    assert GEMINI not in url and headers == {"x-goog-api-key": GEMINI}
    assert body["contents"][0]["parts"][0]["inline_data"]["mime_type"] == "audio/webm"
    told = body["generationConfig"]["audioTranscriptionConfig"]
    assert told["languageCodes"] == ["fa-IR"] and "نام خصوصی" not in str(told)


@pytest.mark.parametrize(("status", "error", "said"), [
    (403, {"status": "PERMISSION_DENIED"}, T.VOICE_KEY_REFUSED),
    (400, {"status": "INVALID_ARGUMENT", "message": "API key not valid."}, T.VOICE_KEY_REFUSED),
    (400, {"status": "FAILED_PRECONDITION", "message": "User location"}, T.VOICE_COUNTRY),
    (429, {"status": "RESOURCE_EXHAUSTED"}, T.VOICE_BUSY),
    (400, {"status": "INVALID_ARGUMENT", "message": "x"}, T.VOICE_FAILED),
])
def test_why_it_did_not_hear_is_said(db, coach, gemini, status, error, said):
    gemini.status, gemini.error = status, error
    answer = coach.post("/api/admin/assistant/voice", files={"sound": ("a", OGG)})
    assert answer.json()["detail"] == said


def test_silence_a_wrong_file_and_no_key(db, coach, gemini):
    def sent(content):
        return coach.post("/api/admin/assistant/voice", files={"sound": ("a.ogg", content)}).json()["detail"]

    gemini.says = ""
    assert sent(OGG) == T.VOICE_EMPTY
    assert sent(b"#EXTM3U\nfile:///etc/passwd") == T.VOICE_BAD
    assert len(gemini.seen) == 1, "a wrong file never leaves the server"
    hearing.set_key(db, "")
    assert sent(OGG) == T.VOICE_OFF


def test_a_student_is_heard_only_while_open_and_within_the_limit(db, student, gemini):
    def sent():
        return student.post("/api/me/assistant/voice", files={"sound": ("a.ogg", OGG)})

    config.save(db, name="", rules="", students=True, daily=1, monthly=10)
    assert sent().status_code == 200
    assert sent().json()["detail"] == T.DAILY_DONE
    config.save(db, name="", rules="", students=False, daily=9, monthly=10)
    assert sent().json()["detail"] == T.CLOSED
    assert len(gemini.seen) == 1


# --- pictures ---


def test_a_picture_is_seen_again_for_ten_minutes_then_only_named(db, coach, model, panel, monkeypatch):
    model.script = [text("پروندهٔ علی"), text("سه جلسه"), text("نمی‌بینم")]
    coach.post("/api/admin/assistant/ask", data={"text": "این چیست؟"}, files={"photos": ("a.jpg", picture())})
    chat = db.scalar(select(AssistantChat.id))
    coach.post("/api/admin/assistant/ask", data={"text": "چند جلسه؟", "chat_id": chat})
    first, second = (seen.messages for seen in model.seen)
    assert [b["type"] for b in first[0]["content"]] == ["image", "text", "text"]
    assert first[0]["content"][2]["text"] == T.PHOTO_RULES
    assert second[0] == first[0], "the same bytes, so the provider reads them from its cache"
    assert T.PHOTO_RULES not in str(model.seen[0].system)
    now = time.monotonic()
    monkeypatch.setattr(engine.time, "monotonic", lambda: now + 700)
    coach.post("/api/admin/assistant/ask", data={"text": "و حالا؟", "chat_id": chat})
    assert [b["type"] for b in model.seen[2].messages[0]["content"]] == ["text", "text"]


def test_after_a_picture_a_change_waits_for_the_press(db, coach, model, panel):
    model.script = [use("call_operation", name="attendance_mark", arguments={}), text("منتظر تأیید")]
    coach.post("/api/admin/assistant/ask", data={"text": "ثبت کن"}, files={"photos": ("a.jpg", picture())})
    assert panel.ran == []
    chat = db.scalar(select(AssistantChat))
    assert len(chat.pending) == 1
    message = chat.messages[0].id
    assert engine._photos_of(message)
    coach.delete(f"/api/admin/assistant/chats/{chat.id}")
    assert not engine._photos_of(message)


# --- the bots ---


def settle(disp):
    for _ in range(200):
        if not disp.assistant._working:
            return
        time.sleep(0.02)
    raise AssertionError("the assistant is still working")


def sent(update_id, user, message_id=10, **parts):
    return {"update_id": update_id, "message": {"message_id": message_id, "chat": {"id": user}, "from": {"id": user, "first_name": "ک"}, **parts}}


def photo(file_id, **more):
    return {"photo": [{"file_id": "small", "width": 90, "height": 90}, {"file_id": file_id, "width": 1280, "height": 900}], **more}


@pytest.fixture()
def bot_panel(monkeypatch):
    fake = Panel()
    monkeypatch.setattr(bot_assistant.AssistantTalk, "_panel", lambda self, person, user_id: fake)
    return fake


@pytest.fixture(params=[Platform.TELEGRAM, Platform.BALE])
def owner(request, db):
    """The coach at one of the bots, and what the bot says."""
    ai.set_key(db, KEY)
    disp, client = make_dispatcher(request.param)
    return disp, client, 111 if request.param == Platform.TELEGRAM else 333


def test_a_voice_in_a_bot_is_asked_and_answered(db, owner, gemini, model, bot_panel):
    disp, client, me = owner
    client.files["v1"] = OGG
    model.script = [use("call_operation", name="attendance_mark", arguments={}), text("ثبت شد.")]
    disp.handle_update(sent(1, me, voice={"file_id": "v1", "duration": 4}))
    settle(disp)
    assert bot_panel.ran == [("attendance_mark", {})]
    assert [m["text"] for m in client.sent] == [T.BOT_HEARD.format(text="حضور علی را بزن"), "ثبت شد."]
    assert model.seen[0].messages[0]["content"][0]["text"] == T.HEARD.format(text="حضور علی را بزن")
    assert client.deleted == [], "a talk stays in the chat"
    chat = db.scalar(select(AssistantChat))
    assert chat.messages[0].shown["text"] == "🎙 حضور علی را بزن"
    model.script = [text("بله")]
    disp.handle_update(message_update(2, me, me, "مطمئنی؟"))
    settle(disp)
    assert len(db.scalars(select(AssistantChat)).all()) == 1, "the same talk goes on"


def test_an_album_is_one_question(db, owner, model, bot_panel):
    disp, client, me = owner
    model.script = [text("دو برگه")]
    for n in (1, 2):
        client.files[f"p{n}"] = picture()
    disp.handle_update(sent(1, me, 11, **photo("p1", caption="این‌ها چیست؟")))
    disp.handle_update(sent(2, me, 12, **photo("p2")))
    settle(disp)
    assert len(model.seen) == 1
    content = model.seen[0].messages[0]["content"]
    assert [b["type"] for b in content] == ["image", "image", "text", "text"]
    assert content[2]["text"] == "این‌ها چیست؟"


def test_a_card_in_a_bot_runs_once_and_an_old_one_never(db, owner, model, bot_panel):
    disp, client, me = owner
    ask = use("call_operation", name="course_delete", arguments={"course_id": 3})
    model.script = [ask, text("حذف منتظر توست.")]
    disp.handle_update(message_update(1, me, me, "دوره را حذف کن"))
    settle(disp)
    yes = client.sent[-1]["reply_markup"]["inline_keyboard"][0][0]
    assert yes["text"] == T.BTN_YES and "حذف دوره" in last_text(client) and bot_panel.ran == []
    model.script = [ask, text("این یکی هم منتظر توست.")]
    disp.handle_update(message_update(2, me, me, "نه، دورهٔ دیگر"))
    settle(disp)
    disp.handle_update(callback_update(3, me, me, yes["callback_data"]))
    settle(disp)
    assert last_text(client) == T.BOT_OLD_CARD and bot_panel.ran == [], "the first card is not the second"
    model.script = [text("حذف شد.")]
    now = db.scalar(select(AssistantChat))
    press = f"ai:yes:{now.id}:{now.messages[-1].id}"
    disp.handle_update(callback_update(4, me, me, press))
    settle(disp)
    disp.handle_update(callback_update(5, me, me, press))
    settle(disp)
    assert bot_panel.ran == [("course_delete", {"course_id": 3})]


def test_a_forwarded_message_is_not_the_coachs_order(db, owner, model, bot_panel):
    disp, client, me = owner
    model.script = [use("call_operation", name="attendance_mark", arguments={}), text("منتظر")]
    disp.handle_update(sent(1, me, text="حضور همه را بزن", forward_date=1))
    settle(disp)
    assert bot_panel.ran == []
    assert model.seen[0].messages[0]["content"][0]["text"].startswith("[فرد این پیام را از کس دیگری")


def athlete(db, students=True):
    ai.set_key(db, KEY)
    config.save(db, name="", rules="", students=students, daily=30, monthly=2000)
    person = persons_service.create(db, name="سارا", phone="09120000001")
    identities_service.link_identity(db, person.id, Platform.TELEGRAM, "5001")
    return person


def test_a_student_sends_a_meal_and_a_stranger_button_does_nothing(db, model, gemini):
    athlete(db)
    disp, client = make_dispatcher()
    client.files["p"] = picture()
    model.script = [text("حدود ۶۰۰ کالری")]
    disp.handle_update(sent(1, 5001, **photo("p")))
    settle(disp)
    assert last_text(client) == "حدود ۶۰۰ کالری"
    assert [tool["name"] for tool in model.seen[0].tools if tool["name"] == "call_operation"] == []
    other = persons_service.create(db, name="رضا", phone="09120000002")
    identities_service.link_identity(db, other.id, Platform.TELEGRAM, "5002")
    chat = db.scalar(select(AssistantChat))
    disp.handle_update(callback_update(2, 5002, 5002, f"ai:yes:{chat.id}:{chat.messages[-1].id}"))
    settle(disp)
    assert last_text(client) == T.CHAT_NOT_FOUND


def test_closed_or_a_command_means_the_menu_as_before(db, model, gemini):
    athlete(db, students=False)
    disp, client = make_dispatcher()
    disp.handle_update(message_update(1, 5001, 5001, "سلام"))
    disp.handle_update(sent(2, 5001, voice={"file_id": "v", "duration": 3}))
    assert T.BTN_ASSISTANT not in button_texts(client.sent[-1]["reply_markup"]) and client.deleted
    config.save(db, name="", rules="", students=True, daily=30, monthly=2000)
    disp.handle_update(message_update(3, 5001, 5001, "/start"))
    assert T.BTN_ASSISTANT in button_texts(client.sent[-1]["reply_markup"])
    disp.handle_update(callback_update(4, 5001, 5001, "ai:hello"))
    assert "ویس" in last_text(client)
    assert model.seen == [] and gemini.seen == []


def test_what_cannot_be_read_is_said_without_the_model(db, model):
    athlete(db)
    disp, client = make_dispatcher()
    client.files["bad"] = b"not a picture"
    for update, told in (
        (sent(1, 5001, voice={"file_id": "v", "duration": 3}), T.VOICE_OFF),
        (sent(2, 5001, video={"file_id": "m"}), T.BOT_UNREAD.format(voice="")),
        (sent(3, 5001, **photo("bad")), T.PHOTO_BAD),
        (sent(4, 5001, document={"file_id": "b", "mime_type": "image/png", "file_size": 99_000_000}), T.PHOTO_BIG),
    ):
        disp.handle_update(update)
        settle(disp)
        assert last_text(client) == told
    assert model.seen == []


def test_the_bot_serves_others_while_an_answer_is_made(db, model, monkeypatch):
    athlete(db)
    gate = threading.Event()

    def slow(*args, **kwargs):
        gate.wait(5)
        return text("آماده شد")

    monkeypatch.setattr(ai, "ask", slow)
    disp, client = make_dispatcher()
    disp.handle_update(message_update(1, 5001, 5001, "سؤال"))
    disp.handle_update(message_update(2, 111, 111, "/start"))
    assert client.sent[-1]["chat_id"] == 111
    gate.set()
    settle(disp)
    assert client.sent[-1]["text"] == "آماده شد"


def test_the_coachs_real_operations_run_from_a_bot(db, owner, model):
    disp, client, me = owner
    model.script = [use("call_operation", name="admin_students", arguments={}), text("کسی نیست")]
    disp.handle_update(message_update(1, me, me, "فهرست ورزشکارها"))
    settle(disp)
    result = model.seen[1].messages[-1]["content"][0]
    assert "is_error" not in result, result


def test_the_day_of_the_limit_is_each_coachs_own(db):
    hearing._heard.clear()
    hearing.count(1, 1)
    assert tenancy.key(1, clock.today()) in hearing._heard
