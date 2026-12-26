"""Renewals, averages, debts by age, the forecast, price advice, and why students leave."""
# ruff: noqa: E501

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.copy import exit_texts as X
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError
from app.models import (
    AttendanceStatus,
    CourseExit,
    CourseStatus,
    ExitKind,
    ExitReason,
    ExpenseCategory,
    PaymentKind,
    Platform,
    StudentType,
)
from app.services import (
    attendance,
    classes,
    courses,
    crm,
    exits,
    finance,
    notifications,
    payments,
    persons,
    pricing,
    web_auth,
)
from app.services import auth as auth_service
from app.services import finance_insights as insights
from app.services import identities as identities_service
from tests.fakes import (
    button_texts,
    callback_update,
    last_markup,
    last_text,
    make_dispatcher,
    register,
)

TODAY = clock.today


def _day(offset):
    return TODAY() + timedelta(days=offset)


def _student(db, n, online=False):
    return persons.create(
        db, name=f"ورزشکار {n}", phone=f"0912{n:07d}",
        student_type=StudentType.ONLINE if online else StudentType.IN_PERSON,
    )


def _term(db, person, start, days=30, tuition=1_000_000, done=False):
    course = courses.create_term(db, person.id, _day(start), _day(start + days), tuition)
    if done:
        courses.set_status(db, course.id, CourseStatus.FINISHED)
    return course


def _sessions(db, person, start, total=4, held=0, tuition=2_000_000, title=None):
    kind = classes.list_class_types(db)[0]
    course = courses.create(
        db, person.id, kind.id, total, tuition=tuition, gym_fee=500_000, start_date=_day(start),
        weekdays="0,1,2,3,4,5,6",
    )
    for n in range(held):
        attendance.record(db, course.id, _day(start + n), AttendanceStatus.PRESENT, notify=False)
    return courses.finish_if_exhausted(db, course.id)


@pytest.fixture()
def coach(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    person = identities_service.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    auth_service.sync_owner_role(db, Platform.TELEGRAM, "111", person)
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, "111"))
    return api


def _signed_in(db, person):
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, "9001"))
    return api


# --- renewals ---


def test_a_renewal_is_the_next_period_and_a_fresh_end_is_not_a_loss(db):
    renewed, gone, fresh = (_student(db, n, online=True) for n in (1, 2, 3))
    first = _term(db, renewed, -80, done=True)
    _term(db, renewed, -49)
    lost = _term(db, gone, -80, done=True)
    recent = _term(db, fresh, -35, done=True)  # ended five days ago
    found = insights.book(db)
    said = {row.course.id: row.renewed for row in found.ended}
    assert said == {first.id: True, lost.id: False, recent.id: None}
    rate = insights.rate(found.ended)
    assert (rate.renewed, rate.lost) == (1, 1)
    assert rate.rate is None  # two courses say nothing about a rate


def test_a_second_class_taken_beside_it_is_not_a_renewal(db):
    person = _student(db, 1)
    course = _sessions(db, person, -60, total=30, held=30)
    _term(db, person, -55, days=60)  # another class, running all along
    row = next(r for r in insights.book(db).ended if r.course.id == course.id)
    assert row.renewed is False


# --- averages, debts, forecast ---


def test_averages_use_full_months_only_and_say_nothing_without_money(db):
    assert insights.base(db, insights.book(db)) is None
    person = _student(db, 1)
    now = finance.current_month()
    for back in (1, 2):
        first, _ = finance.jalali_month_bounds(*finance.shift_month(*now, -back))
        payments.record(db, person.id, 3_000_000, PaymentKind.TUITION, first, notify=False)
        finance.record_expense(db, 1_200_000, ExpenseCategory.RENT, first)
    payments.record(db, person.id, 90_000_000, PaymentKind.TUITION, TODAY(), notify=False)
    base = insights.base(db, insights.book(db))
    assert (base.months, base.income, base.expenses, base.net) == (2, 3_000_000, 1_200_000, 1_800_000)
    assert base.per_student == 3_000_000
    assert base.break_even == 1


def test_debts_by_age_add_up_to_what_is_owed(db):
    for n, start in enumerate((-5, -45, -100), 1):
        _term(db, _student(db, n, online=True), start, days=120, tuition=1_000_000 * n)
    ages = insights.debt_ages(db, TODAY())
    assert [(a.key, a.count, a.amount) for a in ages] == [
        ("new", 1, 1_000_000), ("late", 1, 2_000_000), ("old", 1, 3_000_000)]
    assert sum(a.amount for a in ages) == sum(v for _, v in payments.outstanding_courses(db))


