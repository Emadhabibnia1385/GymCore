"""The live workout: sets as they were lifted, records that are true, and nobody else's eyes."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core import clock
from app.core.config import get_settings
from app.models import ExerciseRecord, TrainingSession
from app.services import training, workouts
from tests.athlete import athlete, coach, program, signed_in


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)


def _log(api, session, item, exercise, no, reps, weight):
    return api.put(f"/api/me/training/{session}/sets", json={
        "item_id": item.id, "exercise_id": exercise.id, "set_no": no, "reps": reps,
        "weight": weight})


def test_a_whole_workout(db):
    person, api = athlete(db)
    workout, item, squat = program(db, person)
    live = api.post("/api/me/training", json={"workout_id": workout.id}).json()
    assert [s["rest"] for s in live["plan"][str(item.id)]] == [90, 90]
    assert live["plan"][str(item.id)][0]["kilos"] == [60]
    # Opened again (a second tab, a lost connection): the same visit goes on.
    again = api.post("/api/me/training", json={"workout_id": workout.id}).json()
    assert again["id"] == live["id"]

    first = _log(api, live["id"], item, squat, 1, 8, 60).json()
    assert first["done"] == [] and first["totals"]["volume"] == 480
    # The same press twice changes nothing; a correction replaces it.
    _log(api, live["id"], item, squat, 1, 8, 60)
    fixed = _log(api, live["id"], item, squat, 1, 10, 60).json()
    assert [s["reps"] for s in fixed["sets"]] == [10]
    second = _log(api, live["id"], item, squat, 2, 8, 62.5).json()
    assert second["done"] == [item.id]  # every set is in: ticked by itself
    assert item.id in workouts.checks(db, workout)[clock.today()]

    ended = api.post(f"/api/me/training/{live['id']}/finish", json={"effort": 7})
    assert ended.status_code == 200 and ended.json()["totals"]["sets"] == 2
    assert _log(api, live["id"], item, squat, 1, 5, 60).status_code == 409
    assert api.get("/api/me/training").json()[0]["title"] == "روز پا"
    _, his = coach(db)
    assert len(his.get(f"/api/admin/students/{person.id}/training").json()) == 1


def test_records_are_only_real_ones(db):
    person, _ = athlete(db)
    workout, item, squat = program(db, person)
    first = training.start(db, person, workout.id)
    entry = training.log_set(db, first, item.id, squat.id, 1, 5, 60)
    assert not entry.is_record  # the first weight ever is where they start
    training.finish(db, first)
    second = training.start(db, person, workout.id)
    wrong = training.log_set(db, second, item.id, squat.id, 1, 5, 600)
    assert wrong.is_record
    fixed = training.log_set(db, second, item.id, squat.id, 1, 5, 60)
    assert not fixed.is_record
    assert training.log_set(db, second, item.id, squat.id, 2, 5, 65).is_record
    training.finish(db, second)
    training.finish(db, second)  # pressed twice
    kept = db.scalars(select(ExerciseRecord).where(ExerciseRecord.person_id == person.id)).all()
    assert [r.weight for r in kept] == [65]
    third = training.start(db, person, workout.id)
    assert [s.weight for s in training.last_time(db, third)[squat.id].sets] == [60, 65]


@pytest.mark.parametrize("reps,weight", [(0, 60), (5, 5000), (5, -1), (9999, 10)])
def test_impossible_figures_are_refused(db, reps, weight):
    person, api = athlete(db)
    workout, item, squat = program(db, person)
    live = api.post("/api/me/training", json={"workout_id": workout.id}).json()
    assert _log(api, live["id"], item, squat, 1, reps, weight).status_code == 422


def test_nobody_reaches_anothers_workout(db):
    person, api = athlete(db)
    workout, item, squat = program(db, person)
    live = api.post("/api/me/training", json={"workout_id": workout.id}).json()
    _, other = athlete(db, "مینا")
    assert other.post("/api/me/training", json={"workout_id": workout.id}).status_code == 404
    assert other.get(f"/api/me/training/{live['id']}").status_code == 404
    assert _log(other, live["id"], item, squat, 1, 5, 60).status_code == 404
    assert other.delete(f"/api/me/training/{live['id']}").status_code == 404
    assert api.get(f"/api/me/training/{live['id']}").status_code == 200


def test_a_forgotten_visit_does_not_stay_open(db):
    person, _ = athlete(db)
    workout, item, squat = program(db, person)
    row = training.start(db, person, workout.id)
    training.log_set(db, row, item.id, squat.id, 1, 5, 60)
    row.started_at -= timedelta(days=2)
    db.commit()
    assert training.open_one(db, person.id) is None
    assert row.finished_at is not None  # what was logged is kept
    empty = training.start(db, person, workout.id)
    empty.started_at -= timedelta(days=2)
    db.commit()
    training.open_one(db, person.id)
    assert len(db.scalars(select(TrainingSession)).all()) == 1


def test_empty_workout_is_put_aside_not_finished(db):
    person, _ = athlete(db)
    api = signed_in(db, person)
    workout, *_ = program(db, person)
    live = api.post("/api/me/training", json={"workout_id": workout.id}).json()
    assert api.post(f"/api/me/training/{live['id']}/finish", json={}).status_code == 422
    assert api.delete(f"/api/me/training/{live['id']}").status_code == 200
    assert api.get("/api/me/training/open").json()["id"] is None


@pytest.mark.parametrize("text,seconds", [
    ("90", 90), ("۲ دقیقه", 120), ("2", 120), ("1:30", 90), ("60s", 60), ("کم", None), (None, None),
])
def test_rest_is_read_from_the_coachs_words(text, seconds):
    assert training.rest_seconds(text) == seconds
