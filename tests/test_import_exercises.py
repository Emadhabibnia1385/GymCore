"""The exercise table: what is added, what the bank already has, and the pictures."""

import io
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

from import_exercises import BANK, run, same_name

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

    counted = {"added": 2, "already there": 2, "without picture": 1}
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
