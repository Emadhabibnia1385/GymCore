"""A remote student's course: days instead of sessions, with fees and payments as usual."""
# ruff: noqa: E501

import re
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.bots.common import client_flow, formatting, grid
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ValidationError
from app.models import CourseStatus, Platform, StudentType
from app.services import auth as auth_service
from app.services import classes, courses, crm, reports, roster, schedule, web_auth
from app.services import identities as identities_service
from app.services import persons as persons_service


@pytest.fixture()
def coach(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    person = identities_service.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    auth_service.sync_owner_role(db, Platform.TELEGRAM, "111", person)
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, "111"))
    return api


@pytest.fixture()
def remote(db):
    return persons_service.create(db, name="نگار", student_type=StudentType.ONLINE)


def _day(offset):
    return clock.today() + timedelta(days=offset)


def test_a_term_and_its_first_payment_in_one_step(db, coach, remote):
    body = {"client_id": remote.id, "start_date": _day(0).isoformat(), "end_date": _day(30).isoformat(), "tuition": 3_000_000, "paid": 1_000_000}
    made = coach.post("/api/admin/courses/term", json=body)
    assert made.status_code == 200
    course = coach.get(f"/api/admin/courses/{made.json()['id']}").json()
    assert course["term"] and course["days_left"] == 30 and course["slots"] == []
    assert (course["paid"], course["outstanding"]) == (1_000_000, 2_000_000)
    row = next(r for r in coach.get("/api/admin/students").json()["rows"] if r["id"] == remote.id)
    assert (row["state"], row["days_left"], row["owing"]) == ("online", 30, 2_000_000)
    assert not classes.remote_type(db).active  # nobody is offered it as a class


def test_a_bad_term_leaves_nothing_behind(db, coach, remote):
    body = {"client_id": remote.id, "start_date": _day(0).isoformat(), "end_date": _day(0).isoformat(), "paid": 5}
    assert coach.post("/api/admin/courses/term", json=body).status_code == 422
    assert courses.list_courses(db, client_id=remote.id) == []


def test_a_term_stays_out_of_everything_about_sessions(db, coach, remote):
    course = courses.create_term(db, remote.id, _day(-3), _day(27))
    assert schedule.build(db, course) == []
    assert all(entry.course.id != course.id for day in schedule.weekly_timetable(db).values() for entry in day)
    assert roster.sessions_on(db, _day(0)) == []
    assert reports.build(db)["kpis"]["ending_soon"] == 0
    assert coach.get("/api/admin/attendance/sheet").json()["columns"] == []
    for text in (formatting.format_course_detail(db, course), grid.course_button_label(db, course)):
        # Not a plain search for "0/0": a date such as 1405/10/01 holds it too.
        assert not re.search(r"(?<!\d)0/0(?!\d)", text) and "جلس" not in text
    assert client_flow._whats_left(db, course)[1] is True


def test_it_ends_by_itself_and_then_asks_for_a_renewal(db, remote):
    course = courses.create_term(db, remote.id, _day(-30), _day(0))
    assert courses.finish_ended_terms(db) == 0  # the last day still counts
    course.end_date = _day(-1)
    db.commit()
    assert courses.finish_ended_terms(db) == 1
    db.refresh(course)
    assert course.status == CourseStatus.FINISHED
    assert crm.renewal_candidate(db, remote.id).ended_on == _day(-1)
    with pytest.raises(ValidationError):
        courses.set_status(db, course.id, CourseStatus.ACTIVE)
    assert courses.set_end_date(db, course.id, _day(5)).status == CourseStatus.ACTIVE


def test_renewing_early_loses_no_day(db, coach, remote):
    course = courses.create_term(db, remote.id, _day(-20), _day(10), tuition=2_000_000)
    new = courses.get(db, coach.post(f"/api/admin/courses/{course.id}/renew").json()["id"])
    assert (new.start_date, new.end_date, new.tuition) == (_day(11), _day(41), 2_000_000)
    late = courses.create_term(db, remote.id, _day(-60), _day(-30))
    courses.finish_ended_terms(db)
    again = courses.renew(db, late.id, sessions_total=0)
    assert (again.start_date, again.end_date) == (_day(0), _day(30))
