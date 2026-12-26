"""What the bot could do and the API could not, and mistakes the API used to let through."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from app.api import tools
from app.api.tools import Actor
from app.api.web_student import program_view
from app.core import clock
from app.models import (
    ChannelIdentity,
    Course,
    Food,
    Payment,
    PaymentKind,
    Person,
    PlanAssignment,
    Platform,
    Role,
)
from app.services import classes, contact_links, courses, meal_fit, payments, persons, plans
from app.services.meals import day_sums
from app.services.nutrition import Target


@pytest.fixture()
def coach(db):
    person = Person(name="مربی", role=Role.COACH)
    db.add(person)
    db.commit()
    return Actor(person.id)


@pytest.fixture()
def student(db):
    return persons.create(db, "ورزشکار", phone="09121234567")


@pytest.fixture()
def call(coach):
    def run(name, /, **arguments):
        result = tools.run(name, arguments, coach)
        assert result.ok, result.text
        return json.loads(result.text)

    return run


@pytest.fixture()
def refused(coach):
    def run(name, /, **arguments):
        result = tools.run(name, arguments, coach)
        assert not result.ok, result.text
        return result.text

    return run


def _course(db, student, **more):
    kind = classes.list_class_types(db)[0]
    return courses.create(
        db, client_id=student.id, class_type_id=kind.id, sessions_total=10, tuition=1_000_000,
        start_date=clock.today(), weekdays="0,2,4", **more,
    )


# --- mistakes that got through ---


def test_a_bad_second_phone_leaves_no_half_made_student(db, refused):
    refused("student_create", name="رضا", phone="09121112233", phone2="123")
    assert db.query(Person).filter_by(name="رضا").count() == 0


def test_a_course_is_renewed_once(db, student, call, refused):
    course = _course(db, student)
    call("course_renew", course_id=course.id)
    assert "تمدید شده" in refused("course_renew", course_id=course.id)
    assert db.query(Course).count() == 2


def test_an_impossible_amount_is_refused_in_words(student, refused):
    today = clock.today().isoformat()
    for amount in (10**30, -(10**13)):
        text = refused(
            "payment_record", person_id=student.id, amount=amount, kind="OTHER", paid_at=today
        )
        assert text != tools.T.FAILED
        text = refused("expense_record", amount=amount, category="OTHER", spent_at=today)
        assert text != tools.T.FAILED


def test_a_retried_payment_is_not_money_twice(db, student, call, refused):
    today = clock.today().isoformat()
    paid = {"person_id": student.id, "amount": 500_000, "kind": "OTHER", "paid_at": today}
    spent = {"amount": 90_000, "category": "RENT", "spent_at": today}
    for name, fields in (("payment_record", paid), ("expense_record", spent)):
        call(name, **fields)
        assert "again" in refused(name, **fields)
        call(name, **fields | {"amount": fields["amount"] + 1})
        call(name, **fields, again=True)
    assert db.query(Payment).count() == 3


def test_a_contact_link_never_becomes_a_script(db, refused):
    link = contact_links.list_all(db)[0]
    refused("contact_update", link_id=link.id, url="javascript:alert(1)")


def test_a_program_carries_the_coachs_day_not_the_servers(db, student):
    kind = plans.create_type(db, "نوع")
    made = PlanAssignment(
        person_id=student.id, plan_type_id=kind.id, created_at=datetime(2026, 3, 1, 21, tzinfo=UTC)
    )
    db.add(made)
    db.commit()
    assert program_view(made).iso == "2026-03-02"  # 00:30 in Tehran


# --- new operations ---


def test_a_message_needs_an_account_to_reach(db, student, call, refused, monkeypatch):
    from app.services import notifications

    sent = []
    monkeypatch.setattr(notifications, "_dispatch", lambda targets, text: sent.append(text))
    refused("student_message", person_id=student.id, text="سلام")
    db.add(ChannelIdentity(
        person_id=student.id, platform=Platform.TELEGRAM, platform_user_id="900"
    ))
    db.commit()
    refused("student_message", person_id=student.id, text="   ")
    call("student_message", person_id=student.id, text="سلام")
    assert len(sent) == 1 and sent[0].endswith("سلام")


def test_a_written_program_is_sent_and_taken_back(db, student, call, refused):
    kind = plans.create_type(db, "گرم کردن")
    made = call("program_text", person_id=student.id, plan_type_id=kind.id, text="۱۰ دور")
    assert [p.coach_note for p in plans.list_assignments(db, student.id, only_active=True)] == [
        "۱۰ دور"
    ]
    refused("program_resend", assignment_id=made["id"])  # no bot account
    call("program_remove", assignment_id=made["id"])
    db.expire_all()
    assert plans.list_assignments(db, student.id, only_active=True) == []
    assert db.query(PlanAssignment).count() == 1


def test_payments_are_listed_by_person_and_date(db, student, call):
    other = persons.create(db, "دیگری")
    today = clock.today()
    for person, days in ((student, 0), (student, 40), (other, 0)):
        payments.record(
            db, person.id, 500_000, PaymentKind.OTHER, today - timedelta(days=days), notify=False
        )
    assert len(call("payments_list")) == 3
    assert len(call("payments_list", person_id=student.id)) == 2
    recent = call("payments_list", start=(today - timedelta(days=5)).isoformat())
    assert {row["student"] for row in recent} == {"ورزشکار", "دیگری"}
    assert db.query(Payment).count() == 3


def test_open_followups_include_the_coming_ones(student, call):
    later = (clock.today() + timedelta(days=9)).isoformat()
    call("followup_add", person_id=student.id, due_on=later, note="تماس")
    assert call("followups_due") == []
    assert [row["due_iso"] for row in call("followups_list")] == [later]
    assert call("followups_list", person_id=student.id + 1) == []


def test_the_calendar_reads_both(call, refused):
    assert call("calendar", date="1405/10/05")["iso"] == "2026-12-26"
    there = call("calendar", date="2026-12-26")
    assert there["jalali"] == "1405/10/05" and there["weekday"] == 0
    assert call("calendar")["today"] is True
    refused("calendar", date="1405/13/01")
    refused("calendar", date="tomorrow")


def test_banks_are_searched(db, call):
    db.query(Food).delete()
    for name in ("برنج", "برنج قهوه‌ای پخته", "مرغ"):
        db.add(Food(name=name, units=[], kcal=100))
    db.commit()
    assert [f["name"] for f in call("foods_list", q="برنج")] == ["برنج", "برنج قهوه‌ای پخته"]
    assert [f["name"] for f in call("foods_list", q="قهوه ای")] == ["برنج قهوه‌ای پخته"]
    assert len(call("foods_list", limit=1)) == 1
    call("exercise_create", name="پرس سینه", muscles=["CHEST"], equipment=["BARBELL"])
    call("exercise_create", name="پرس پا", muscles=["QUADS"], equipment=["MACHINE"])
    assert [e["name"] for e in call("exercises_list", q="پرس", muscle="chest")] == ["پرس سینه"]
    assert [e["name"] for e in call("exercises_list", equipment="MACHINE")] == ["پرس پا"]


# --- a week of food, written by an agent ---

FOODS = {
    "مرغ": ([], (165, 31, 0, 3.6)),
    "برنج": ([{"name": "قاشق", "grams": 15}], (130, 2.7, 28, 0.3)),
    "روغن زیتون": ([{"name": "قاشق", "grams": 13}], (884, 0, 0, 100)),
}


@pytest.fixture()
def bank(db):
    db.query(Food).delete()
    made = {}
    for name, (units, figures) in FOODS.items():
        macros = dict(zip(("kcal", "protein", "carbs", "fat"), figures, strict=True))
        made[name] = Food(name=name, units=units, **macros)
        db.add(made[name])
    db.commit()
    return {name: food.id for name, food in made.items()}


def _week(*items):
    return {
        "meals": [{"title": "ناهار"}], "days": [{"meals": [list(items)]} for _ in range(7)],
    }


def _plan(call, student):
    day = {"activity": 1.4, "change": 0, "protein": 1.8, "fat": 25}
    return call(
        "nutrition_save", person_id=student.id, gender="MALE", age=30, height_cm=178, weight=80,
        training=day,
    )["id"]


def test_a_week_is_written_from_the_bank_and_brought_to_target(student, call, bank):
    plan = _plan(call, student)
    saved = call("nutrition_week", plan_id=plan, week=_week(
        {"food_id": bank["مرغ"], "amount": 200}, {"food_id": bank["برنج"], "amount": 15},
        {"food_id": bank["روغن زیتون"]}, {"name": "سبزی خوردن"},
    ))
    chicken, rice, oil, words = saved["week"]["days"][0]["meals"][0]
    assert (chicken["name"], chicken["unit"], chicken["unit_grams"]) == ("مرغ", "گرم", 1)
    assert (rice["amount"], rice["unit"], rice["kcal"]) == (15, "قاشق", 130)
    assert (oil["amount"], oil["unit_grams"]) == (1, 13)
    assert words["kcal"] is None and "food_id" not in rice
    assert saved["sums"][0]["off"]
    fitted = call("nutrition_week_fit", plan_id=plan)
    assert all(day["off"] == {} for day in fitted["sums"])
    assert fitted["week"]["days"][0]["meals"][0][3] == words


def test_a_line_that_names_nothing_or_a_wrong_unit_is_refused(student, call, refused, bank):
    plan = _plan(call, student)
    refused("nutrition_week", plan_id=plan, week=_week({"amount": 2}))
    refused("nutrition_week", plan_id=plan, week=_week({"food_id": 99999}))
    text = refused(
        "nutrition_week", plan_id=plan, week=_week({"food_id": bank["برنج"], "unit": "سطل"})
    )
    assert "قاشق" in text
    refused("nutrition_week_fit", plan_id=plan)  # nothing is written yet


def test_fitting_matches_the_panel(db):
    """The day and the targets of web/src/features/nutrition/scale.test.ts."""
    def food(name, amount, unit, grams, figures):
        return {"name": name, "amount": amount, "unit": unit, "unit_grams": grams,
                **dict(zip(("kcal", "protein", "carbs", "fat"), figures, strict=True))}

    day = {"rest": False, "meals": [
        [food("نان", 2, "کف دست", 30, (260, 8, 52, 1.5)),
         food("تخم مرغ", 2, "عدد", 50, (155, 13, 1.1, 11)),
         food("چای", 1, "لیوان", 200, (None,) * 4)],
        [food("بادام", 10, "گرم", 1, (579, 21, 22, 50))],
        [food("مرغ", 150, "گرم", 1, (165, 31, 0, 3.6)),
         food("برنج", 10, "قاشق", 15, (130, 2.7, 28, 0.3)),
         food("روغن زیتون", 1, "قاشق", 13, (884, 0, 0, 100))],
        [food("موز", 1, "عدد", 118, (89, 1.1, 23, 0.3))],
        [food("ماست", 200, "گرم", 1, (61, 3.5, 4.7, 3.3))],
    ]}
    before = json.dumps(day)
    for aim in ((1500, 110, 160, 47), (1900, 130, 220, 56), (2400, 180, 260, 71)):
        target = Target(0, *aim)
        fitted = meal_fit.fit_day(day, target)
        assert meal_fit.off_target(fitted, target) == {}
        assert abs(day_sums(fitted)["kcal"] - target.calories) < target.calories * 0.03
        for item in (item for meal in fitted["meals"] for item in meal):
            assert item["amount"] % (5 if item["unit_grams"] == 1 else 0.5) == 0
        assert fitted["meals"][0][2] == day["meals"][0][2]
    assert json.dumps(day) == before
