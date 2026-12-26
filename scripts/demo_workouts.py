"""Invented programs, records, measurements and remote terms for the demo databases
(never a real one)."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.models import (
    Gender,
    PaymentKind,
    Person,
    StudentType,
    WorkoutCheck,
    WorkoutSection,
)
from app.services import body, courses, exercises, foods, nutrition, payments, records, workouts

EXERCISES = [
    "Elliptical", "Incline Bench Cable Row", "Neutral Grip Lat Pulldown",
    "Bent-over Two-arm Dumbbell Row", "Cable Rear Delt Row", "Dumbbell Hammer Curl",
    "Cable Lying Pullover Extension", "Decline Bench Reverse Hyperextension",
    "Barbell Bench Press", "Barbell Back Squat", "Romanian Deadlift", "Plank",
]

# unit, grams in one unit, then kcal, protein, carbs and fat per 100 grams.
FOODS = {
    "تخم‌مرغ آب‌پز": ("عدد", 50, 155, 13, 1.1, 11), "نان سنگک": ("کف دست", 30, 258, 8.7, 55, 1.4),
    "پنیر سفید": ("قوطی کبریت", 30, 265, 14, 4, 21), "گردو": ("عدد", 5, 654, 15, 14, 65),
    "شیر کم‌چرب": ("لیوان", 240, 46, 3.4, 4.8, 1.5), "جو دوسر": ("قاشق غذاخوری", 10, 380, 13, 67, 7),
    "موز": ("عدد", 120, 89, 1.1, 23, 0.3), "سیب": ("عدد", 160, 52, 0.3, 14, 0.2),
    "بادام": ("عدد", 1.2, 579, 21, 22, 50), "خرما": ("عدد", 10, 282, 2.5, 75, 0.4),
    "برنج پخته": ("قاشق غذاخوری", 15, 130, 2.7, 28, 0.3),
    "سینه مرغ گریل": ("گرم", 1, 165, 31, 0, 3.6),
    "ماهی قزل‌آلا": ("گرم", 1, 150, 21, 0, 7),
    "عدسی": ("قاشق غذاخوری", 25, 108, 7.5, 18, 0.8),
    "ماست یونانی": ("قاشق غذاخوری", 25, 97, 9, 4, 5),
    "سالاد فصل": ("لیوان", 60, 23, 1.3, 5, 0.3),
    "روغن زیتون": ("قاشق چای‌خوری", 5, 884, 0, 0, 100),
    "سیب‌زمینی آب‌پز": ("عدد", 120, 87, 1.9, 20, 0.1),
    "عسل": ("قاشق چای‌خوری", 7, 304, 0.3, 82, 0),
}
MEALS = (
    ("صبحانه", "تا قبل از ساعت 9"), ("میان‌وعده", "تا قبل از ساعت 12"),
    ("ناهار", "تا قبل از ساعت 14"), ("میان‌وعده", "ساعت 16 تا 18"), ("شام", "تا قبل از ساعت 21"),
)
WEEK = (
    ("تخم‌مرغ آب‌پز 2 + نان سنگک 2 + سالاد فصل 1", "سیب 1 + بادام 12",
     "برنج پخته 12 + سینه مرغ گریل 120 + سالاد فصل 1 + روغن زیتون 1", "ماست یونانی 6 + موز 1",
     "ماهی قزل‌آلا 130 + سیب‌زمینی آب‌پز 1 + سالاد فصل 1"),
    ("شیر کم‌چرب 1 + جو دوسر 4 + عسل 1", "موز 1 + گردو 2",
     "عدسی 10 + نان سنگک 1 + سالاد فصل 1", "سیب 1 + بادام 10",
     "سینه مرغ گریل 120 + سیب‌زمینی آب‌پز 1 + روغن زیتون 1"),
    ("پنیر سفید 1 + گردو 3 + نان سنگک 2", "خرما 3 + شیر کم‌چرب 1",
     "برنج پخته 10 + ماهی قزل‌آلا 140 + سالاد فصل 1", "ماست یونانی 5 + جو دوسر 2",
     "تخم‌مرغ آب‌پز 2 + نان سنگک 2 + سالاد فصل 1 + روغن زیتون 1"),
    ("شیر کم‌چرب 1 + جو دوسر 4 + موز 1", "سیب 1 + بادام 10",
     "سینه مرغ گریل 130 + سیب‌زمینی آب‌پز 2 + سالاد فصل 1", "خرما 2 + گردو 2",
     "عدسی 10 + نان سنگک 1"),
    ("تخم‌مرغ آب‌پز 2 + نان سنگک 2 + سالاد فصل 1", "موز 1 + ماست یونانی 4",
     "برنج پخته 12 + سینه مرغ گریل 130 + سالاد فصل 1", "سیب 1 + بادام 12",
     "ماهی قزل‌آلا 130 + سالاد فصل 2 + روغن زیتون 1 + نان سنگک 1"),
    ("پنیر سفید 1 + گردو 2 + نان سنگک 2 + عسل 1", "شیر کم‌چرب 1 + خرما 2",
     "عدسی 8 + ماست یونانی 3 + سالاد فصل 1", "موز 1",
     "سینه مرغ گریل 120 + سالاد فصل 2 + روغن زیتون 1"),
    ("تخم‌مرغ آب‌پز 2 + نان سنگک 1 + پنیر سفید 1", "سیب 1 + جو دوسر 2", "وعدهٔ آزاد",
     "ماست یونانی 5 + عسل 1", "عدسی 10 + سالاد فصل 1"),
)
NOTES = """نان‌ها می‌توانند جای هم بیایند: سنگک، سبوس‌دار، جو.
نوشیدنی حین تمرین: یک لیتر آب + یک قاشق چای‌خوری عسل + آب نصف لیمو.
ریزه‌خوری بین وعده‌ها نداشته باش؛ اگر گرسنه شدی، سالاد بخور."""


def _meal(text: str) -> list[dict]:
    items = []
    for part in text.split(" + "):
        name, _, amount = part.rpartition(" ")
        if name not in FOODS:
            items.append({"name": part})
            continue
        unit, grams, *figures = FOODS[name]
        items.append({"name": name, "amount": float(amount), "unit": unit, "unit_grams": grams,
                      **dict(zip(foods.FIGURES, figures, strict=True))})
    return items


def _line(sets: str, reps: str, intensity: str | None = None) -> dict[str, str | None]:
    return {
        "intensity": intensity, "sets": sets, "reps": reps, "weight": None,
        "tempo": "2020", "rest": "1 min",
    }


def fill(db: Session, person_id: int, other_id: int) -> None:
    ids = {name: exercises.create(db, name).id for name in EXERCISES}
    today = clock.today()

    def item(section: str, name: str, *sets, **extra) -> workouts.ItemDraft:
        return workouts.ItemDraft(
            section=WorkoutSection[section], exercise_id=ids[name], sets=list(sets), **extra
        )

    built = workouts.create(db, person_id, "برنامهٔ پشت و بازو", today - timedelta(days=9))
    built = workouts.save(
        db, built.id, built.title, built.program_date, "2 min",
        "بین ست‌ها آب بنوش و تکنیک را فدای وزنه نکن.",
        [
            item("WARMUP", "Elliptical", amount="3", speed="Level 5"),
            item(
                "MAIN", "Incline Bench Cable Row",
                _line("2", "15", "70%"), _line("2", "10", "80%"),
            ),
            item("MAIN", "Neutral Grip Lat Pulldown", _line("4", "10", "80%")),
            item("MAIN", "Bent-over Two-arm Dumbbell Row", _line("3", "20", "70%")),
            item(
                "MAIN", "Dumbbell Hammer Curl", _line("3", "12-15", "75%"),
                pair_id=ids["Cable Lying Pullover Extension"], note="بدون استراحت بین دو حرکت.",
            ),
            item("CORE", "Decline Bench Reverse Hyperextension", _line("3", "30s")),
            workouts.ItemDraft(
                section=WorkoutSection.CARDIO, name="تردمیل", amount="15", speed="6 km",
            ),
        ],
    )
    workouts.send(db, built.id)
    for back, done in ((0, 3), (2, 7), (4, 6), (7, 7)):
        for row in built.items[:done]:
            db.add(WorkoutCheck(item_id=row.id, day=today - timedelta(days=back)))
    db.commit()
    draft = workouts.create(db, other_id, "برنامهٔ پا و شکم")
    workouts.save(db, draft.id, draft.title, draft.program_date, "2 min", None, [
        item("MAIN", "Barbell Back Squat", _line("4", "8", "80%")),
        item("CORE", "Plank", _line("3", "45s")),
    ])

    body.save_profile(
        db, person_id, Gender.FEMALE, today - timedelta(days=28 * 365), 167,
        goal="کاهش چربی و قوی‌تر شدن", job="طراح", injuries=None, description=None,
    )
    for back, *sizes in (
        (150, 71.5, 94, 82, 91, 103, 60, 38, 28, 16),
        (120, 70.2, 93.5, 80.5, 89, 102, 59, 37.5, 28.5, 16),
        (90, 68.9, 93, 79, 87.5, 101, 58.5, 37.5, 29, 15.5),
        (60, 67.4, 92.5, 77, 85, 99.5, 58, 37, 29.5, 15.5),
        (30, 66.1, 92, 75.5, 83, 98, 57, 37, 30, 15.5),
        (3, 65.2, 92, 74, 81, 97, 56.5, 36.5, 30.5, 15.5),
    ):
        body.save_measurement(
            db, person_id, today - timedelta(days=back), dict(zip(body.SIZES, sizes, strict=False))
        )
    for name, back, weight, reps in (
        ("Incline Bench Cable Row", 40, 40, 10), ("Incline Bench Cable Row", 8, 45, 10),
        ("Neutral Grip Lat Pulldown", 8, 42.5, 8), ("Dumbbell Hammer Curl", 8, 12, 12),
        ("Cable Lying Pullover Extension", 8, 20, 12),
    ):
        records.add(db, person_id, ids[name], weight, reps, today - timedelta(days=back), True)
    plan = nutrition.save(
        db, person_id, nutrition.Body(Gender.FEMALE, 28, 167, 65.2, 27),
        nutrition.Day(1.5, -15, 2, 25), nutrition.Day(1.2, -10, 1.7, 25),
        made_on=today - timedelta(days=3),
    )
    for name, (unit, grams, *figures) in FOODS.items():
        foods.save(db, None, name, units=[] if unit == "گرم" else [{"name": unit, "grams": grams}],
                   **dict(zip(foods.FIGURES, figures, strict=True)))
    nutrition.save_week(db, plan.id, "برنامهٔ غذایی - دورهٔ اول", NOTES, {
        "meals": [{"title": title, "time": time} for title, time in MEALS],
        "days": [{"rest": n % 2 == 1, "meals": [_meal(text) for text in day]}
                 for n, day in enumerate(WEEK)],
    })
    nutrition.send(db, plan.id)
    remote = db.scalars(
        select(Person).where(Person.student_type == StudentType.ONLINE).order_by(Person.id)
    ).all()
    for person, (ago, days, fee, paid) in zip(
        remote, ((10, 90, 4_500_000, 2_500_000), (26, 30, 1_800_000, 1_800_000),
                 (70, 60, 3_000_000, 3_000_000)), strict=False,
    ):
        start = today - timedelta(days=ago)
        term = courses.create_term(db, person.id, start, start + timedelta(days=days), fee)
        payments.record(
            db, person.id, paid, PaymentKind.TUITION, start, course_id=term.id, notify=False
        )
    courses.finish_ended_terms(db)
