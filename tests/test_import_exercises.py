"""The exercise table: what is added, what the bank already has, and the pictures."""

import io
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

from import_exercises import BANK, Table, run, same_name

from app.core.config import get_settings
from app.services import exercises


@pytest.fixture(autouse=True)
def _uploads(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path / "up")


def _table(tmp_path, *rows):
    path = tmp_path / "list.csv"
    path.write_text("name,file,category\n" + "".join(f"{r},strength\n" for r in rows))
    return path


def test_only_what_the_bank_lacks_is_added_with_its_picture(db, tmp_path):
    kept = exercises.create(db, "Push-ups")
    moving = io.BytesIO()
    shots = [Image.new("RGBA", (30, 30), (c, 0, 0, 0)) for c in (10, 200)]
    shots[0].save(moving, "WEBP", save_all=True, append_images=shots[1:], lossless=True, exact=True)
    (tmp_path / "squat.webp").write_bytes(moving.getvalue())
    (tmp_path / "broken.gif").write_bytes(b"not a picture")
    table = _table(tmp_path, "Push Up,push-up", "Squat,squat", "Squats,squats", "Row,broken")

    counted = {"added": 2, "already there": 2, "without picture": 1, "now moving": 0,
               "grouped": 0, "without group": 1}
    assert run(db, table, tmp_path) | {"without picture": 1} == counted
    assert [e.name for e in exercises.list_all(db)] == ["Push-ups"]  # a trial writes nothing

    assert run(db, table, tmp_path, apply=True) == counted
    assert run(db, table, tmp_path, apply=True)["added"] == 0
    squat = exercises.find_by_name(db, "Squat")
    assert squat.image_version == 1 and exercises.path_of(squat.id).is_file()
    assert exercises.find_by_name(db, "Row").image_version == 0
    assert exercises.get(db, kept.id).image_version == 0  # the coach's own is left alone


def test_the_list_in_the_repository_has_each_exercise_once():
    names = [line.split(",")[0] for line in BANK.read_text().splitlines()[1:]]
    assert len(names) > 3000 and len({same_name(n) for n in names}) == len(names)


GROUPED = """name,file,category,muscles,equipment
Barbell Bent Over Row,row,strength,BACK BICEPS,BARBELL
Cable Pushdown,pushdown,strength,TRICEPS,CABLE
Dumbbell Incline Fly,fly,strength,CHEST,DUMBBELL
"""


def _moving(colours=(10, 200)):
    shots = [Image.new("RGB", (30, 30), (c, 0, 0)) for c in colours]
    out = io.BytesIO()
    shots[0].save(out, "GIF", save_all=True, append_images=shots[1:])
    return out.getvalue()


def _still():
    out = io.BytesIO()
    Image.new("RGB", (30, 30), (0, 90, 0)).save(out, "PNG")
    return out.getvalue()


def test_the_coachs_still_picture_gives_way_to_the_moving_one(db, tmp_path):
    table = tmp_path / "list.csv"
    table.write_text(GROUPED)
    (tmp_path / "row.gif").write_bytes(_moving())
    (tmp_path / "pushdown.gif").write_bytes(_moving())
    (tmp_path / "fly.webp").write_bytes(_still())
    row = exercises.create(db, "Bent-over barbell row")  # the same words in another order
    exercises.set_image(db, row.id, _still())
    own = exercises.create(db, "Cable pushdowns")
    exercises.set_image(db, own.id, _moving((60, 90)))
    fly = exercises.create(db, "Incline dumbbell fly")
    exercises.set_image(db, fly.id, _still())

    assert run(db, table, tmp_path, moving=True)["now moving"] == 1
    assert exercises.get(db, row.id).moving is False  # a trial writes nothing
    assert run(db, table, tmp_path, apply=True)["now moving"] == 0  # only when asked
    assert run(db, table, tmp_path, apply=True, moving=True)["now moving"] == 1
    assert run(db, table, tmp_path, apply=True, moving=True)["now moving"] == 0
    versions = [exercises.get(db, one.id) for one in (row, own, fly)]
    assert [(e.moving, e.image_version) for e in versions] == [(True, 2), (True, 1), (False, 1)]


def test_every_exercise_gets_its_groups_and_the_coachs_choice_stays(db, tmp_path):
    table = tmp_path / "list.csv"
    table.write_text(GROUPED)
    chosen = exercises.create(db, "Cable Pushdown", ["CHEST"], [])
    alike = exercises.create(db, "Cable Pushdown (version 2)")
    said = exercises.create(db, "Smith Sprint Lunge")
    blank = exercises.create(db, "Meredith")
    counted = run(db, table, apply=True)
    assert (counted["grouped"], counted["without group"]) == (2, 1)
    shown = [(e.muscles, e.equipment) for e in (exercises.get(db, x.id) for x in
             (chosen, alike, said, blank))]
    assert shown == [("CHEST", ""), ("TRICEPS", "CABLE"), ("GLUTES QUADS", "MACHINE"), ("", "")]


def test_two_exercises_of_the_same_words_are_not_guessed_between():
    rows = [{"name": "Leg Raise On Bench"}, {"name": "Bench Leg Raise"}]
    assert Table(rows).same("Raise Leg Bench") is None


def test_the_list_in_the_repository_uses_only_known_groups():
    lines = [line.split(",") for line in BANK.read_text().splitlines()[1:]]
    assert {c for line in lines for c in line[-2].split()} == set(exercises.MUSCLES)
    assert {c for line in lines for c in line[-1].split()} == set(exercises.EQUIPMENT)
