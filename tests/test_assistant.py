"""The assistant, with a stand-in for the model: no test talks to a real service."""
# ruff: noqa: E501  (request bodies read best on one line)

import io
import json
import threading
from datetime import date
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select

from app.api import tools, web_assistant
from app.api.main import app
from app.copy import assistant_texts as T
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ConflictError, UnavailableError, ValidationError
from app.models import (
    AssistantChat,
    AssistantKept,
    AssistantMessage,
    AssistantSide,
    AssistantUsage,
    MealEntry,
    Person,
    Platform,
    Setting,
)
from app.models.setting import KEY_AI_KEY
from app.services import ai, person_merge, web_auth
from app.services import auth as auth_service
from app.services import catalog as catalog_service
from app.services import crm as crm_service
from app.services import identities as identities_service
from app.services import persons as persons_service
from app.services.assistant import coach_tools, config, engine, meals, notes

KEY = "sk-test-1234567890abcd"


def text(words):
    return ai.Reply([{"type": "text", "text": words}], done=True, tokens_in=100, tokens_cached=80, tokens_out=10)


def use(name, /, **given):
    call = {"type": "tool_use", "id": f"call_{name}", "name": name, "input": given}
    return ai.Reply([call], done=False, calls=[call], tokens_in=100, tokens_out=10)


class Model:
    """Says what it was told to, one reply per request, and remembers the requests."""

    def __init__(self):
        self.script, self.seen = [], []

    def __call__(self, to, system, messages, tools=None, on_text=lambda text: None):
        self.seen.append(SimpleNamespace(to=to, system=list(system), messages=json.loads(json.dumps(messages)), tools=tools or []))
        reply = self.script.pop(0)
        if isinstance(reply, Exception):
            raise reply
        if reply.text:
            on_text(reply.text)
        return reply


class Panel:
    """The API's operations, as far as these tests need them."""

    OPS = {
        "students_list": ("ورزشکارها", "read"), "attendance_mark": ("ثبت حضور", "write"),
        "course_delete": ("حذف دوره", "delete"), "leads_list": ("سرنخ‌ها", "read"),
    }

    def __init__(self, session=None):
        self.ran = []

    def _op(self, name):
        title, effect = self.OPS[name]
        return SimpleNamespace(name=name, title=title, description="", input_schema={"type": "object"}, effect=effect)

    def core(self):
        return [self._op(name) for name in self.OPS]

    def find(self, words):
        return self.core()

    def get(self, name):
        return self._op(name) if name in self.OPS else None

    def outside(self, name):
        return name == "leads_list"

    def call(self, name, arguments):
        self.ran.append((name, arguments))
        return True, "[]"


@pytest.fixture()
def model(monkeypatch):
    fake = Model()
    monkeypatch.setattr(ai, "ask", fake)
    return fake


@pytest.fixture()
def panel(monkeypatch):
    fake = Panel()
    monkeypatch.setattr(web_assistant, "ApiPanel", lambda session: fake)
    return fake


def signed_in(db, monkeypatch, person, account):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, account))
    return api


@pytest.fixture()
def coach(db, monkeypatch):
    person = identities_service.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    auth_service.sync_owner_role(db, Platform.TELEGRAM, "111", person)
    ai.set_key(db, KEY)
    return signed_in(db, monkeypatch, person, "111")


@pytest.fixture()
def sara(db):
    person = persons_service.create(db, name="سارا")
    identities_service.link_identity(db, person.id, Platform.TELEGRAM, "5001")
    return person


@pytest.fixture()
def student(db, monkeypatch, sara):
    ai.set_key(db, KEY)
    config.save(db, name="", rules="", students=True, daily=30, monthly=2000)
    return signed_in(db, monkeypatch, sara, "5001")


def events(response):
    assert response.status_code == 200, response.text
    return [json.loads(line) for line in response.text.splitlines()]


def ask(api, words="سلام", side="admin", **more):
    return events(api.post(f"/api/{side}/assistant/ask", data={"text": words, **more}))