def test_the_forecast_takes_the_agreed_next_price_of_what_ends_in_thirty_days(db):
    soon = _term(db, _student(db, 1, online=True), -20, tuition=1_000_000)
    courses.set_next_fees(db, soon.id, 1_300_000)
    _term(db, _student(db, 2, online=True), -5, days=90)
    found = insights.book(db)
    ahead = insights.forecast(db, found, insights.Rate(3, 1))
    assert (ahead.courses, ahead.full, ahead.expected) == (1, 1_300_000, None)
    assert insights.forecast(db, found, insights.Rate(6, 4)).expected == 780_000


# --- price advice ---


def _history(db, renewed, lost, tuition=1_000_000):
    """Remote courses that ended two months ago, and those that went on."""
    n = 100
    for go_on in [True] * renewed + [False] * lost:
        n += 1
        person = _student(db, n, online=True)
        _term(db, person, -90, tuition=tuition, done=True)
        if go_on:
            _term(db, person, -59, days=120, tuition=tuition)


def _advice(db):
    found = insights.book(db)
    return pricing.advise(db, found, insights.base(db, found))


def test_too_few_prices_give_no_advice(db):
    _term(db, _student(db, 1, online=True), -5)
    [row] = _advice(db)
    assert (row.verdict, row.suggested) == ("FEW_DATA", None)


def test_students_who_go_on_make_room_for_a_raise(db):
    _history(db, renewed=8, lost=2)
    [row] = _advice(db)
    assert (row.ended.renewed, row.ended.lost, row.verdict) == (8, 2, "RAISE")
    assert row.suggested > row.price and row.percent <= 25
    assert any("80 درصد" in line for line in row.why)


def test_few_renewals_or_leaving_for_the_price_hold_it(db):
    _history(db, renewed=2, lost=8)
    assert _advice(db)[0].verdict == "HOLD"


def test_price_as_the_reason_holds_a_price_that_would_have_gone_up(db):
    _history(db, renewed=8, lost=3)
    found = insights.book(db)
    for row in [r for r in found.ended if r.renewed is False]:
        exits.record_by_coach(db, row.course.id, ExitReason.PRICE)
    [row] = _advice(db)
    assert row.ended.rate > 0.7 and row.verdict == "HOLD"


def test_applying_a_price_keeps_running_fees_and_agreed_prices(db):
    a, b, c = (_term(db, _student(db, n, online=True), -5, tuition=1_000_000) for n in (1, 2, 3))
    double = _term(db, _student(db, 4, online=True), -5, days=60, tuition=2_000_000)
    dear = _term(db, _student(db, 5, online=True), -5, tuition=9_000_000)
    courses.set_next_fees(db, b.id, 1_100_000)
    assert pricing.apply(db, a.class_type_id, 1_200_000) == 3
    db.expire_all()
    assert (a.tuition, a.next_tuition, b.next_tuition) == (1_000_000, 1_200_000, 1_100_000)
    assert double.next_tuition == 2_400_000 and c.next_tuition == 1_200_000
    assert dear.next_tuition is None  # never lowered


def test_the_goal_says_how_far_and_which_way(db):
    person = _student(db, 1)
    first, _ = finance.jalali_month_bounds(*finance.shift_month(*finance.current_month(), -1))
    payments.record(db, person.id, 10_000_000, PaymentKind.TUITION, first, notify=False)
    finance.record_expense(db, 4_000_000, ExpenseCategory.RENT, first)
    pricing.save_settings(db, 8_000_000, None)
    plan = pricing.goal(db, insights.base(db, insights.book(db)))
    assert (plan.gap, plan.price_percent, plan.students) == (2_000_000, 20, 1)
    pricing.save_settings(db, 0, None)
    assert pricing.goal(db, insights.base(db, insights.book(db))) is None


# --- why they leave ---


def test_asking_to_cancel_reaches_the_coach_and_closes_nothing(db, monkeypatch):
    told = []
    monkeypatch.setattr(notifications, "notify_owner", told.append)
    person = _student(db, 1)
    course = _sessions(db, person, -3, held=1)
    row = exits.answer(db, person, course.id, ExitReason.PRICE, "کمی گران است")
    assert row.kind == ExitKind.CANCEL and course.status == CourseStatus.ACTIVE
    assert len(told) == 1 and "کمی گران است" in told[0]
    assert len(crm.list_due(db)) == 1 and payments.list_payments(db) == []
    with pytest.raises(ConflictError):
        exits.answer(db, person, course.id, ExitReason.TIME)

    exits.mark_stayed(db, row.id)
    assert exits.open_requests(db) == [] and crm.list_due(db) == []
    found = exits.summary(db)
    assert (found.total, found.stayed) == (0, 1)
    assert exits.question(db, course) == ExitKind.CANCEL  # they may ask again


