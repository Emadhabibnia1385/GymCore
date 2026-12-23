"""Invented programs, ticks and measurements for the demo databases (never a real one)."""
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core import clock
from app.models import Gender, WorkoutCheck, WorkoutSection
from app.services import body, exercises, workouts

EXERCISES = [
    "Elliptical", "Incline Bench Cable Row", "Neutral Grip Lat Pulldown",
    "Bent-over Two-arm Dumbbell Row", "Cable Rear Delt Row", "Dumbbell Hammer Curl",
    "Cable Lying Pullover Extension", "Decline Bench Reverse Hyperextension",
    "Barbell Bench Press", "Barbell Back Squat", "Romanian Deadlift", "Plank",
]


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
    for back, weight, waist, chest, biceps in (
        (150, 71.5, 82, 94, 28), (120, 70.2, 80.5, 93.5, 28.5), (90, 68.9, 79, 93, 29),
        (60, 67.4, 77, 92.5, 29.5), (30, 66.1, 75.5, 92, 30), (3, 65.2, 74, 92, 30.5),
    ):
        body.save_measurement(
            db, person_id, today - timedelta(days=back),
            {"weight": weight, "waist": waist, "chest": chest, "biceps": biceps},
        )