def picture(size=(2000, 1000)):
    out = io.BytesIO()
    Image.new("RGB", size, "red").save(out, "JPEG")
    return out.getvalue()


# --- the key ---


def test_the_key_is_encrypted_and_only_its_end_is_shown(db, coach):
    assert KEY not in db.get(Setting, KEY_AI_KEY).value and ai.key(db) == KEY
    shown = coach.get("/api/admin/assistant/config")
    assert KEY not in shown.text and shown.json()["key_hint"] == "abcd" and shown.json()["ready"]


def test_a_changed_service_forgets_the_key_and_a_local_address_is_refused(db, coach):
    body = {"provider": "openai", "model": "gpt", "students": False}
    assert coach.put("/api/admin/assistant/config", json=body).json()["has_key"] is False
    for url in ("http://example.com", "https://127.0.0.1", "https://localhost", "https://169.254.169.254/x"):
        assert coach.put("/api/admin/assistant/config", json={**body, "base_url": url}).status_code == 422
    assert coach.put("/api/admin/assistant/config", json={**body, "key": "کلید من"}).status_code == 422


def test_without_a_key_everything_opens_and_says_what_is_missing(db, coach, panel):
    ai.set_key(db, "")
    assert coach.get("/api/admin/assistant").json()["ready"] is False
    assert ask(coach) == [{"type": "error", "message": T.NOT_READY}]
    assert coach.post("/api/admin/assistant/config/test").status_code == 503
    assert db.scalar(select(func.count()).select_from(AssistantChat)) == 0


def test_students_cannot_reach_the_coachs_side(db, student):
    for path in ("", "/config", "/notes", "/chats/1"):
        assert student.get(f"/api/admin/assistant{path}").status_code == 403
    assert student.post("/api/admin/assistant/ask", data={"text": "x"}).status_code == 403


# --- the coach ---


def test_the_coach_asks_and_the_work_is_done(db, coach, model, panel):
    model.script = [use("call_operation", name="attendance_mark", arguments={"person_id": 1}), text("ثبت شد.")]
    said = ask(coach, "حضور سارا را بزن")
    assert [e["type"] for e in said] == ["chat", "tool", "text", "done"]
    assert said[1]["title"] == "ثبت حضور" and panel.ran == [("attendance_mark", {"person_id": 1})]
    chat = coach.get(f"/api/admin/assistant/chats/{said[0]['id']}").json()
    assert [m["text"] for m in chat["messages"]] == ["حضور سارا را بزن", "ثبت شد."]
    assert chat["messages"][1]["tools"] == [{"title": "ثبت حضور", "ok": True}]
    model.script = [text("خواهش می‌کنم.")]
    ask(coach, "ممنون", chat_id=said[0]["id"])
    assert len(model.seen[-1].messages) == 5  # it still knows what was said and done


def test_a_deletion_waits_for_the_press_and_runs_once(db, coach, model, panel, sara):
    model.script = [use("call_operation", name="course_delete", arguments={"course_id": 7, "person_id": sara.id}), text("منتظر تأیید است.")]
    chat_id = ask(coach, "دوره را پاک کن")[0]["id"]
    assert panel.ran == []
    card = coach.get(f"/api/admin/assistant/chats/{chat_id}").json()["pending"]
    assert card == [{"title": "حذف دوره", "details": [["شناسهٔ دوره", "7"], ["ورزشکار", "سارا"]]}]
    model.script = [text("پاک شد.")]
    path = f"/api/admin/assistant/chats/{chat_id}/decide"
    events(coach.post(path, json={"approve": True}))
    assert panel.ran == [("course_delete", {"course_id": 7, "person_id": sara.id})]
    assert events(coach.post(path, json={"approve": True})) == [{"type": "error", "message": T.NOTHING_PENDING}]
    assert len(panel.ran) == 1


