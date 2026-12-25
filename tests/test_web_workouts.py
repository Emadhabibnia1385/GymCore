"""The program builder: exercises, drafts, sending, and what a student may see."""
# ruff: noqa: E501  (request bodies read best on one line)

import io
import re

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api.main import app
from app.bots.common import client_flow
from app.bots.common.client import BotApiError
from app.core.config import get_settings
from app.models import Platform, Workout, WorkoutItem, WorkoutSet
from app.services import auth as auth_service
from app.services import exercises as exercises_service
from app.services import identities as identities_service
from app.services import notifications, web_auth, workout_pdf
from app.services import persons as persons_service
from app.services import plans as plans_service
from app.services import workouts as workouts_service


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)


def _signed_in(db, person, telegram_id=None):
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, telegram_id))
    return api


@pytest.fixture()
def coach(db):
    person = identities_service.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    auth_service.sync_owner_role(db, Platform.TELEGRAM, "111", person)
    return _signed_in(db, person, "111")


def _gif(frames=3):
    buffer = io.BytesIO()
    shots = [Image.new("RGB", (900, 600), (i * 60, 90, 120)) for i in range(frames)]
    shots[0].save(buffer, "GIF", save_all=True, append_images=shots[1:], duration=80)
    return buffer.getvalue()


def _body(press, fly, **more):
    return {
        "title": "هفته اول", "program_date": "2026-12-20", "rest_between": "2 دقیقه", "note": "آب بنوش",
        "items": [
            {"section": "WARMUP", "exercise_id": press, "amount": "5", "speed": "6"},
            {"section": "MAIN", "exercise_id": press, "pair_id": fly, "one_rm": "80", "sets": [{"sets": "4", "reps": "12", "weight": "40"}, {"sets": " ", "reps": ""}]},
            {"section": "CARDIO", "name": "دوچرخه", "amount": "20"},
        ], **more,
    }


def _built(db, coach, student):
    press = coach.post("/api/admin/exercises", json={"name": "Bench Press"}).json()["id"]
    fly = coach.post("/api/admin/exercises", json={"name": "Cable Fly"}).json()["id"]
    made = coach.post("/api/admin/workouts", json={"person_id": student.id, "title": "x"}).json()["id"]
    saved = coach.put(f"/api/admin/workouts/{made}", json=_body(press, fly))
    assert saved.status_code == 200
    return made, press, fly, saved.json()


def test_exercises_are_unique_pictured_and_kept_while_used(db, coach):
    student = persons_service.create(db, name="سارا")
    made, press, _, _ = _built(db, coach, student)
    assert coach.post("/api/admin/exercises", json={"name": "bench  press"}).status_code == 409
    sent = coach.post(f"/api/admin/exercises/{press}/image", files={"file": ("a.gif", _gif(), "image/gif")})
    assert sent.json()["image"] == 1
    shown = coach.get(f"/api/exercises/{press}/image")
    picture = Image.open(io.BytesIO(shown.content))
    assert (picture.format, picture.width, picture.n_frames) == ("WEBP", 640, 3)  # still moves
    small = Image.open(io.BytesIO(coach.get(f"/api/exercises/{press}/image?small=true").content))
    assert (small.format, max(small.size), getattr(small, "n_frames", 1)) == ("WEBP", 192, 1)  # stands still
    assert coach.post(f"/api/admin/exercises/{press}/image", files={"file": ("a.png", b"nope", "image/png")}).status_code == 422
    assert coach.delete(f"/api/admin/exercises/{press}").status_code == 409
    assert coach.patch(f"/api/admin/exercises/{press}", json={"active": False}).json()["active"] is False
    assert next(e for e in coach.get("/api/admin/exercises").json() if e["id"] == press)["used"] == 2
    assert coach.delete(f"/api/admin/workouts/{made}").status_code == 200
    assert coach.delete(f"/api/admin/exercises/{press}").status_code == 200
    assert not list(exercises_service.path_of(press).parent.glob(f"{press}*"))
    assert TestClient(app).get(f"/api/exercises/{press}/image").status_code == 401


def test_a_program_is_saved_whole_and_a_bad_line_changes_nothing(db, coach):
    student = persons_service.create(db, name="سارا")
    made, press, fly, saved = _built(db, coach, student)
    assert [i["section"] for i in saved["item_list"]] == ["WARMUP", "MAIN", "CARDIO"]
    assert saved["item_list"][1]["pair"]["name"] == "Cable Fly"
    assert len(saved["item_list"][1]["sets"]) == 1  # the blank line is dropped
    nameless = _body(press, fly, items=[{"section": "MAIN"}])
    assert coach.put(f"/api/admin/workouts/{made}", json=nameless).status_code == 422
    assert coach.put(f"/api/admin/workouts/{made}", json=_body(press, 9999)).status_code == 404
    assert coach.get(f"/api/admin/workouts/{made}").json() == saved
    coach.put(f"/api/admin/workouts/{made}", json=_body(press, fly, items=[]))
    db.expire_all()
    assert db.query(WorkoutItem).count() == 0 and db.query(WorkoutSet).count() == 0


