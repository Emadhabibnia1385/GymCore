"""Automatic messages: on time, once, to whoever is still in that situation, and never at night."""

from datetime import timedelta

import pytest

from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ValidationError
from app.models import (
    ChannelIdentity,
    CourseStatus,
    Notification,
    OrderStatus,
    Platform,
    SiteIntent,
    SiteRegistration,
)
from app.services import classes as classes_service
from app.services import courses, persons, sequences


@pytest.fixture()
def time(monkeypatch):
    """Move the clock: `time(3)` is three days from the start, at noon."""
    real, start = clock.local_now, clock.local_now().replace(hour=12, minute=0)
    monkeypatch.setattr(get_settings(), "app_base_url", "https://gym.example")

    def to(days, hour=12):
        now = start + timedelta(days=days)
        monkeypatch.setattr(clock, "local_now", lambda moment=None: (
            real(moment) if moment else now.replace(hour=hour)))
        monkeypatch.setattr(clock, "today", lambda: now.date())

    to(0)
    return to


@pytest.fixture()
def sara(db):
    person = persons.create(db, name="سارا")
    db.add(ChannelIdentity(person_id=person.id, platform=Platform.BALE, platform_user_id="9"))
    db.commit()
    return person


def _course(db, person, start):
    kind = classes_service.list_class_types(db, only_active=True)[0]
    return courses.create(
        db, client_id=person.id, class_type_id=kind.id, sessions_total=12, tuition=1_000_000,
        start_date=start, weekdays="0", class_times="0@18:00",
    )


def _bodies(db):
    """And let a day pass for «one a day»."""
    rows = db.query(Notification).order_by(Notification.id).all()
    for row in rows:
        row.created_at -= timedelta(days=2)
    db.commit()
    return [row.body for row in rows]


def test_a_new_student_is_welcomed_step_by_step(db, time, sara):
    sequences.switch(db, "WELCOME", True)
    course = _course(db, sara, clock.today())
    assert sequences.run(db) == 1 and sequences.run(db) == 0
    first = _bodies(db)[0]
    assert "سارا" in first and course.class_type.title in first and "{" not in first
    assert "https://gym.example" in first and "حساب کاربری" in first
    time(1)
    assert sequences.run(db) == 0
    time(4)  # the server slept a day; step 3 is still worth sending
    assert sequences.run(db) == 1
    _bodies(db)
    time(20)  # but not eight days late
    assert sequences.run(db) == 0


def test_off_at_night_and_for_whoever_said_no(db, time, sara):
    _course(db, sara, clock.today())
    assert sequences.run(db) == 0
    sequences.switch(db, "WELCOME", True)
    time(0, hour=23)
    assert sequences.run(db) == 0
    time(0)
    sara.no_campaigns = True
    db.commit()
    assert sequences.run(db) == 0


def test_turning_it_on_does_not_write_to_old_customers(db, time, sara):
    _course(db, sara, clock.today() - timedelta(days=3))
    sequences.switch(db, "WELCOME", True)
    assert sequences.run(db) == 0


def test_an_unpaid_order_is_followed_until_it_is_dealt_with(db, time, sara):
    sequences.switch(db, "ORDER", True)
    order = SiteRegistration(
        source_key="p1", intent=SiteIntent.SIGNUP, mode="panel", name="سارا", payload="{}",
        product="آنلاین", amount=1, order_status=OrderStatus.PENDING, person_id=sara.id,
        confirmed=True,
    )
    db.add(order)
    db.commit()
    assert sequences.run(db) == 0
    time(1)
    assert sequences.run(db) == 1
    assert "https://gym.example/payments" in _bodies(db)[0]
    order.order_status = OrderStatus.APPROVED
    db.commit()
    time(4)
    assert sequences.run(db) == 0


def test_a_course_that_ended_until_the_next_one_starts(db, time, sara):
    sequences.switch(db, "ENDED", True)
    course = courses.create_term(
        db, sara.id, clock.today() - timedelta(days=29), clock.today())
    course.status = CourseStatus.FINISHED
    db.commit()
    time(2)
    assert sequences.run(db) == 1
    assert "login?order=true" in _bodies(db)[0]
    _course(db, sara, clock.today())
    time(10)
    assert sequences.run(db) == 0


def test_one_a_day_whatever_is_due(db, time, sara):
    sequences.switch(db, "WELCOME", True)
    sequences.save(db, "ORDER", [(None, 0, "سفارش {نام}")])
    sequences.switch(db, "ORDER", True)
    _course(db, sara, clock.today())
    db.add(SiteRegistration(
        source_key="p1", intent=SiteIntent.SIGNUP, mode="panel", name="سارا", payload="{}",
        order_status=OrderStatus.PENDING, person_id=sara.id, confirmed=True))
    db.commit()
    assert sequences.run(db) == 1


def test_an_edited_step_is_not_sent_again(db, time, sara):
    sequences.switch(db, "WELCOME", True)
    _course(db, sara, clock.today())
    sequences.run(db)
    _bodies(db)
    old = sequences.get(db, "WELCOME").steps[0]
    sequences.save(db, "WELCOME", [(old["id"], 0, "متن تازه"), (None, 5, "پنج")])
    assert sequences.run(db) == 0
    assert sequences.get(db, "WELCOME").active and sequences.get(db, "WELCOME").sent == 1


def test_what_cannot_be_saved(db, time, monkeypatch):
    for steps in ([], [(None, 1, " ")], [(None, 1, "a"), (None, 1, "b")], [(None, 400, "a")]):
        with pytest.raises(ValidationError):
            sequences.save(db, "WELCOME", steps)
    monkeypatch.setattr(get_settings(), "app_base_url", "")
    with pytest.raises(ValidationError):
        sequences.switch(db, "WELCOME", True)