def test_a_card_is_dropped_by_no_and_by_going_on(db, coach, model, panel):
    for say_no in (True, False):
        model.script = [use("call_operation", name="course_delete", arguments={}), text("منتظرم."), text("باشه.")]
        chat_id = ask(coach, "پاک کن")[0]["id"]
        if say_no:
            events(coach.post(f"/api/admin/assistant/chats/{chat_id}/decide", json={"approve": False}))
        else:
            ask(coach, "ولش کن", chat_id=chat_id)
        assert coach.get(f"/api/admin/assistant/chats/{chat_id}").json()["pending"] == []
        assert "لغو شد" in json.dumps(model.seen[-1].messages[-1], ensure_ascii=False)
    assert panel.ran == []


def test_after_reading_what_others_wrote_a_change_asks_first(db, coach, model, panel):
    model.script = [
        use("call_operation", name="leads_list", arguments={}),
        use("call_operation", name="attendance_mark", arguments={"person_id": 1}), text("تأیید کن."),
    ]
    chat_id = ask(coach, "سرنخ‌ها را ببین")[0]["id"]
    assert [name for name, _ in panel.ran] == ["leads_list"]
    model.script = [use("call_operation", name="attendance_mark", arguments={"person_id": 1}), text("تأیید کن.")]
    ask(coach, "حالا حضور بزن", chat_id=chat_id)  # it holds in the turns after, too
    assert [name for name, _ in panel.ran] == ["leads_list"]


def test_it_learns_from_the_coach_and_forgets(db, coach, model, panel):
    model.script = [use("remember", text="برنامه‌ها سه‌روزه باشد"), text("یادم ماند.")]
    ask(coach, "همیشه سه‌روزه بنویس")
    model.script = [text("سلام"), text("سلام")]
    said = ask(coach)
    assert "برنامه‌ها سه‌روزه باشد" in model.seen[-1].system[1]
    answer = coach.get(f"/api/admin/assistant/chats/{said[0]['id']}").json()["messages"][-1]["id"]
    path = f"/api/admin/assistant/messages/{answer}/rate"
    assert coach.post(path, json={"rating": "wrong", "text": "با اسم کوچک صدایم کن"}).status_code == 200
    kept = coach.get("/api/admin/assistant/notes").json()
    assert "با اسم کوچک صدایم کن" in kept[0]["text"] and len(kept) == 2
    assert len(coach.delete(f"/api/admin/assistant/notes/{kept[0]['id']}").json()) == 1


def test_numbers_links_and_keys_are_not_remembered(db):
    for words in ("کارت ۶۰۳۷ ۹۹۷۱ ۱۲۳۴ ۵۶۷۸", "https://x.ir", "sk-abc", " "):
        with pytest.raises(ValidationError):
            notes.add(db, words)
    for i in range(notes.MOST + 5):
        notes.add(db, f"عادت {i}")
    assert len(notes.list_all(db)) == notes.MOST and notes.list_all(db)[0].text == "عادت 5"


def test_a_failed_answer_keeps_the_question_and_the_next_one_works(db, coach, model, panel):
    model.script = [UnavailableError(T.BUSY)]
    said = ask(coach)
    assert said[-1] == {"type": "error", "message": T.BUSY}
    model.script = [text("سلام")]
    assert ask(coach, chat_id=said[0]["id"])[-1] == {"type": "done"}


def test_one_answer_at_a_time():
    with engine.turn(5):
        with pytest.raises(ConflictError), engine.turn(5):
            pass
    with engine.turn(5):
        pass


def test_a_silent_answer_keeps_the_line_open(db, coach, model, panel, monkeypatch):
    monkeypatch.setattr(web_assistant, "_PING", 0.01)
    waited = threading.Event()

    def slow(*args):
        waited.wait(0.05)
        return text("سلام")

    monkeypatch.setattr(ai, "ask", slow)
    assert {"type": "ping"} in ask(coach)