def test_nobody_answers_for_someone_else(db):
    mine, other = _student(db, 1), _student(db, 2)
    course = _sessions(db, other, 0)
    with pytest.raises(NotFoundError):
        exits.answer(db, mine, course.id, ExitReason.PRICE)


def test_the_question_waits_a_week_and_ends_with_a_new_course(db):
    person = _student(db, 1, online=True)
    course = _term(db, person, -33, done=True)
    assert exits.to_ask(db, person.id) is None  # three days ago
    course.end_date = _day(-10)
    db.commit()
    assert exits.to_ask(db, person.id).id == course.id
    _term(db, person, 0)
    assert exits.to_ask(db, person.id) is None


def test_the_students_word_counts_before_the_coachs(db):
    person = _student(db, 1, online=True)
    course = _term(db, person, -50, done=True)
    exits.answer(db, person, course.id, ExitReason.TIME)
    exits.record_by_coach(db, course.id, ExitReason.PRICE)
    assert [(r.reason, r.count) for r in exits.summary(db).reasons] == [(ExitReason.TIME, 1)]


def test_someone_who_came_back_did_not_leave(db):
    person = _student(db, 1, online=True)
    course = _term(db, person, -50, done=True)
    exits.record_by_coach(db, course.id, ExitReason.TIME)
    assert exits.summary(db).total == 1
    _term(db, person, 0)
    assert exits.summary(db).total == 0


def test_settlement_counts_held_sessions_only(db):
    person = _student(db, 1)
    course = _sessions(db, person, -3, total=4, held=1, tuition=1_500_000)  # 500k a session
    payments.record(db, person.id, 2_000_000, PaymentKind.TUITION, TODAY(), course_id=course.id, notify=False)
    money = exits.settlement(db, course)
    assert (money.used, money.refund, money.owed) == (500_000, 1_500_000, 0)


def test_deleting_keeps_no_orphan_answers(db):
    person = _student(db, 1)
    course = _sessions(db, person, 0)
    row = exits.record_by_coach(db, course.id, ExitReason.OTHER)
    courses.delete(db, course.id)
    db.refresh(row)
    assert row.course_id is None
    persons.delete(db, person.id)
    assert db.query(CourseExit).count() == 0


# --- the web ---


def test_the_pages_answer_with_no_data_at_all(coach):
    body = coach.get("/api/admin/finance/insights").json()
    assert body["base"] is None and body["renewal"]["rate"] is None and len(body["months"]) == 12
    assert coach.get("/api/admin/finance/pricing").json()["classes"] == []
    assert coach.get("/api/admin/exits").json()["total"] == 0


def test_the_whole_way_on_the_web(db, coach):
    person = _student(db, 1)
    course = _sessions(db, person, -3, held=1)
    mine = _signed_in(db, person)
    assert mine.get("/api/me/exits/question").json()["kind"] is None
    asked = mine.get(f"/api/me/exits/question?course_id={course.id}").json()
    assert asked["kind"] == "CANCEL" and len(asked["reasons"]) == len(ExitReason)
    assert mine.post("/api/me/exits", json={"course_id": course.id, "reason": "PRICE"}).status_code == 200
    [row] = coach.get("/api/admin/exits").json()["requests"]
    assert (row["student"], row["used"]) == (person.name, 625_000)
    actions = coach.get("/api/admin/finance/insights").json()["actions"]
    assert actions[0]["key"] == "cancels"
    assert coach.post(f"/api/admin/exits/{row['id']}/stayed").status_code == 200
    assert coach.put("/api/admin/finance/pricing/settings", json={"goal": 5, "inflation": 40}).status_code == 200
    assert coach.get("/api/admin/finance/pricing").json()["inflation"] == 40


def test_a_student_sees_none_of_the_coachs_analysis(db):
    api = _signed_in(db, _student(db, 1))
    for path in ("/api/admin/finance/insights", "/api/admin/finance/pricing", "/api/admin/exits"):
        assert api.get(path).status_code == 403


# --- the bots ---


