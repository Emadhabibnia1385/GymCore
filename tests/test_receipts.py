"""A student's payments: debts, the receipt, the coach's answer, the next period's price."""
# ruff: noqa: E501

import io
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api.main import app
from app.core import clock
from app.core.config import get_settings
from app.models import (
    AttendanceStatus,
    CourseStatus,
    Notification,
    Payment,
    PaymentKind,
    PaymentReceipt,
    Platform,
    StudentType,
)
from app.models.setting import KEY_CARD_NUMBER
from app.notifications import service as ledger
from app.services import attendance, classes, courses, payments, persons, receipts, web_auth
from app.services import auth as auth_service
from app.services import identities as identities_service
from app.services import settings as settings_service
from scripts import amounts_to_toman


def _day(offset):
    return clock.today() + timedelta(days=offset)


def _picture():
    out = io.BytesIO()
    Image.new("RGB", (40, 60), "white").save(out, "PNG")
    return out.getvalue()


@pytest.fixture()
def coach(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    person = identities_service.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    auth_service.sync_owner_role(db, Platform.TELEGRAM, "111", person)
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, "111"))
    return api


@pytest.fixture()
def sent(monkeypatch):
    """What the bots were asked to deliver."""
    out = []
    monkeypatch.setattr(ledger, "sender", lambda platform, chat, text: out.append(text) or True)
    return out


@pytest.fixture()
def student(db):
    person = identities_service.get_or_create_person(db, Platform.TELEGRAM, "900", "نگار")
    person.student_type = StudentType.ONLINE
    db.commit()
    return person


def _login(db, person):
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, "900"))
    return api


def _send(api, course, amount, for_next=False):
    return api.post(
        "/api/me/payments/receipts", files={"file": ("r.png", _picture(), "image/png")},
        data={"course_id": course.id, "amount": amount, "for_next": str(for_next).lower()},
    )


def test_a_debt_is_paid_only_when_the_coach_approves(db, coach, student):
    settings_service.set_value(db, KEY_CARD_NUMBER, "6037991111111111")
    course = courses.create_term(db, student.id, _day(-5), _day(25), 3_000_000)
    me = _login(db, student)
    page = me.get("/api/me/payments").json()
    assert (page["card"], page["debts"][0]["left"]) == ("6037991111111111", 3_000_000)

    assert _send(me, course, 1_000_000).status_code == 200
    assert payments.total_paid(db, course.id) == 0
    assert _send(me, course, 1_000_000).status_code == 409  # one at a time
    row = coach.get("/api/admin/deposits").json()[0]
    assert (row["kind"], row["amount"], row["expected"]) == ("course", 1_000_000, 3_000_000)
    assert coach.get(f"/api/admin/deposits/{row['id']}/receipt").headers["content-type"] == "image/webp"

    assert coach.post(f"/api/admin/deposits/{row['id']}/approve", json={"amount": 900_000}).status_code == 200
    assert coach.post(f"/api/admin/deposits/{row['id']}/approve", json={"amount": 900_000}).status_code == 409
    assert payments.total_paid(db, course.id) == 900_000  # what arrived, once
    assert coach.get("/api/admin/deposits").json() == []
    page = me.get("/api/me/payments").json()
    assert (page["debts"][0]["left"], page["receipts"][0]["status"]) == (2_100_000, "APPROVED")
    done = coach.get("/api/admin/deposits/reviewed").json()[0]
    assert (done["name"], done["amount"]) == ("نگار", 900_000)


def test_a_refused_receipt_says_why_and_can_be_sent_again(db, coach, student):
    course = courses.create_term(db, student.id, _day(-5), _day(25), 3_000_000)
    me = _login(db, student)
    _send(me, course, 3_000_000)
    row = coach.get("/api/admin/deposits").json()[0]
    assert coach.post(f"/api/admin/deposits/{row['id']}/reject", json={"reason": " "}).status_code == 422
    assert coach.post(f"/api/admin/deposits/{row['id']}/reject", json={"reason": "ناخوانا"}).status_code == 200
    assert me.get("/api/me/payments").json()["receipts"][0]["reject_reason"] == "ناخوانا"
    assert payments.total_paid(db, course.id) == 0
    assert _send(me, course, 3_000_000).status_code == 200