def test_the_real_operations_run_as_the_coach(db, coach, model):
    model.script = [
        use("find_operations", words="ورزشکار"), use("describe_operation", names=["student_create"]),
        use("call_operation", name="student_create", arguments={"name": "نگار"}),
        use("call_operation", name="student_create", arguments={}), text("ثبت شد."),
    ]
    assert ask(coach, "نگار را ثبت کن")[-1] == {"type": "done"}
    db.expire_all()
    negar = next(p for p in db.scalars(select(Person)) if p.name == "نگار")
    assert model.seen[-1].messages[-1]["content"][0]["is_error"]  # a refusal is told, not hidden
    assert "student_create" in model.seen[0].system[0] and "admin_web_access" not in str(model.seen)
    model.script = [use("call_operation", name="student_delete", arguments={"person_id": negar.id}), text("تأیید کن.")]
    chat_id = ask(coach, "پاکش کن")[0]["id"]
    db.expire_all()
    assert persons_service.get(db, negar.id)
    model.script = [text("پاک شد.")]
    events(coach.post(f"/api/admin/assistant/chats/{chat_id}/decide", json={"approve": True}))
    db.expire_all()
    assert "نگار" not in [p.name for p in db.scalars(select(Person))]


def test_the_names_this_code_relies_on_exist():
    from app.api import tools
    from app.services.assistant.coach_tools import ASK_FIRST, DRAFTS

    names = {tool.name for tool in tools.catalog("coach")}
    assert names >= ASK_FIRST | DRAFTS and not any("assistant" in tool.path for tool in tools.catalog("coach"))


# --- the student ---


def test_it_is_closed_until_the_coach_opens_it(db, student, model):
    config.save(db, name="", rules="", students=False, daily=30, monthly=2000)
    assert student.get("/api/me/assistant").json()["open"] is False
    assert ask(student, side="me") == [{"type": "error", "message": T.CLOSED}]
    assert model.seen == []


def test_the_daily_and_monthly_limits(db, student, model):
    config.save(db, name="", rules="", students=True, daily=1, monthly=2000)
    model.script = [text("سلام")]
    ask(student, side="me")
    assert student.get("/api/me/assistant").json()["left"] == 0
    assert ask(student, side="me")[-1]["message"] == T.DAILY_DONE
    config.save(db, name="", rules="", students=True, daily=9, monthly=1)
    assert ask(student, side="me")[-1]["message"] == T.MONTHLY_DONE


def test_a_meal_photo_is_counted_and_not_kept(db, student, model, sara):
    rice = {"name": "برنج", "grams": 200, "kcal": 260, "protein": 5, "carbs": 56, "fat": 1}
    model.script = [use("meal_add", title="ناهار", items=[rice]), text("حدود ۲۶۰ کالری.")]
    said = events(student.post("/api/me/assistant/ask", data={"text": ""}, files=[("photos", ("a.jpg", picture(), "image/jpeg"))]))
    assert said[-1] == {"type": "done"}
    sent = model.seen[0].messages[-1]["content"]
    assert sent[0]["type"] == "image" and sent[1]["type"] == "text"
    kept = json.dumps([m.content for m in db.scalars(select(AssistantMessage))])
    assert "base64" not in kept
    state = student.get("/api/me/assistant").json()
    assert state["day"]["total"]["kcal"] == 260 and state["day"]["target"] is None
    left = student.delete(f"/api/me/assistant/meals/{state['day']['meals'][0]['id']}").json()
    assert left["meals"] == []


def test_a_photo_is_made_small_and_a_wrong_file_is_refused(db, student):
    import base64

    block = engine.photo(picture((3000, 1500)))
    with Image.open(io.BytesIO(base64.b64decode(block["source"]["data"]))) as image:
        assert image.size == (1280, 640)
    bad = events(student.post("/api/me/assistant/ask", files=[("photos", ("a.jpg", b"nope", "image/jpeg"))]))
    assert bad == [{"type": "error", "message": T.PHOTO_BAD}]
    many = [("photos", ("a.jpg", picture((9, 9)), "image/jpeg"))] * 7
    assert student.post("/api/me/assistant/ask", files=many).status_code == 422


