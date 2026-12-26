"""Goals, monthly reports, what the figures say, and the analysis the AI writes."""
# ruff: noqa: E501  (request bodies read best on one line)

import io
import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api.main import app
from app.core import clock
from app.core.config import get_settings
from app.models import (
    BodyMeasurement,
    BodyPhoto,
    CheckIn,
    Gender,
    Notification,
    Platform,
    ProgressAnalysis,
    ProgressGoal,
)
from app.models.setting import KEY_CHECKIN_REMIND
from app.services import (
    auth,
    body,
    courses,
    identities,
    notifications,
    progress,
    progress_ai,
    records,
    web_auth,
)
from app.services import classes as classes_service
from app.services import persons as persons_service
from app.services import settings as settings_service

TODAY = date(2026, 12, 20)
S = progress.GoalStatus


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)
    monkeypatch.setattr(clock, "today", lambda: TODAY)


def _signed_in(db, person, telegram_id=None):
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, telegram_id))
    return api


@pytest.fixture()
def coach(db):
    person = identities.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    auth.sync_owner_role(db, Platform.TELEGRAM, "111", person)
    return _signed_in(db, person, "111")


@pytest.fixture()
def sara(db):
    return persons_service.create(db, name="سارا", phone="09121234567")


def _ago(days):
    return TODAY - timedelta(days=days)


def _measure(db, person, days_ago, **sizes):
    return body.save_measurement(db, person.id, _ago(days_ago), sizes)


def _texts(db, person):
    return [s.text for s in progress.insight(db, person.id).signals]


def _state(db, person):
    return progress.insight(db, person.id).states[0]


@pytest.mark.parametrize(("weight", "status", "percent"), [
    (76, S.ON_TRACK, 40), (79, S.BEHIND, 10), (81, S.AWAY, 0), (69.5, S.REACHED, 100),
])
def test_a_goal_is_judged_on_the_day_last_measured(db, sara, weight, status, percent):
    _measure(db, sara, 50, weight=80)
    progress.save_goal(db, sara.id, "weight", 70, _ago(-50))
    assert _state(db, sara).status == S.WAITING  # the start itself is not progress
    _measure(db, sara, 10, weight=weight)  # 40 of 100 days: 40% expected, whatever today is
    state = _state(db, sara)
    assert (state.status, state.percent, state.expected) == (status, percent, 40)


def test_a_goal_can_also_go_up_and_is_forecast(db, sara):
    _measure(db, sara, 60, biceps=30)
    progress.save_goal(db, sara.id, "biceps", 34, _ago(-60))
    _measure(db, sara, 0, biceps=32)
    state = _state(db, sara)
    assert state.status == S.ON_TRACK and state.percent == 50 and state.forecast == _ago(-60)


def test_goals_that_make_no_sense_are_refused(db, coach, sara):
    url = f"/api/admin/students/{sara.id}/goals"
    due = (TODAY + timedelta(days=60)).isoformat()
    assert coach.post(url, json={"metric": "weight", "target": 70, "due_on": due}).status_code == 422  # no start known
    _measure(db, sara, 0, weight=80)
    assert coach.post(url, json={"metric": "weight", "target": 80, "due_on": due}).status_code == 422
    assert coach.post(url, json={"metric": "weight", "target": 7, "due_on": due}).status_code == 422
    assert coach.post(url, json={"metric": "mood", "target": 7, "due_on": due}).status_code == 422
    assert coach.post(url, json={"metric": "weight", "target": 70, "due_on": TODAY.isoformat()}).status_code == 422
    assert coach.post(url, json={"metric": "weight", "target": 75, "due_on": due}).status_code == 200
    assert coach.post(url, json={"metric": "weight", "target": 74, "due_on": due}).status_code == 409
    goal = coach.get(f"/api/admin/students/{sara.id}/progress").json()["goals"][0]
    assert coach.put(f"/api/admin/goals/{goal['id']}", json={"metric": "weight", "target": 74, "due_on": due}).status_code == 200
    assert coach.delete(f"/api/admin/goals/{goal['id']}").status_code == 200
    assert db.query(ProgressGoal).count() == 0


