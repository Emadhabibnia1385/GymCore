"""Program templates: from one student's workout to anybody's drafts."""

import csv
from pathlib import Path

import pytest

from app.copy import template_texts as T
from app.core.exceptions import ConflictError, ValidationError
from app.models import Exercise, ExerciseRecord
from app.services import program_templates, workouts
from tests.athlete import athlete, coach, program


def test_a_program_becomes_a_template_and_drafts_for_another(db):
    sara, _ = athlete(db)
    mina, _ = athlete(db, "مینا")
    workout, item, _ = program(db, sara)
    item.one_rm = "100"
    db.commit()
    _, api = coach(db)
    made = api.post("/api/admin/program-templates",
                    json={"workout_id": workout.id, "title": "پا", "note": "برای تازه‌کار"}).json()
    assert made["days"] == [{"title": "روز پا", "items": 1, "exercises": ["اسکات"]}]
    api.post(f"/api/admin/program-templates/{made['id']}/days", json={"workout_id": workout.id})
    used = api.post(f"/api/admin/program-templates/{made['id']}/use",
                    json={"person_id": mina.id}).json()
    assert len(used["workout_ids"]) == 2 and "مینا" in used["message"]
    draft = workouts.get(db, used["workout_ids"][0])
    assert draft.person_id == mina.id and not workouts.is_sent(draft)
    line = draft.items[0].sets[0]
    # Sara's weight and 1RM are hers alone.
    assert (line.sets, line.reps, line.rest, line.weight) == ("2", "8", "90", None)
    assert draft.items[0].one_rm is None
    assert len(api.delete(f"/api/admin/program-templates/{made['id']}/days/1").json()["days"]) == 1
    assert api.delete(f"/api/admin/program-templates/{made['id']}/days/0").status_code == 404


def test_an_exercise_that_is_gone_is_named_not_hidden(db):
    sara, _ = athlete(db)
    workout, _, exercise = program(db, sara)
    row = program_templates.save_new(db, workout.id, "پا")
    exercise.name = "نام تازه"
    db.commit()
    assert program_templates.use(db, row.id, sara.id).missing == []  # found by its id
    db.delete(workout)
    db.query(ExerciseRecord).delete()
    db.commit()
    for one in list(sara.workouts):
        workouts.delete(db, one.id)
    db.delete(db.get(Exercise, exercise.id))
    db.commit()
    used = program_templates.use(db, row.id, sara.id)
    assert used.missing == ["اسکات"] and used.drafts[0].items == []


def test_names_are_unique_and_an_empty_program_is_refused(db):
    sara, _ = athlete(db)
    workout, _, _ = program(db, sara)
    program_templates.save_new(db, workout.id, "پا")
    with pytest.raises(ConflictError):
        program_templates.save_new(db, workout.id, "پا")
    with pytest.raises(ValidationError):
        program_templates.save_new(db, workouts.create(db, sara.id, "خالی").id, "خالی")


def test_every_exercise_of_the_samples_is_in_the_bank(db):
    seed = Path(__file__).parent.parent / "migrations/seed/exercises.csv"
    with seed.open(encoding="utf-8") as file:
        bank = {row["name"] for row in csv.DictReader(file)}
    assert program_templates.add_samples(db) == len(T.SAMPLES)
    assert program_templates.add_samples(db) == 0
    used = {item["exercise"]["name"] for row in program_templates.list_all(db)
            for day in row.days for item in day["items"]}
    assert not used - bank
    for name in used:
        db.add(Exercise(name=name))
    sara, _ = athlete(db)
    db.commit()
    made = program_templates.use(db, program_templates.list_all(db)[0].id, sara.id)
    assert made.missing == [] and all(draft.items for draft in made.drafts)