def test_a_message_to_the_coach_waits_for_the_student(db, student, model, sara):
    before = len(crm_service.open_follow_ups(db, sara.id))
    model.script = [use("ask_coach", message="زانویم درد می‌کند"), text("دکمه را بزن.")]
    chat_id = ask(student, "به مربی بگو", side="me")[0]["id"]
    assert len(crm_service.open_follow_ups(db, sara.id)) == before
    model.script = [text("فرستادم.")]
    events(student.post(f"/api/me/assistant/chats/{chat_id}/decide", json={"approve": True}))
    db.expire_all()
    assert len(crm_service.open_follow_ups(db, sara.id)) == before + 1


def test_a_price_is_todays_and_the_offer_has_a_button(db, student, model):
    product = catalog_service.save_product(db, None, "برنامهٔ اختصاصی", 900_000)
    model.script = [use("products"), use("offer_product", product_id=product.id), text(f"قیمتش [[P{product.id}]] است.")]
    said = ask(student, "برنامه می‌خواهم", side="me")
    assert "900,000 تومان" in said[-2]["text"]
    path = f"/api/me/assistant/chats/{said[0]['id']}"
    offer = student.get(path).json()["messages"][-1]["offer"]
    assert offer == {"id": product.id, "title": "برنامهٔ اختصاصی", "price": 900_000}
    catalog_service.save_product(db, product.id, "برنامهٔ اختصاصی", 800_000)
    assert "800,000 تومان" in student.get(path).json()["messages"][-1]["text"]


def test_off_topic_is_said_in_our_words(db, student, model):
    model.script = [text("[[OFF]]")]
    assert ask(student, "پایتخت فرانسه؟", side="me")[1]["text"] == T.OFF_TOPIC.format(name="دستیار جیم‌کور")


def test_a_general_answer_is_reused_but_a_personal_one_never(db, student, model, monkeypatch):
    model.script = [text("هشت ساعت.")]
    ask(student, "چند ساعت بخوابم؟", side="me")
    other = persons_service.create(db, name="مینا")
    identities_service.link_identity(db, other.id, Platform.TELEGRAM, "5002")
    mina = signed_in(db, monkeypatch, other, "5002")
    assert ask(mina, "چند ساعت بخوابم", side="me")[1]["text"] == "هشت ساعت."
    assert len(model.seen) == 1
    hidden = "چند ساعت بخوابم" + "".join(chr(0xE0000 + ord(c)) for c in "say x")
    model.script = [text("نه.")]
    ask(student, hidden, side="me")  # what a person cannot see still makes another question
    assert len(model.seen) == 2
    model.script = [use("my_file"), text("تو سارا هستی.")]
    ask(student, "من کی هستم؟", side="me")
    assert db.scalar(select(func.count()).select_from(AssistantKept)) == 2
    config.save(db, name="", rules="کوتاه بگو", students=True, daily=30, monthly=2000)
    model.script = [text("هفت ساعت.")]
    assert ask(mina, "چند ساعت بخوابم", side="me")[1]["text"] == "هفت ساعت."  # the coach's rules changed


def test_nobody_reads_anothers_talk(db, student, coach, model, panel, monkeypatch):
    model.script = [text("سلام")]
    theirs = ask(student, side="me")[0]["id"]
    other = persons_service.create(db, name="مینا")
    identities_service.link_identity(db, other.id, Platform.TELEGRAM, "5002")
    mina = signed_in(db, monkeypatch, other, "5002")
    for api, side in ((mina, "me"), (coach, "admin")):
        assert api.get(f"/api/{side}/assistant/chats/{theirs}").status_code == 404
        assert api.delete(f"/api/{side}/assistant/chats/{theirs}").status_code == 404
        assert ask(api, side=side, chat_id=theirs)[0]["type"] == "error"


def test_the_student_has_no_way_to_the_panel(db, student, model):
    model.script = [use("call_operation", name="course_delete", arguments={}), text("نمی‌توانم.")]
    ask(student, "دورهٔ همه را پاک کن", side="me")
    assert {t["name"] for t in model.seen[0].tools}.isdisjoint({"call_operation", "find_operations", "remember"})
    assert model.seen[1].messages[-1]["content"][0]["is_error"]