def test_the_figures_warn_about_pace_stalls_and_the_waist(db, sara):
    _measure(db, sara, 14, weight=80, waist=90)
    _measure(db, sara, 0, weight=77, waist=88)
    assert any("۱٪" in text and "کم شده" in text for text in _texts(db, sara))
    ali = persons_service.create(db, name="علی")
    _measure(db, ali, 40, weight=80, waist=90)
    progress.save_goal(db, ali.id, "weight", 74, _ago(-60))
    _measure(db, ali, 0, weight=80.2, waist=87)
    texts = " ".join(_texts(db, ali))
    assert "۴۰ روز" in texts and "کمر ۳ سانتی‌متر کم شده" in texts and "جهت مخالف" in texts


def test_a_goal_faster_than_is_safe_says_so(db, sara):
    _measure(db, sara, 0, weight=80)
    progress.save_goal(db, sara.id, "weight", 70, _ago(-28))
    assert any("مهلت بیشتری" in text for text in _texts(db, sara))


def test_strength_is_read_from_the_records(db, sara):
    from app.models import Exercise

    press = Exercise(name="پرس سینه")
    db.add(press)
    db.commit()
    records.add(db, sara.id, press.id, 60, 10, _ago(40))
    assert progress.strength(db, sara.id) == []
    records.add(db, sara.id, press.id, 66, 10, _ago(1))
    lift, = progress.strength(db, sara.id)
    assert round(lift.change) == 10
    assert any("پرس سینه" in text for text in _texts(db, sara))


def test_body_fat_is_estimated_from_the_tape(db, sara):
    row = _measure(db, sara, 0, waist=85, neck=38, hip=100)
    assert progress.estimated_fat(None, row) is None
    man = body.save_profile(db, sara.id, Gender.MALE, None, 180)
    assert progress.estimated_fat(man, row) == pytest.approx(16.1, abs=0.5)
    woman = body.save_profile(db, sara.id, Gender.FEMALE, None, 165)
    assert 25 < progress.estimated_fat(woman, row) < 35


def _photo():
    buffer = io.BytesIO()
    Image.new("RGB", (300, 400), (9, 90, 40)).save(buffer, "PNG")
    return {"file": ("me.png", buffer.getvalue(), "image/png")}


def test_a_student_sends_one_report_a_day_and_the_coach_answers(db, coach, sara, monkeypatch):
    told, answered = [], []
    monkeypatch.setattr(notifications, "notify_owner", told.append)
    monkeypatch.setattr(notifications, "notify_person", lambda db, person, text: answered.append(text))
    mine = _signed_in(db, sara)
    assert mine.get("/api/me/progress").json()["is_due"]
    report = {"sizes": {"weight": 70, "biceps": 28}, "scores": {"training": 4, "sleep": 2}, "pain": "زانو"}
    assert mine.post("/api/me/check-ins", json={**report, "sizes": {}}).status_code == 422
    assert mine.post("/api/me/check-ins", json={**report, "scores": {"sleep": 6}}).status_code == 422
    first = mine.post("/api/me/check-ins", json=report).json()
    again = mine.post("/api/me/check-ins", json={**report, "sizes": {"weight": 69.5}}).json()
    assert again["id"] == first["id"] and again["measurement_id"] == first["measurement_id"]
    assert db.query(BodyMeasurement).one().by_student and len(told) == 1 and "زانو" in told[0]
    photo = f"/api/me/measurements/{first['measurement_id']}/photos/1"
    assert mine.post(photo, files=_photo()).status_code == 200
    other = _signed_in(db, persons_service.create(db, name="علی"))
    assert other.post(photo, files=_photo()).status_code == 404

    row, = coach.get("/api/admin/progress").json()
    assert (row["name"], row["unread"], row["is_due"]) == ("سارا", 1, False)
    page = coach.get(f"/api/admin/students/{sara.id}/progress").json()
    assert any("زانو" in s["text"] for s in page["signals"]) and any("خواب" in s["text"] for s in page["signals"])
    review = f"/api/admin/check-ins/{first['id']}/review"
    assert mine.post(review, json={}).status_code == 403
    assert coach.post(review, json={}).status_code == 200 and not answered
    assert coach.post(review, json={"reply": "عالی"}).status_code == 200 and "عالی" in answered[0]
    assert mine.get("/api/me/progress").json()["check_ins"][0]["reply"] == "عالی"
    assert mine.post("/api/me/check-ins", json=report).status_code == 409  # the coach has seen it
    assert mine.post(photo, files=_photo()).status_code == 409
    assert db.query(BodyPhoto).count() == 1


def test_a_student_cannot_add_photos_to_what_the_coach_measured(db, sara):
    row = _measure(db, sara, 0, weight=70)
    assert _signed_in(db, sara).post(f"/api/me/measurements/{row.id}/photos/1", files=_photo()).status_code == 404


