"""The two pictures paper shows for a moving one, and the private link printed on a program."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.api.main import app
from app.core.config import get_settings
from app.services import exercises, persons, pictures, workout_pdf, workouts
from app.services.branding import look_of
from app.services.workouts import ItemDraft
from tests.test_web_workouts import coach  # noqa: F401


@pytest.fixture(autouse=True)
def _uploads(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path / "up")
    monkeypatch.setattr(get_settings(), "app_base_url", "https://gym.example")


def _shot(top: int, ink: int = 0) -> Image.Image:
    image = Image.new("RGB", (120, 120), "white")
    ImageDraw.Draw(image).rectangle((40, top, 80, top + 30), fill=(ink, ink, ink))
    return image


def _file(*shots: Image.Image) -> bytes:
    out = io.BytesIO()
    shots[0].save(out, "GIF", save_all=True, append_images=shots[1:], duration=100)
    return out.getvalue()


def _top(path) -> int:
    """Where the figure stands in a cut picture."""
    with Image.open(path) as image:
        return image.convert("L").point(lambda v: 255 if v < 128 else 0).getbbox()[1]


def test_the_start_and_the_peak_are_cut_from_the_moving_picture(db):
    lift = exercises.create(db, "Lift")
    # Low, on the way, high, a faint blend, low again.
    exercises.set_image(db, lift.id, _file(_shot(70), _shot(30), _shot(10), _shot(5, 200)))
    found = exercises.ends(lift)
    assert list(found) == ["start", "peak"]
    assert _top(found["start"]) > _top(found["peak"]) + 50
    with Image.open(found["start"]) as a, Image.open(found["peak"]) as b:
        assert a.size == b.size and a.width < 80  # the empty page around the figure is gone


def test_a_picture_that_stands_still_or_barely_moves_has_no_peak(db):
    still, plank = exercises.create(db, "Hold"), exercises.create(db, "Plank")
    exercises.set_image(db, still.id, _file(_shot(40)))
    exercises.set_image(db, plank.id, _file(_shot(40), _shot(40, 6)))
    assert list(exercises.ends(still)) == ["start"]
    assert len(pictures.ends(exercises.path_of(plank.id))) == 1
    assert list(exercises.ends(plank)) == ["start"]
    assert exercises.ends(exercises.create(db, "Blank")) == {}


def test_the_coach_can_put_his_own_pictures_and_go_back(db, coach):  # noqa: F811
    lift = exercises.create(db, "Lift")
    exercises.set_image(db, lift.id, _file(_shot(80), _shot(10)))
    url = f"/api/admin/exercises/{lift.id}/ends/peak"
    cut = coach.get(url).content
    sent = coach.post(url, files={"file": ("a.gif", _file(_shot(60)), "image/gif")}).json()
    assert (sent["own_start"], sent["own_peak"]) == (0, 1)
    assert coach.get(url).content != cut
    exercises.set_image(db, lift.id, _file(_shot(80), _shot(20)))  # a new GIF leaves his picture
    db.expire_all()
    assert exercises.ends(lift)["peak"] == exercises.end_path(lift.id, "peak", own=True)
    assert coach.delete(url).json()["own_peak"] == 0
    db.expire_all()
    assert exercises.ends(lift)["peak"] == exercises.end_path(lift.id, "peak", own=False)
    assert coach.post(url, files={"file": ("a.png", b"no", "image/png")}).status_code == 422
    assert coach.get(url.replace("peak", "middle")).status_code == 422
    assert TestClient(app).get(url).status_code == 401
    exercises.delete(db, lift.id)
    assert not list(exercises.path_of(lift.id).parent.iterdir())


@pytest.fixture
def program(db):
    lift, other = exercises.create(db, "Lift"), exercises.create(db, "Other")
    for one in (lift, other):
        exercises.set_image(db, one.id, _file(_shot(80), _shot(10)))
    made = workouts.create(db, persons.create(db, name="سارا احمدی").id, "برنامهٔ هفته")
    items = [ItemDraft(section="MAIN", exercise_id=lift.id, sets=[{"sets": "3", "reps": "12"}])]
    made = workouts.save(db, made.id, "برنامهٔ هفته", made.program_date, None, "آب بخور", items)
    return made, lift, other


def test_the_link_opens_without_signing_in_and_names_nobody(db, program):
    made, lift, other = program
    guest, url = TestClient(app), f"/api/shared/workouts/{made.share_code}"
    shown = guest.get(url)
    assert shown.status_code == 200 and shown.headers["x-robots-tag"] == "noindex"
    assert shown.json()["item_list"][0]["exercise"]["name"] == "Lift"
    assert "سارا" not in shown.text and "person" not in shown.text
    assert guest.get(f"{url}/exercises/{lift.id}/image").status_code == 200
    assert guest.get(f"{url}/exercises/{other.id}/image").status_code == 404  # not in this one
    assert guest.get("/api/shared/workouts/wrong").status_code == 404
    assert workout_pdf.share_url(made) == f"https://gym.example/p/{made.share_code}"


def test_a_program_taken_back_closes_its_link(db, program):
    made, *_ = program
    url = f"/api/shared/workouts/{made.share_code}"
    workouts.send(db, made.id)
    assert TestClient(app).get(url).status_code == 200
    workouts.unsend(db, made.id)
    assert TestClient(app).get(url).status_code == 404
    copy = workouts.duplicate(db, made.id, made.person_id)
    assert copy.share_code and copy.share_code != made.share_code


def test_the_code_in_the_header_does_not_move_the_program(db, program, monkeypatch):
    made, *_ = program

    def first_row() -> float:
        known = workout_pdf.Figures(made)
        sheet = workout_pdf._Sheet(look_of(made), made, None, 30.0, 1, True, {}, known, {})
        sheet.add_page()
        return sheet.y

    with_code = first_row()
    monkeypatch.setattr(get_settings(), "app_base_url", "")
    assert first_row() == with_code


def test_the_pdf_draws_with_and_without_the_link(db, program, monkeypatch):
    made, *_ = program
    assert workout_pdf.share_url(made).encode() in workout_pdf.render(made)
    monkeypatch.setattr(get_settings(), "app_base_url", "")
    assert workout_pdf.share_url(made) is None
    assert workout_pdf.render(made).startswith(b"%PDF")