def test_sending_puts_it_in_the_students_list_once_and_messages_them(db, coach, monkeypatch):
    student = persons_service.create(db, name="سارا")
    identities_service.link_identity(db, student.id, Platform.TELEGRAM, "5001")
    pushed = []
    monkeypatch.setattr(notifications, "notify_person_file", lambda person, content, name, caption, instead: pushed.append((name, instead, content)))
    empty = coach.post("/api/admin/workouts", json={"person_id": student.id, "title": "خالی"}).json()["id"]
    assert coach.post(f"/api/admin/workouts/{empty}/send").status_code == 422
    made, press, fly, _ = _built(db, coach, student)
    mine, other = _signed_in(db, student), _signed_in(db, persons_service.create(db, name="علی"))
    assert mine.get(f"/api/me/workouts/{made}").status_code == 404  # a draft is the coach's
    assert coach.post(f"/api/admin/workouts/{made}/send").json()["accounts"] == 1
    coach.post(f"/api/admin/workouts/{made}/send")  # again: the message, not a second entry
    programs = mine.get("/api/me/programs").json()
    assert [(p["workout_id"], p["title"]) for p in programs] == [(made, "هفته اول")]
    assert pushed[0][0] == "سارا - هفته اول - 1405-09-29.pdf" and pushed[0][2].startswith(b"%PDF")
    assert len(pushed) == 2 and "Bench Press + Cable Fly" in pushed[0][1][0] and "4 ست · 12 تکرار · وزنه 40" in pushed[0][1][0]
    assert mine.get(f"/api/me/workouts/{made}").json()["note"] == "آب بنوش"
    assert other.get(f"/api/me/workouts/{made}").status_code == 404
    coach.put(f"/api/admin/workouts/{made}", json=_body(press, fly, title="هفته دوم"))
    assert mine.get("/api/me/programs").json()[0]["title"] == "هفته دوم"  # an edit is live
    assert coach.delete(f"/api/admin/workouts/{made}").status_code == 409
    coach.post(f"/api/admin/workouts/{made}/unsend")
    assert mine.get("/api/me/programs").json() == [] and mine.get(f"/api/me/workouts/{made}").status_code == 404
    assert coach.delete(f"/api/admin/workouts/{made}").status_code == 200


def test_a_copy_is_a_new_draft_for_another_student(db, coach):
    a, b = persons_service.create(db, name="سارا"), persons_service.create(db, name="علی")
    made, *_ = _built(db, coach, a)
    copy = coach.post(f"/api/admin/workouts/{made}/copy", json={"person_id": b.id}).json()
    assert (copy["person_id"], copy["sent"], copy["items"]) == (b.id, False, 3) and copy["id"] != made
    source = coach.get(f"/api/admin/workouts/{made}").json()
    plain = lambda view: [{k: v for k, v in i.items() if k != "id"} for i in view["item_list"]]  # noqa: E731
    assert plain(copy) == plain(source)
    assert coach.post(f"/api/admin/workouts/{made}/copy", json={"person_id": 9999}).status_code == 404


def test_the_bot_delivers_the_pdf_or_else_the_text(db, coach):
    student = persons_service.create(db, name="سارا")
    made, *_ = _built(db, coach, student)
    coach.post(f"/api/admin/workouts/{made}/send")
    db.expire_all()
    assignment = plans_service.list_assignments(db, person_id=student.id)[0]
    files, words = [], []

    class Client:
        broken = False

        def send_document_path(self, chat_id, path, filename, caption=""):
            if self.broken:
                raise BotApiError("no")
            files.append((filename, path.read_bytes()[:4]))

    class Ctx:
        client = Client()

        def send(self, chat_id, text, track=True):
            words.append(text)

    client_flow._deliver_program(Ctx(), assignment, "5001", "caption")
    assert files == [("سارا - هفته اول - 1405-09-29.pdf", b"%PDF")] and not words
    Client.broken = True
    client_flow._deliver_program(Ctx(), assignment, "5001", "caption")
    assert len(words) == 1 and "دوچرخه" in words[0]


def test_ticks_belong_to_today_and_survive_an_edit(db, coach):
    student = persons_service.create(db, name="سارا")
    made, press, fly, saved = _built(db, coach, student)
    coach.post(f"/api/admin/workouts/{made}/send")
    mine, other = _signed_in(db, student), _signed_in(db, persons_service.create(db, name="علی"))
    url, line = f"/api/me/workouts/{made}/tick", saved["item_list"][1]["id"]
    assert mine.put(url, json={"item_id": line, "done": True}).json()["days"][0]["done"] == [line]
    mine.put(url, json={"item_id": line, "done": True})  # twice is once
    assert mine.put(url, json={"item_id": 9999, "done": True}).status_code == 404
    assert other.put(url, json={"item_id": line, "done": True}).status_code == 404
    kept = {"id": line, "section": "MAIN", "exercise_id": press, "sets": [{"sets": "5"}]}
    after = coach.put(f"/api/admin/workouts/{made}", json=_body(press, fly, items=[kept])).json()
    assert after["days"][0]["done"] == [line] and after["item_list"][0]["sets"][0]["sets"] == "5"
    assert mine.put(url, json={"item_id": line, "done": False}).json()["days"] == []