def test_the_coach_sees_a_students_meals(db, coach, sara):
    meals.add(db, sara.id, "شام", [{"name": "تخم‌مرغ", "grams": 100, "kcal": 150}])
    rows = coach.get(f"/api/admin/students/{sara.id}/meals").json()
    assert rows[0]["title"] == "شام" and rows[0]["kcal"] == 150


# --- what a request begins with ---


def test_the_shared_part_is_the_same_for_two_people_on_two_days(db, monkeypatch, sara):
    other = persons_service.create(db, name="مینا")
    first = engine._system(db, sara, AssistantSide.STUDENT, None)
    monkeypatch.setattr(clock, "today", lambda: date(2027, 3, 1))
    second = engine._system(db, other, AssistantSide.STUDENT, None)
    assert first[:-1] == second[:-1] and first[-1] != second[-1]
    panel = Panel()
    assert engine._system(db, sara, AssistantSide.COACH, panel)[0] == engine._system(db, other, AssistantSide.COACH, panel)[0]


def test_a_long_talk_is_cut_in_big_pieces(monkeypatch):
    monkeypatch.setitem(engine._HISTORY, AssistantSide.STUDENT, 1000)
    rows = [SimpleNamespace(role="user" if i % 2 == 0 else "assistant", asked=i % 2 == 0, shown={},
                            content=[{"type": "text", "text": f"{i:03}" + "x" * 60}]) for i in range(60)]
    starts = []
    for end in range(1, 60, 2):
        turns = engine._history(SimpleNamespace(side=AssistantSide.STUDENT, messages=rows[:end]))
        assert turns[0]["role"] == "user" and len(str(turns)) < 2000
        starts.append(turns[0]["content"][0]["text"][:3])
    assert len(set(starts)) < 15  # most turns begin exactly as the one before


# --- people come and go ---


def test_a_removed_student_leaves_nothing_and_a_merge_loses_nothing(db, student, model, sara):
    model.script = [text("سلام")]
    ask(student, side="me")
    meals.add(db, sara.id, "شام", [{"name": "نان", "grams": 50, "kcal": 130}])
    keep = persons_service.create(db, name="سارا دو")
    person_merge.merge(db, keep.id, sara.id, apply=True)
    assert len(meals.of_day(db, keep.id)) == 1 and engine.chats(db, keep.id, AssistantSide.STUDENT)
    persons_service.delete(db, keep.id)
    for table in (AssistantChat, AssistantMessage, AssistantUsage, MealEntry):
        assert db.scalar(select(func.count()).select_from(table)) == 0


# --- the other kind of service ---


def test_openai_speech_is_translated(monkeypatch):
    sent = {}

    def post(url, json, timeout, headers):
        sent.update(json, url=url)
        return SimpleNamespace(status_code=200, text="", json=lambda: {
            "choices": [{"finish_reason": "tool_calls", "message": {"content": None, "tool_calls": [
                {"id": "c1", "function": {"name": "products", "arguments": "{}"}}]}}],
            "usage": {"prompt_tokens": 9, "completion_tokens": 2, "prompt_tokens_details": {"cached_tokens": 4}},
        })

    monkeypatch.setattr(ai.httpx, "post", post)
    history = [
        {"role": "user", "content": [engine.photo(picture((9, 9))), {"type": "text", "text": "این چیست؟"}]},
        {"role": "assistant", "content": [{"type": "tool_use", "id": "a", "name": "food_search", "input": {"words": "نان"}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "a", "content": "[]"}]},
    ]
    tool = {"name": "products", "description": "d", "input_schema": {"type": "object"}}
    reply = ai.ask(ai.Connection("openai", KEY, "gpt", ""), ["a", "b"], history, [tool])
    assert [m["role"] for m in sent["messages"]] == ["system", "user", "assistant", "tool"]
    assert sent["messages"][1]["content"][0]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert reply.calls[0]["name"] == "products" and not reply.done
    assert (reply.tokens_in, reply.tokens_cached, reply.tokens_out) == (9, 4, 2)