@pytest.mark.parametrize("platform", [Platform.TELEGRAM, Platform.BALE])
def test_a_student_asks_to_stop_from_the_bot(db, platform):
    disp, client = make_dispatcher(platform)
    register(disp, 500, 700)
    db.expire_all()
    person = identities_service.find_person(db, platform, "700")
    course = _sessions(db, person, 0)
    disp.handle_update(callback_update(3, 500, 700, f"crs:{course.id}"))
    assert X.BTN_CANCEL in button_texts(last_markup(client))
    disp.handle_update(callback_update(4, 500, 700, f"why:{course.id}"))
    assert X.REASONS["PRICE"] in button_texts(last_markup(client))
    disp.handle_update(callback_update(5, 500, 700, f"why:{course.id}:PRICE"))
    assert last_text(client) == X.THANKS_CANCEL
    disp.handle_update(callback_update(6, 500, 700, f"why:{course.id}:TIME"))  # an old button
    db.expire_all()
    assert [r.reason for r in exits.open_requests(db)] == [ExitReason.PRICE]


def test_a_tampered_button_reaches_no_one_elses_course(db):
    disp, client = make_dispatcher()
    register(disp, 500, 700)
    course = _sessions(db, _student(db, 5), 0)
    for data in (f"why:{course.id}:PRICE", "why:x:PRICE", "why:999", "why"):
        disp.handle_update(callback_update(3, 500, 700, data))
    assert db.query(CourseExit).count() == 0


def test_the_coach_is_asked_why_only_when_something_was_left(db):
    disp, client = make_dispatcher()
    course = _sessions(db, _student(db, 5), 0)
    disp.handle_update(callback_update(1, 9, 111, f"a:courses:status:{course.id}:FINISHED"))
    assert last_text(client) == X.ASK_COACH
    disp.handle_update(callback_update(2, 9, 111, f"a:courses:why:{course.id}:HEALTH"))
    assert X.SAVED_COACH in last_text(client)
    db.expire_all()
    assert exits.summary(db).reasons[0].reason == ExitReason.HEALTH
    ended = _term(db, _student(db, 6, online=True), -30)
    disp.handle_update(callback_update(3, 9, 111, f"a:courses:status:{ended.id}:FINISHED"))
    assert last_text(client) != X.ASK_COACH


def test_remote_courses_carry_their_part_of_the_costs(db):
    base = insights.Base(months=1, income=0, expenses=1_000_000, payers=1, sessions=10)
    assert base.cost_per_session(1) == 100_000 and base.cost_per_session(0.5) == 50_000
    _sessions(db, _student(db, 1), 0, tuition=3_000_000)
    _term(db, _student(db, 2, online=True), 0, tuition=1_000_000)
    assert pricing._class_share(insights.book(db)) == 0.75


def test_no_renewal_rate_is_not_called_a_reason_to_hold(db):
    for n in range(3):
        _term(db, _student(db, n + 1, online=True), -5)
    assert _advice(db)[0].verdict == "FEW_DATA"


def test_a_year_of_renewals_every_period_counted_once(db):
    """Two students, monthly remote courses for a year; one stops after the ninth."""
    for n, periods in ((1, 12), (2, 9)):
        person = _student(db, n, online=True)
        for k in range(periods):
            start = -365 + 30 * k
            course = _term(db, person, start, days=29, tuition=1_000_000)
            payments.record(db, person.id, 1_000_000, PaymentKind.TUITION, _day(start), course_id=course.id, notify=False)
    courses.finish_ended_terms(db)
    found = insights.book(db)
    whole = insights.rate(found.ended)
    assert (whole.renewed, whole.lost) == (11 + 8, 1)
    lines = insights.months(db, found)
    assert sum(m.received for m in lines) == sum(m.billed for m in lines) <= 21_000_000
    assert payments.outstanding_courses(db) == []


def test_a_month_still_running_is_compared_with_as_many_days(db, coach):
    person = _student(db, 1)
    jy, jm = finance.current_month()
    first, _ = finance.jalali_month_bounds(jy, jm)
    before, before_last = finance.jalali_month_bounds(*finance.shift_month(jy, jm, -1))
    gone = (TODAY() - first).days
    payments.record(db, person.id, 1_000_000, PaymentKind.TUITION, before, notify=False)
    inside = before + timedelta(days=gone + 1) > before_last
    payments.record(db, person.id, 5_000_000, PaymentKind.TUITION, min(before + timedelta(days=gone + 1), before_last), notify=False)
    body = coach.get("/api/admin/finance/period").json()
    assert body["previous"]["income"] == (6_000_000 if inside and gone >= (before_last - before).days else 1_000_000)
