"""1RM records, and the weights they put into a program."""
# ruff: noqa: E501

import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.core.config import get_settings
from app.models import Exercise, Platform, Workout
from app.services import auth as auth_service
from app.services import identities as identities_service
from app.services import persons as persons_service
from app.services import records, web_auth, workout_pdf, workouts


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


@pytest.fixture()
def bank(db):
    rows = [Exercise(name="Bench press"), Exercise(name="Row")]
    db.add_all(rows)
    db.commit()
    return [row.id for row in rows]


def test_the_coachs_formula():
    assert records.one_rm(90, 10) == pytest.approx(120)
    assert records.one_rm(100, 1) == 100  # one repetition is the maximum itself


@pytest.mark.parametrize(("text", "value"), [
    ("80%", 80), ("۸۰٪", 80), ("80 %", 80), ("80", 80), ("72.5%", 72.5), ("5%", 5),
    ("8", None), ("RPE 8", None), ("70-80%", None), ("", None), (None, None), ("900%", None),
])
def test_only_one_plain_percentage_counts(text, value):
    assert records.percent(text) == value


def _program(db, coach, person, items):
    made = coach.post("/api/admin/workouts", json={"person_id": person.id, "title": "روز اول"}).json()["id"]
    body = {"title": "روز اول", "program_date": "2026-12-01", "items": items}
    assert coach.put(f"/api/admin/workouts/{made}", json=body).status_code == 200
    coach.post(f"/api/admin/workouts/{made}/send")
    return made


def test_a_record_turns_percentages_into_kilos_everywhere(db, coach, bank):
    student, other = persons_service.create(db, name="سارا"), persons_service.create(db, name="علی")
    lift = {"section": "MAIN", "exercise_id": bank[0], "sets": [{"intensity": "80%", "reps": "8"}, {"intensity": "70%", "weight": "50kg"}, {"intensity": "RPE 8"}]}
    made = _program(db, coach, student, [lift])
    mine = _signed_in(db, student)
    seen = lambda: mine.get(f"/api/me/workouts/{made}").json()["item_list"][0]  # noqa: E731
    assert [s["weight"] for s in seen()["sets"]] == [None, "50kg", None]

    saved = mine.post("/api/me/records", json={"exercise_id": bank[0], "weight": 90, "reps": 10}).json()
    assert saved["one_rm"] == 120 and saved["by_student"]
    item = seen()
    assert item["one_rm"] == "120"
    assert [s["weight"] for s in item["sets"]] == ["96 kg", "50kg", None]  # what the coach typed stays
    workout = db.get(Workout, made)
    assert "96 kg" in "".join(workouts.as_messages(workout))
    assert workout_pdf.render(workout).startswith(b"%PDF")
    # The builder still gets the empty field, or saving would freeze today's weight.
    assert coach.get(f"/api/admin/workouts/{made}").json()["item_list"][0]["sets"][0]["weight"] is None

    coach.post(f"/api/admin/students/{student.id}/records", json={"exercise_id": bank[0], "weight": 100, "reps": 15})
    assert seen()["sets"][0]["weight"] == "120 kg"  # the newest record is the one that counts
    assert coach.get(f"/api/admin/students/{other.id}/records").json() == []


def test_a_typed_one_rm_wins_and_a_superset_shows_both(db, coach, bank):
    student = persons_service.create(db, name="سارا")
    records.add(db, student.id, bank[0], 60, 10)
    records.add(db, student.id, bank[1], 30, 10)
    line = {"section": "MAIN", "exercise_id": bank[0], "sets": [{"intensity": "50%"}]}
    made = _program(db, coach, student, [{**line, "one_rm": "101"}, {**line, "pair_id": bank[1]}])
    typed, pair = _signed_in(db, student).get(f"/api/me/workouts/{made}").json()["item_list"]
    assert typed["sets"][0]["weight"] == "50.5 kg"
    assert (pair["one_rm"], pair["sets"][0]["weight"]) == ("80 + 40", "40 + 20 kg")


def test_who_may_write_what(db, coach, bank):
    student = persons_service.create(db, name="سارا")
    mine = _signed_in(db, student)
    good = {"exercise_id": bank[0], "weight": 50, "reps": 5}
    for bad in ({"weight": 0}, {"weight": 5000}, {"reps": 0}, {"reps": 99}, {"recorded_on": "2090-01-01"}):
        assert mine.post("/api/me/records", json={**good, **bad}).status_code == 422
    assert mine.post("/api/me/records", json={**good, "exercise_id": 999}).status_code == 404
    row = mine.post("/api/me/records", json=good).json()["id"]
    assert mine.delete(f"/api/admin/records/{row}").status_code == 403
    assert coach.delete(f"/api/admin/exercises/{bank[0]}").status_code == 409  # history uses it
    assert coach.delete(f"/api/admin/records/{row}").status_code == 200
    assert mine.get("/api/me/records").json() == []
