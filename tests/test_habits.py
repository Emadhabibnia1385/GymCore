"""Daily habits, days in a row, and challenges scored from what was recorded."""

from datetime import timedelta

import pytest

from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import DomainError
from app.models import ChallengeMetric, HabitKind
from app.services import challenges, habits, training
from tests.athlete import athlete, coach, program


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)


def test_a_day_of_habits(db):
    _, his = coach(db)
    person, sara = athlete(db)
    _, mina = athlete(db, "مینا")
    assert sara.post("/api/me/habits", json={"kind": "STEPS"}).status_code == 404
    his.put("/api/admin/habits/switch", json={"on": True})
    own = sara.post("/api/me/habits", json={"kind": "STEPS", "target": 8000}).json()["habits"][0]
    his.post(f"/api/admin/students/{person.id}/habits",
             json={"kind": "CUSTOM", "title": "کشش", "unit": "بار", "target": 1})
    given = next(h for h in sara.get("/api/me/habits").json()["habits"] if h["by_coach"])
    assert sara.delete(f"/api/me/habits/{given['id']}").status_code == 409
    assert mina.put(f"/api/me/habits/{own['id']}/log", json={"amount": 5}).status_code == 404
    seen = sara.put(f"/api/me/habits/{own['id']}/log", json={"amount": 8000}).json()
    assert seen["days"][-1] | {"date": ""} == {
        "iso": clock.today().isoformat(), "date": "", "done": 1, "total": 2}
    seen = sara.put(f"/api/me/habits/{given['id']}/log", json={"amount": 1}).json()
    assert seen["streak"] == 1
    old = (clock.today() - timedelta(days=5)).isoformat()
    late = sara.put(f"/api/me/habits/{own['id']}/log", json={"amount": 9, "day": old})
    assert late.status_code == 422


def test_weekly_report_matters_are_not_offered():
    assert not {"SLEEP", "FOOD", "ENERGY"} & set(HabitKind.__members__)


def test_challenge_counts_real_training_and_names_only_members(db):
    habits.set_on(db, True)
    _, his = coach(db)
    person, sara = athlete(db)
    _, mina = athlete(db, "مینا")
    today = clock.today()
    his.post("/api/admin/challenges", json={
        "title": "یک ماه تمرین", "metric": "TRAINING_DAYS", "goal": 1,
        "starts_on": today.isoformat(), "ends_on": (today + timedelta(days=20)).isoformat()})
    row = sara.get("/api/me/challenges").json()["rows"][0]
    assert row["table"] == [] and not row["joined"]
    sara.post(f"/api/me/challenges/{row['id']}/join")
    workout, item, squat = program(db, person)
    live = training.start(db, person, workout.id)
    training.log_set(db, live, item.id, squat.id, 1, 5, 60)
    training.finish(db, live)
    table = sara.get("/api/me/challenges").json()["rows"][0]["table"]
    assert table == [{"place": 1, "name": "سارا", "score": 1, "reached": True, "me": True}]
    assert mina.get("/api/me/challenges").json()["rows"][0]["table"] == []
    joined = mina.post(f"/api/me/challenges/{row['id']}/join").json()["rows"][0]
    assert [r["place"] for r in joined["table"]] == [1, 2]
    left = mina.post(f"/api/me/challenges/{row['id']}/leave").json()["rows"][0]
    assert left["table"] == [] and left["members"] == 1


def test_challenge_dates_must_make_sense(db):
    today = clock.today()
    with pytest.raises(DomainError):
        challenges.save(
            db, "x", ChallengeMetric.STEPS, today, today - timedelta(days=1))