def test_the_next_period_has_its_own_price(db, coach, student, sent):
    course = courses.create_term(db, student.id, _day(-25), _day(5), 600_000)
    payments.record(db, student.id, 600_000, PaymentKind.TUITION, _day(-25), course_id=course.id)
    me = _login(db, student)
    assert me.get("/api/me/payments").json()["next"][0]["amount"] is None
    assert _send(me, course, 600_000, for_next=True).status_code == 409  # no price yet
    assert coach.get("/api/admin/payments/ending").json()[0]["next_tuition"] is None

    saved = coach.put(f"/api/admin/courses/{course.id}/next-price", json={"tuition": 6_000_000})
    assert saved.status_code == 200 and len(sent) == 1 and "6,000,000" in sent[0]
    db.refresh(course)
    assert course.tuition == 600_000  # this period stays as agreed
    assert receipts.remind_ending(db) == 0  # already told

    assert _send(me, course, 6_000_000, for_next=True).status_code == 200
    row = coach.get("/api/admin/deposits").json()[0]
    assert row["for_next"] and row["expected"] == 6_000_000
    coach.post(f"/api/admin/deposits/{row['id']}/approve", json={"amount": 6_000_000})
    db.expire_all()
    new = courses.active_course(db, student.id)
    assert new.id != course.id and (new.tuition, new.next_tuition) == (6_000_000, None)
    assert new.start_date == course.end_date + timedelta(days=1)
    assert payments.course_balance(db, new)["outstanding"] == 0
    assert course.status == CourseStatus.FINISHED
    assert me.get("/api/me/payments").json()["next"] == []


def test_paying_early_keeps_the_sessions_still_left(db, coach, student):
    kind = classes.create(db, title="فیتنس")
    course = courses.create(db, student.id, kind.id, 8, tuition=1_000_000, start_date=_day(-20))
    for back in range(6):
        attendance.record(db, course.id, _day(-back - 1), AttendanceStatus.PRESENT)
    courses.set_next_fees(db, course.id, 2_000_000)
    _send(_login(db, student), course, 2_000_000, for_next=True)
    row = coach.get("/api/admin/deposits").json()[0]
    coach.post(f"/api/admin/deposits/{row['id']}/approve", json={"amount": 2_000_000})
    new = courses.active_course(db, student.id)
    assert (new.sessions_total, new.tuition) == (10, 2_000_000)


def test_a_course_the_coach_renewed_first_is_not_opened_twice(db, coach, student):
    course = courses.create_term(db, student.id, _day(-25), _day(5), 600_000)
    courses.set_next_fees(db, course.id, 700_000)
    _send(_login(db, student), course, 700_000, for_next=True)
    made = coach.post(f"/api/admin/courses/{course.id}/renew").json()["id"]
    row = coach.get("/api/admin/deposits").json()[0]
    coach.post(f"/api/admin/deposits/{row['id']}/approve", json={"amount": 700_000})
    assert len(courses.list_courses(db, client_id=student.id)) == 2
    assert courses.get(db, made).tuition == 700_000 and payments.total_paid(db, made) == 700_000


def test_nothing_is_kept_when_opening_the_next_period_fails(db, student, monkeypatch):
    course = courses.create_term(db, student.id, _day(-25), _day(5), 600_000)
    courses.set_next_fees(db, course.id, 700_000)
    row = receipts.submit(db, student, course.id, 700_000, _picture(), for_next=True)

    def broken(*args, **kwargs):
        raise RuntimeError
    monkeypatch.setattr(payments, "record", broken)
    with pytest.raises(RuntimeError):
        receipts.approve(db, row.id, 700_000, "x")
    db.expire_all()
    assert [r.id for r in receipts.waiting(db)] == [row.id]
    assert len(courses.list_courses(db, client_id=student.id)) == 1


def test_the_automatic_reminder_waits_for_a_price_and_goes_once(db, student):
    course = courses.create_term(db, student.id, _day(-25), _day(5), 600_000)
    assert receipts.remind_ending(db) == 0
    courses.set_next_fees(db, course.id, 700_000)
    assert (receipts.remind_ending(db), receipts.remind_ending(db)) == (1, 0)
    assert "700,000" in db.query(Notification).one().body