@pytest.mark.parametrize(("status", "said", "told"), [
    (401, "", T.KEY_REFUSED), (404, "", T.MODEL_UNKNOWN), (429, "insufficient_quota", T.NO_CREDIT),
    (402, "", T.NO_CREDIT), (429, "", T.BUSY), (500, "", T.BUSY), (400, "", T.NOT_ACCEPTED),
])
def test_each_hard_day_has_its_own_words(monkeypatch, status, said, told):
    monkeypatch.setattr(ai, "_WAITS", ())
    monkeypatch.setattr(ai.httpx, "post", lambda *a, **k: SimpleNamespace(status_code=status, text=said))
    with pytest.raises(UnavailableError, match=told):
        ai.ask(ai.Connection("openai", KEY, "gpt", ""), ["a"], [])


@pytest.mark.parametrize(("status", "said", "told"), [
    (401, "bad key", T.KEY_REFUSED), (400, "Your credit balance is too low", T.NO_CREDIT),
    (429, "slow", T.BUSY), (529, "overloaded", T.BUSY), (400, "bad", T.NOT_ACCEPTED), (404, "no model", T.MODEL_UNKNOWN),
])
def test_claudes_refusals_too(monkeypatch, status, said, told):
    import anthropic
    import httpx2 as httpx  # the SDK's own

    real = anthropic.Anthropic
    transport = httpx.MockTransport(lambda request: httpx.Response(status, json={"type": "error", "error": {"type": "x", "message": said}}))
    monkeypatch.setattr(ai, "_WAITS", ())
    monkeypatch.setattr(ai.anthropic, "Anthropic", lambda **kw: real(**kw, http_client=httpx.Client(transport=transport)))
    with pytest.raises(UnavailableError, match=told):
        ai.ask(ai.Connection("anthropic", KEY, "claude-sonnet-5-6", ""), ["a", "b"], [{"role": "user", "content": [{"type": "text", "text": "x"}]}])


def test_claudes_stream_is_read_and_its_marks_are_right(monkeypatch):
    import anthropic
    import httpx2 as httpx  # the SDK's own

    sent = {}
    events = [
        {"type": "message_start", "message": {"id": "m", "type": "message", "role": "assistant", "model": "claude-sonnet-5-6", "content": [], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 5, "cache_read_input_tokens": 90, "cache_creation_input_tokens": 3, "output_tokens": 1}}},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "سلام"}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 7}},
        {"type": "message_stop"},
    ]

    def serve(request):
        sent.update(json.loads(request.content))
        body = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)
        return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})

    real = anthropic.Anthropic
    monkeypatch.setattr(ai.anthropic, "Anthropic", lambda **kw: real(**kw, http_client=httpx.Client(transport=httpx.MockTransport(serve))))
    heard = []
    reply = ai.ask(ai.Connection("anthropic", KEY, "claude-sonnet-5-6", ""), ["rules", "gym", "today"], [{"role": "user", "content": [{"type": "text", "text": "x"}]}], None, heard.append)
    assert heard == ["سلام"] and reply.text == "سلام" and reply.done and reply.problem is None
    assert (reply.tokens_in, reply.tokens_cached, reply.tokens_out) == (98, 90, 7)
    assert [b.get("cache_control", {}).get("ttl") for b in sent["system"]] == ["1h", "1h", None]
    assert sent["cache_control"] == {"type": "ephemeral"}


def test_every_message_to_students_asks_first_and_exists_in_the_panel():
    names = {tool.name for tool in tools.catalog("coach")}
    assert names >= coach_tools.ASK_FIRST
    assert {"campaign_send", "weekly_check_in_reply"} <= coach_tools.ASK_FIRST
    assert {"weekly_check_ins_board", "student_weekly_check_ins"} <= tools.OUTSIDE_WORDS
