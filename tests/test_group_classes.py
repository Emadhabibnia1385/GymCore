"""Group classes: never more people than places, the queue in order, and the code at the door."""

from datetime import timedelta

import pytest

from app.core import clock
from app.core.config import get_settings
from app.models import AttendanceStatus
from app.services import attendance, courses, door, group_classes, persons
from app.services import classes as classes_service
from tests.athlete import athlete, coach


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)


def _class(db, **more):
    fields = dict(title="یوگا", day=clock.today() + timedelta(days=2), start="18:00", minutes=60,
                  capacity=1) | more
    return group_classes.create(db, **fields)[0]


def test_booking_queue_and_promotion(db):
    _, his = coach(db)
    row = _class(db)
    (first, sara), (second, mina), (_, zari) = (athlete(db, n) for n in ("سارا", "مینا", "زری"))
    url = f"/api/me/group-classes/{row.id}"
    assert sara.post(f"{url}/book").json()["row"]["mine"] == "BOOKED"
    assert sara.post(f"{url}/book").json()["row"]["booked"] == 1  # pressed twice
    assert mina.post(f"{url}/book").json()["row"]["queue"] == 1
    assert zari.post(f"{url}/book").json()["row"]["queue"] == 2
    seen = mina.get("/api/me/group-classes").json()
    assert "guests" not in seen[0]  # who else comes is not an athlete's business
    sara.post(f"{url}/cancel")
    mine = [api.get("/api/me/group-classes").json()[0] for api in (sara, mina, zari)]
    assert [m["mine"] for m in mine] == [None, "BOOKED", "WAITING"]
    his.put(f"/api/admin/group-classes/{row.id}", json={
        "title": "یوگا", "day": row.day.isoformat(), "start": "18:00", "capacity": 2})
    assert zari.get("/api/me/group-classes").json()[0]["mine"] == "BOOKED"
    assert his.delete(f"/api/admin/group-classes/{row.id}").status_code == 409


def test_cancelling_too_late_and_calling_off(db):
    row = _class(db, day=clock.today() + timedelta(days=1), cancel_hours=48)
    person, sara = athlete(db)
    sara.post(f"/api/me/group-classes/{row.id}/book")
    assert sara.post(f"/api/me/group-classes/{row.id}/cancel").status_code == 409
    group_classes.call_off(db, row.id)
    assert sara.get("/api/me/group-classes").json()[0]["cancelled"]
    assert sara.post(f"/api/me/group-classes/{row.id}/book").status_code == 409


def test_every_week(db):
    _, his = coach(db)
    day = clock.today() + timedelta(days=1)
    his.post("/api/admin/group-classes", json={
        "title": "TRX", "day": day.isoformat(), "start": "۷:۳۰", "capacity": 8, "weeks": 3})
    rows = his.get("/api/admin/group-classes").json()
    assert [r["iso"] for r in rows] == [(day + timedelta(weeks=n)).isoformat() for n in range(3)]
    assert rows[0]["start"] == "07:30"


def test_door_code_changes_and_dies(db):
    code, left = door.current(db, now=3000.0)
    assert left == 30 and door.is_good(db, code, 3000.0)
    assert door.is_good(db, code, 3080.0) and not door.is_good(db, code, 3100.0)
    assert not door.is_good(db, "", 3000.0) and not door.is_good(db, "۱۲۳", 3000.0)


def test_arriving_records_today_once(db):
    _, his = coach(db)
    person, sara = athlete(db)
    shown = his.get("/api/admin/door").json()
    assert shown["qr"].startswith("<svg")
    code = {"code": shown["code"]}
    assert sara.post("/api/me/door", json=code).status_code == 409  # nothing today
    kind = classes_service.list_class_types(db, only_active=True)[0]
    today = clock.today()
    from app.services.schedule import persian_weekday

    weekday = persian_weekday(today)
    course = courses.create(
        db, client_id=person.id, class_type_id=kind.id, sessions_total=12, tuition=0,
        start_date=today, weekdays=str(weekday), class_times=f"{weekday}@18:00")
    assert sara.post("/api/me/door", json={"code": "00000000"}).status_code == 422
    first, second = (sara.post("/api/me/door", json=code).json() for _ in range(2))
    assert not first[0]["again"] and second[0]["again"]
    events = attendance.list_for_course(db, course.id)
    assert [e.status for e in events] == [AttendanceStatus.PRESENT]
    assert sara.get("/api/admin/door").status_code == 403


def test_deleting_a_person_leaves_the_class(db):
    row = _class(db)
    person, sara = athlete(db)
    sara.post(f"/api/me/group-classes/{row.id}/book")
    persons.delete(db, person.id)
    db.expire_all()
    assert group_classes.booked(group_classes.get(db, row.id)) == []
