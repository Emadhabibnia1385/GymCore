"""The weekly check-in: one for a week, its weight, the coach's answer and the reminder."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.copy import growth_texts as G
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError
from app.models import BodyMeasurement, Notification, Platform, StudentType, WeeklyCheckIn
from app.models.setting import KEY_CHECKIN_DAY, KEY_CHECKIN_ON
from app.services import auth as auth_service
from app.services import (
    body,
    check_ins,
    courses,
    identities,
    persons,
    progress,
    retention,
    web_auth,
)
from app.services import settings as settings_service

GOOD = {"training": 5, "food": 4, "sleep": 4, "energy": 4, "stress": 2}


@pytest.fixture()
def student(db):
    settings_service.set_value(db, KEY_CHECKIN_ON, "1")
    person = identities.get_or_create_person(db, Platform.TELEGRAM, "900", "نگار")
    person.student_type = StudentType.ONLINE
    db.commit()
    today = clock.today()
    courses.create_term(db, person.id, today - timedelta(days=20), today + timedelta(days=20))
    return person


def _api(db, person, account, monkeypatch):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, account))
    return api


def test_a_week_is_written_changed_answered_and_closed(db, student, monkeypatch):
    me = _api(db, student, "900", monkeypatch)
    owner = identities.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    auth_service.sync_owner_role(db, Platform.TELEGRAM, "111", owner)
    coach = _api(db, owner, "111", monkeypatch)
    missing = coach.get("/api/admin/weekly-check-ins").json()["missing"]
    assert [m["student"] for m in missing] == ["نگار"]

    assert me.post("/api/me/weekly-check-ins", json={**GOOD, "weight": 70.5}).status_code == 200
    row = db.query(BodyMeasurement).one()
    body.save_measurement(db, student.id, row.measured_on, {"weight": 70.5, "waist": 80}, row.id)
    bad = {**GOOD, "food": 1, "weight": 70, "note": "سخت بود"}
    page = me.post("/api/me/weekly-check-ins", json=bad)
    assert page.json()["current"]["weight"] == 70 and db.query(WeeklyCheckIn).count() == 1
    db.expire_all()
    row = db.query(BodyMeasurement).one()  # the same weighing, and the waist is still there
    assert (row.weight, row.waist) == (70, 80)

    board = coach.get("/api/admin/weekly-check-ins").json()
    assert board["missing"] == [] and board["waiting"][0]["low"] is True
    url = f"/api/admin/weekly-check-ins/{board['waiting'][0]['id']}/reply"
    assert coach.post(url, json={"text": "  "}).status_code == 422
    assert coach.post(url, json={"text": "وعده‌ها را ساده‌تر کن"}).json()["waiting"] == []
    assert me.get("/api/me/weekly-check-ins").json()["current"]["reply"] == "وعده‌ها را ساده‌تر کن"
    assert me.post("/api/me/weekly-check-ins", json=GOOD).status_code == 409
    assert me.post("/api/me/weekly-check-ins", json={**GOOD, "sleep": 6}).status_code == 422
    persons.delete(db, student.id)
    assert db.query(WeeklyCheckIn).count() == 0


def test_the_change_in_weight_is_against_the_last_one_that_had_it(db, student):
    week = check_ins.week_of()
    for ago, weight in ((3, 72.0), (2, None), (1, 71.2)):
        then = week - timedelta(weeks=ago)
        db.add(WeeklyCheckIn(person_id=student.id, week=then, weight=weight, **GOOD))
    db.commit()
    rows = check_ins.of_person(db, student.id)
    assert check_ins.before(db, rows) == {rows[0].id: 72.0, rows[1].id: 72.0}


def test_it_is_closed_until_the_coach_opens_it(db, student):
    settings_service.set_value(db, KEY_CHECKIN_ON, "0")
    with pytest.raises(NotFoundError):
        check_ins.submit(db, student, GOOD)
    assert check_ins.remind(db) == 0


def test_the_reminder_goes_once_a_week_from_its_day_on(db, student, monkeypatch):
    settings_service.set_value(db, KEY_CHECKIN_DAY, "5")  # پنجشنبه
    saturday = check_ins.week_of()
    now = {}
    monkeypatch.setattr(
        clock, "local_now", lambda moment=None: moment or now["at"])
    def at(offset, hour):
        day = saturday + timedelta(days=offset)
        now["at"] = datetime(day.year, day.month, day.day, hour, tzinfo=UTC)
        return check_ins.remind(db)
    assert (at(4, 12), at(5, 8)) == (0, 0)
    assert (at(5, 11), at(5, 17), at(6, 11)) == (1, 0, 0)
    assert db.query(Notification).one().body.startswith("سلام نگار")


def test_a_low_week_and_a_long_silence_are_signs_of_leaving(db, student):
    assert retention.at_risk(db) == []  # it was only just switched on
    row = check_ins.submit(db, student, {**GOOD, "energy": 1})
    assert retention.at_risk(db)[0].reasons == [G.RISK_LOW_CHECKIN]
    row.week = row.week - timedelta(weeks=4)
    db.commit()
    assert retention.at_risk(db)[0].reasons == [G.RISK_NO_CHECKIN]


def test_an_answered_week_is_not_rewritten(db, student):
    row = check_ins.submit(db, student, GOOD)
    check_ins.reply(db, row.id, "عالی", "111")
    with pytest.raises(ConflictError):
        check_ins.submit(db, student, {**GOOD, "food": 1})
    assert db.get(WeeklyCheckIn, row.id).food == 4


def test_a_monthly_report_stands_for_the_week(db, student, monkeypatch):
    me = _api(db, student, "900", monkeypatch)
    assert me.get("/api/me/weekly-check-ins").json()["reported"] is False
    old = check_ins.submit(db, student, GOOD)
    old.week = old.week - timedelta(weeks=4)
    db.commit()
    assert check_ins.missing(db) == [student]
    assert retention.at_risk(db)[0].reasons == [G.RISK_NO_CHECKIN]

    progress.submit(db, student, {"weight": 70, "waist": 80}, {})
    assert check_ins.missing(db) == [] and retention.at_risk(db) == []
    page = me.get("/api/me/weekly-check-ins").json()
    assert page["reported"] is True and page["current"] is None


def test_a_monthly_report_completes_the_weighing_of_the_same_day(db, student):
    check_ins.submit(db, student, GOOD, 70.5)
    progress.submit(db, student, {"weight": 70.5, "waist": 80}, {})
    row = db.query(BodyMeasurement).one()
    assert (row.weight, row.waist) == (70.5, 80)
