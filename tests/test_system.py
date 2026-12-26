"""Is it running, what is left to set up, and the coach's own copy of everything."""

import io
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.api.main import app
from app.core import clock
from app.core.config import get_settings
from app.models import (
    AttendanceStatus,
    Notification,
    NotificationKind,
    NotificationStatus,
    PaymentKind,
    Platform,
)
from app.models.setting import KEY_CARD_NUMBER, KEY_GYM_NAME
from app.notifications import service as ledger
from app.notifications import worker
from app.services import (
    attendance,
    classes,
    contact_links,
    courses,
    heartbeat,
    payments,
    persons,
    web_auth,
)
from app.services import auth as auth_service
from app.services import identities as identities_service
from app.services import settings as settings_service


@pytest.fixture()
def coach(db, monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)
    monkeypatch.setattr(heartbeat, "_last", {})
    person = identities_service.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    auth_service.sync_owner_role(db, Platform.TELEGRAM, "111", person)
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, "111"))
    return api


def _parts(coach):
    return {part["key"]: part["state"] for part in coach.get("/api/admin/system").json()["parts"]}


def _backup_at(tmp_path, days, more=""):
    at = datetime.now(UTC) - timedelta(days=days)
    (tmp_path / ".last-backup").write_text(f"{at.isoformat(timespec='seconds')}{more}\n")


def test_what_is_running_and_what_stopped(db, coach, monkeypatch, tmp_path):
    assert _parts(coach) == {"telegram": "off", "bale": "off", "worker": "bad", "backup": "bad"}

    monkeypatch.setattr(get_settings(), "telegram_bot_token", "1:token")
    heartbeat.beat(heartbeat.WORKER)
    _backup_at(tmp_path, 1)
    assert _parts(coach) == {"telegram": "bad", "bale": "off", "worker": "ok", "backup": "ok"}
    assert coach.get("/api/admin/system").json()["problems"] == 1

    heartbeat.beat(heartbeat.TELEGRAM)
    long_ago = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    settings_service.set_value(db, "beat_worker", long_ago)
    _backup_at(tmp_path, 5)
    assert _parts(coach) == {"telegram": "ok", "bale": "off", "worker": "bad", "backup": "bad"}
    _backup_at(tmp_path, 0, " no-files")
    assert _parts(coach)["backup"] == "bad"


def test_the_worker_shows_it_is_alive_while_it_waits(db, coach, monkeypatch):
    waits = []
    now = [0.0]
    monkeypatch.setattr(worker.time, "monotonic", lambda: now[0])

    def sleep(seconds):
        waits.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(worker.time, "sleep", sleep)
    worker.rest(150)
    assert waits == [60, 60, 30]
    assert heartbeat.last(db, heartbeat.WORKER) is not None


def test_messages_that_never_arrived_are_named(db, coach, monkeypatch):
    person = persons.create(db, name="سارا")
    identities_service.get_or_create_person(db, Platform.TELEGRAM, "900", "سارا")
    identity = persons.find_by_platform_id(db, Platform.TELEGRAM, "900").identities[0]
    identity.person_id = person.id
    db.commit()
    monkeypatch.setattr(ledger, "sender", lambda *_: False)
    row = ledger.queue(db, person.id, NotificationKind.BROADCAST, "فردا باشگاه تعطیل است")
    for _ in range(ledger.MAX_RETRIES):
        ledger.deliver(db, row)
    assert row.status == NotificationStatus.FAILED
    seen = coach.get("/api/admin/system").json()
    assert seen["failed_total"] == 1
    assert (seen["failed"][0]["student"], seen["failed"][0]["text"]) == (
        "سارا", "فردا باشگاه تعطیل است")
    db.get(Notification, row.id).failed_at = datetime(2020, 1, 1)
    db.commit()
    assert coach.get("/api/admin/system").json()["failed_total"] == 0


def test_the_getting_started_list_follows_the_data(db, coach):
    for row in classes.list_class_types(db):
        classes.delete(db, row.id)

    def done():
        return {s["key"] for s in coach.get("/api/admin/setup").json()["steps"] if s["done"]}

    assert done() == set() and coach.get("/api/admin/setup").json()["shown"]
    settings_service.set_value(db, KEY_GYM_NAME, "باشگاه آرش")
    settings_service.set_value(db, KEY_CARD_NUMBER, "6037990000000000")
    for link in contact_links.list_all(db):
        contact_links.set_active(db, link.id, False)
    assert done() == {"brand", "card"}  # no way to reach the coach is not «done» either
    contact_links.create(db, "mine", "تلگرام", "https://t.me/arash")
    kind = classes.create(db, title="فیتنس")
    person = persons.create(db, name="سارا")
    assert coach.get("/api/admin/setup").json()["shown"]
    courses.create(db, client_id=person.id, class_type_id=kind.id, sessions_total=8,
                   start_date=clock.today())
    seen = coach.get("/api/admin/setup").json()
    assert all(s["done"] for s in seen["steps"]) and not seen["shown"]


def test_the_getting_started_list_can_be_closed(db, coach):
    assert coach.post("/api/admin/setup/hide").status_code == 200
    assert not coach.get("/api/admin/setup").json()["shown"]


def test_everything_goes_out_as_one_excel_file(db, coach):
    kind = classes.list_class_types(db, only_active=True)[0]
    person = persons.create(db, name="=1+1", note="خط\x07")
    course = courses.create(
        db, client_id=person.id, class_type_id=kind.id, sessions_total=12, tuition=1_000_000,
        start_date=clock.today(), weekdays="0,1,2,3,4,5,6",
    )
    payments.record(db, person.id, 400_000, PaymentKind.TUITION, clock.today(),
                    course_id=course.id, notify=False)
    attendance.record(db, course.id, clock.today(), AttendanceStatus.ABSENT_UNAUTHORIZED)
    attendance.record(db, course.id, clock.today(), AttendanceStatus.PRESENT)

    answer = coach.get("/api/admin/export")
    assert answer.status_code == 200 and "no-store" in answer.headers["cache-control"]
    book = load_workbook(io.BytesIO(answer.content))
    assert len(book.sheetnames) == 7
    name = book["ورزشکاران"]["B2"]
    assert (name.value, name.data_type) == ("=1+1", "s")  # words, not a formula
    row = {h.value: c.value for h, c in zip(*book["دوره‌ها"].iter_rows(max_row=2), strict=True)}
    assert (row["جلسهٔ مانده"], row["پرداخت‌شده"], row["مانده"]) == (11, 400_000, 600_000)
    assert book["حضور و غیاب"].max_row == 2  # the correction replaced what it corrected
    assert book["پرداخت‌ها"]["F2"].value == 400_000