def test_the_pdf_is_the_students_own(db, coach):
    student = persons_service.create(db, name="سارا")
    made, press, fly, _ = _built(db, coach, student)
    coach.post(f"/api/admin/exercises/{press}/image", files={"file": ("a.gif", _gif(), "image/gif")})
    mine = _signed_in(db, student)
    assert mine.get(f"/api/me/workouts/{made}/pdf").status_code == 404
    coach.post(f"/api/admin/workouts/{made}/send")
    file = mine.get(f"/api/me/workouts/{made}/pdf")
    assert file.content.startswith(b"%PDF") and "filename*=UTF-8''" in file.headers["content-disposition"]
    line = {"section": "MAIN", "exercise_id": press, "note": "ن" * 1500, "sets": [{"reps": "تا ناتوانی"}] * 10}
    coach.put(f"/api/admin/workouts/{made}", json=_body(press, fly, items=[line] * 25, note="ی " * 1400))
    assert coach.get(f"/api/admin/workouts/{made}/pdf").status_code == 200  # far past one page


def test_an_exercise_keeps_its_groups_and_says_when_its_picture_moves(db, coach):
    made = coach.post("/api/admin/exercises", json={"name": "Cable Fly", "muscles": ["CHEST"]}).json()
    assert (made["muscles"], made["equipment"], made["moving"]) == (["CHEST"], [], False)
    path = f"/api/admin/exercises/{made['id']}"
    changed = coach.patch(path, json={"equipment": ["OTHER", "CABLE"]}).json()
    assert (changed["muscles"], changed["equipment"]) == (["CHEST"], ["CABLE", "OTHER"])
    assert coach.patch(path, json={"muscles": ["TAIL"]}).status_code == 422
    sent = coach.post(f"{path}/image", files={"file": ("a.gif", _gif(), "image/gif")}).json()
    assert sent["moving"] is True


def test_a_long_program_splits_between_exercises(db, coach):
    student = persons_service.create(db, name="سارا")
    made, press, fly, _ = _built(db, coach, student)
    line = {"section": "MAIN", "exercise_id": press, "note": "ن" * 400}
    coach.put(f"/api/admin/workouts/{made}", json=_body(press, fly, items=[line] * 30, note="ی" * 3000))
    db.expire_all()
    messages = workouts_service.as_messages(db.get(Workout, made))
    assert len(messages) > 3 and all(len(m) <= 4096 for m in messages)
    assert sum(m.count("Bench Press") for m in messages) == 30


def test_a_student_cannot_build(db):
    api = _signed_in(db, persons_service.create(db, name="سارا"))
    assert api.get("/api/admin/exercises").status_code == 403
    assert api.get("/api/admin/workouts").status_code == 403
    assert api.post("/api/admin/exercises", json={"name": "x"}).status_code == 403


def test_deleting_a_student_takes_their_programs(db, coach):
    student = persons_service.create(db, name="سارا")
    made, *_ = _built(db, coach, student)
    coach.post(f"/api/admin/workouts/{made}/send")
    db.expire_all()
    persons_service.delete(db, student.id)
    assert db.query(Workout).count() == 0 and db.query(WorkoutSet).count() == 0


def test_every_name_in_the_pdf_opens_its_videos_and_cardio_words_find_a_picture(db, coach):
    student = persons_service.create(db, name="سارا")
    made, press, fly, _ = _built(db, coach, student)
    bike = coach.post("/api/admin/exercises", json={"name": "Bicycle"}).json()["id"]
    coach.post(f"/api/admin/exercises/{bike}/image", files={"file": ("a.gif", _gif(), "image/gif")})
    body = _body(press, fly)
    body["items"][2]["name"] = "bicycle "
    coach.put(f"/api/admin/workouts/{made}", json=body)
    db.expire_all()
    workout = db.get(Workout, made)
    file = workout_pdf.render(workout)
    for name in ("Bench Press", "Cable Fly", "bicycle"):
        assert workout_pdf.video_url(name).encode() in file
    assert b"/MediaBox [0 0 1190.55 841.89]" in file  # A3 on its side, as the coach chose
    assert b"/Subtype /Image" in file  # only the bank's «Bicycle» has a picture


def test_a_usual_program_fits_one_page_and_a_huge_one_loses_nothing(db, coach):
    student = persons_service.create(db, name="سارا")
    made, press, fly, _ = _built(db, coach, student)

    def pages(count):
        line = {"section": "MAIN", "exercise_id": press, "pair_id": fly, "sets": [{"reps": "12"}] * 2}
        coach.put(f"/api/admin/workouts/{made}", json=_body(press, fly, items=[line] * count))
        db.expire_all()
        file = workout_pdf.render(db.get(Workout, made))
        assert file.count(workout_pdf.video_url("Cable Fly").encode()) == count
        return len(re.findall(rb"/Type /Page\b", file))

    assert pages(12) == 1
    assert pages(45) > 1