def test_a_report_outlives_its_measurement_but_not_its_student(db, sara):
    row = progress.submit(db, sara, {"weight": 70}, {"sleep": 3})
    body.delete_measurement(db, row.measurement_id)
    db.expire_all()
    assert db.query(CheckIn).one().measurement_id is None
    progress.submit(db, sara, {"weight": 70}, {})
    progress.save_goal(db, sara.id, "weight", 65, _ago(-90))
    db.add(ProgressAnalysis(person_id=sara.id, coach_text="a", student_text="b"))
    db.commit()
    persons_service.delete(db, sara.id)
    assert not any(db.query(model).count() for model in (CheckIn, ProgressGoal, ProgressAnalysis, BodyMeasurement))


def test_the_reminder_is_off_until_turned_on_and_comes_once(db, sara, monkeypatch):
    identities.link_identity(db, sara.id, Platform.TELEGRAM, "900")
    kind = classes_service.list_class_types(db)[0]
    courses.create(db, client_id=sara.id, class_type_id=kind.id, sessions_total=12, start_date=_ago(40))
    assert progress.remind(db) == 0
    settings_service.set_value(db, KEY_CHECKIN_REMIND, "1")
    assert progress.remind(db) == 1 and progress.remind(db) == 0
    assert "گزارش ماهانه" in db.query(Notification).one().body
    _measure(db, sara, 5, weight=70, waist=75)
    assert progress.remind(db) == 0


def test_a_weight_alone_is_not_a_monthly_report(db, sara):
    _measure(db, sara, 40, weight=70, waist=75)
    _measure(db, sara, 2, weight=69)
    assert progress.insight(db, sara.id).last_on == _ago(40)
    progress.submit(db, sara, {"weight": 69}, {})  # their own report counts, whatever it holds
    assert progress.insight(db, sara.id).last_on == TODAY


# --- the analysis ---


def test_without_a_key_there_is_no_analysis(db, coach, sara, monkeypatch):
    monkeypatch.setattr(progress_ai, "_ai", lambda: None)
    url = f"/api/admin/students/{sara.id}/analyses"
    assert coach.post(url).status_code == 422  # nothing measured
    _measure(db, sara, 0, weight=70)
    assert coach.post(url).status_code == 503
    assert not coach.get(f"/api/admin/students/{sara.id}/progress").json()["ai_ready"]


def test_the_analysis_never_names_the_student_and_waits_for_the_coach(db, coach, sara, monkeypatch):
    asked, sent = [], []

    class Ai:
        @staticmethod
        def is_ready(db):
            return True

        @staticmethod
        def complete(db, system, user):
            asked.append(user)
            return "```json\n" + json.dumps({"coach": "کالری را کم کن", "student": "آفرین"}) + "\n```"

    monkeypatch.setattr(progress_ai, "_ai", lambda: Ai)
    monkeypatch.setattr(notifications, "notify_person", lambda db, person, text: sent.append(text))
    body.save_profile(db, sara.id, Gender.FEMALE, None, 165, goal="کاهش وزن")
    _measure(db, sara, 30, weight=70)
    progress.save_goal(db, sara.id, "weight", 65, _ago(-60))
    progress.submit(db, sara, {"weight": 68.5}, {"sleep": 3}, win="هر روز پیاده‌روی")
    made = coach.post(f"/api/admin/students/{sara.id}/analyses").json()
    assert made["coach_text"] == "کالری را کم کن" and not made["is_shared"]
    assert "کاهش وزن" in asked[0] and "68.5" in asked[0] and "پیاده‌روی" in asked[0]
    assert "سارا" not in asked[0] and "0912" not in asked[0]

    mine = _signed_in(db, sara)
    assert mine.get("/api/me/progress").json()["analyses"] == []
    share = f"/api/admin/analyses/{made['id']}/share"
    assert coach.post(share, json={"student_text": "آفرین سارا"}).status_code == 200
    seen, = mine.get("/api/me/progress").json()["analyses"]
    assert seen["student_text"] == "آفرین سارا" and seen["coach_text"] is None and len(sent) == 1

    monkeypatch.setattr(Ai, "complete", staticmethod(lambda db, system, user: "نمی‌دانم"))
    assert coach.post(f"/api/admin/students/{sara.id}/analyses").status_code == 503
    assert db.query(ProgressAnalysis).count() == 1