def test_a_debt_is_reminded_once_a_day(db, coach, student, sent):
    course = courses.create_term(db, student.id, _day(-5), _day(25), 3_000_000)
    assert coach.post(f"/api/admin/courses/{course.id}/remind-debt").status_code == 200
    assert coach.post(f"/api/admin/courses/{course.id}/remind-debt").status_code == 409
    assert len(sent) == 1 and "3,000,000" in sent[0]
    assert coach.get("/api/admin/payments/owing").json()[0]["reminded"]
    alone = persons.create(db, name="بی‌ربات")
    other = courses.create_term(db, alone.id, _day(-5), _day(25), 10)
    assert coach.post(f"/api/admin/courses/{other.id}/remind-debt").status_code == 409


def test_another_students_course_stays_theirs(db, student, coach):
    other = persons.create(db, name="دیگری")
    course = courses.create_term(db, other.id, _day(-5), _day(25), 3_000_000)
    me = _login(db, student)
    assert _send(me, course, 1_000).status_code == 404
    assert me.get("/api/admin/deposits").status_code in (401, 403)
    assert me.get("/api/me/payments").json()["debts"] == []


def test_deleting_takes_the_receipts_but_a_deleted_course_leaves_them(db, student):
    course = courses.create_term(db, student.id, _day(-5), _day(25), 3_000_000)
    row = receipts.submit(db, student, course.id, 5_000, _picture())
    path = receipts.path_of(row)
    courses.delete(db, course.id)
    db.expire_all()
    assert receipts.get(db, row.id).course_id is None
    receipts.approve(db, row.id, 5_000, "x")
    assert db.query(Payment).one().kind == PaymentKind.OTHER
    persons.delete(db, student.id)
    assert db.query(PaymentReceipt).count() == 0 and not path.exists()


def test_amounts_in_thousands_become_toman_once(db, student):
    course = courses.create_term(db, student.id, _day(-5), _day(25), 6_000)
    payments.record(db, student.id, -500, PaymentKind.OTHER, _day(0))
    payments.record(db, student.id, 1_400_000, PaymentKind.OTHER, _day(0))
    assert sum(amounts_to_toman.run(db).values()) == 2
    assert courses.get(db, course.id).tuition == 6_000
    amounts_to_toman.run(db, apply=True)
    assert sum(amounts_to_toman.run(db, apply=True).values()) == 0
    assert courses.get(db, course.id).tuition == 6_000_000
    assert sorted(p.amount for p in db.query(Payment)) == [-500_000, 1_400_000]


def test_two_years_of_renewals_leave_one_running_term_and_no_missing_toman(db, coach, sent, monkeypatch):
    """The faults of a renewal show only after months, so the months are gone through here."""
    person = persons.create(db, name="سارا", student_type=StudentType.ONLINE)
    began = clock.today()
    now = [began]
    monkeypatch.setattr(clock, "today", lambda: now[0])
    course = courses.create_term(db, person.id, began, began + timedelta(days=29), 1_000_000)
    payments.record(db, person.id, 1_000_000, PaymentKind.TUITION, began, course_id=course.id, notify=False)
    price = 1_000_000
    for month in range(24):
        now[0] = course.end_date - timedelta(days=3)
        price += 50_000
        receipts.set_next_price(db, course.id, price, 0, tell=False, by="111")
        row = receipts.submit(db, person, course.id, price, _picture(), for_next=True)
        assert coach.post(f"/api/admin/deposits/{row.id}/approve", json={"amount": price}).status_code == 200
        # The coach's second press, or a second phone: refused, and nothing is written twice.
        assert coach.post(f"/api/admin/deposits/{row.id}/approve", json={"amount": price}).status_code == 409
        db.expire_all()
        running = courses.list_courses(db, status=CourseStatus.ACTIVE, client_id=person.id)
        assert len(running) == 1, month
        following = running[0]
        assert following.start_date == course.end_date + timedelta(days=1)  # no day lost, none given twice
        assert (following.end_date - following.start_date).days == 29
        assert following.tuition == price and not receipts.debts(db, person.id)
        course = following
    assert len(courses.list_courses(db, client_id=person.id)) == 25
    expected = sum(1_000_000 + 50_000 * n for n in range(25))
    assert payments.total_paid_person(db, person.id) == expected
    now[0] = course.end_date + timedelta(days=1)
    courses.finish_ended_terms(db)
    assert not courses.list_courses(db, status=CourseStatus.ACTIVE, client_id=person.id)
