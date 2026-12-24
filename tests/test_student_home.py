"""The student's first page and the coach's advertising slides."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.core import clock
from app.models import Banner, WorkoutSection
from app.services import banners, persons, web_accounts, workouts
from app.services import body as body_service
from tests.test_site_registrations import _admin, _png, api  # noqa: F401

HOME = {"place": "HOME", "title": "دورهٔ زمستان", "text": "شروع از همین هفته",
        "button": "سفارش", "link": "/order"}


@pytest.fixture()
def coach(db, api):  # noqa: F811
    return _admin(db)


def _student(db):
    person = persons.create(db, "مینا")
    web_accounts.set_credentials(db, person.id, "mina", "a-long-password-1")
    me = TestClient(app)
    me.post("/api/auth/password", json={"username": "mina", "password": "a-long-password-1"})
    return person, me


def test_a_slide_is_public_only_while_it_is_on(coach):
    visitor = TestClient(app)
    slide = coach.post("/api/admin/banners", json=HOME)
    assert slide.status_code == 201
    url = f"/api/admin/banners/{slide.json()['id']}"
    assert coach.post(f"{url}/image", files=_png()).json()["image"] > 0
    shown = visitor.get("/api/banners?place=HOME").json()
    assert [(s["title"], s["link"]) for s in shown] == [("دورهٔ زمستان", "/order")]
    assert visitor.get("/api/banners?place=LOGIN").json() == []
    picture = f"/api/banners/{shown[0]['id']}/image"
    assert visitor.get(picture).headers["content-type"] == "image/webp"
    coach.put(url, json={**HOME, "active": False})
    assert visitor.get("/api/banners?place=HOME").json() == []
    assert visitor.get(picture).status_code == 404
    assert coach.get(f"{url}/image").status_code == 200  # the coach still sees his draft
    assert visitor.get(f"{url}/image").status_code == 401
    assert visitor.post("/api/admin/banners", json=HOME).status_code == 401


@pytest.mark.parametrize("change", [
    {"link": "javascript:alert(1)"}, {"link": "//evil.example"}, {"link": "/\\evil.example"},
    {"link": "http://plain.example"}, {"link": "https://"}, {"link": "https://[bad"},
    {"link": None}, {"button": None}, {"title": " "},
])
def test_a_slide_never_carries_a_bad_link_or_half_a_button(db, coach, change):
    assert coach.post("/api/admin/banners", json={**HOME, **change}).status_code == 422
    assert db.query(Banner).count() == 0


def test_slides_are_ordered_limited_and_deleted_with_their_picture(db, coach):
    ids = [coach.post("/api/admin/banners", json={**HOME, "title": t}).json()["id"] for t in "abc"]
    moved = coach.post(f"/api/admin/banners/{ids[2]}/move", json={"direction": -1}).json()
    assert [row["title"] for row in moved] == ["a", "c", "b"]
    coach.post(f"/api/admin/banners/{ids[0]}/image", files=_png())
    assert banners.path_of(ids[0]).is_file()
    left = coach.delete(f"/api/admin/banners/{ids[0]}").json()
    assert len(left) == 2 and not banners.path_of(ids[0]).exists()
    for _ in range(banners.MAX_PER_PLACE - 2):
        coach.post("/api/admin/banners", json=HOME)
    assert coach.post("/api/admin/banners", json=HOME).status_code == 409
    assert coach.post("/api/admin/banners", json={**HOME, "place": "LOGIN"}).status_code == 201


def test_the_order_page_has_pictures_of_its_own(coach):
    visitor = TestClient(app)
    made = coach.post("/api/admin/banners", json={**HOME, "place": "ORDER"})
    assert made.status_code == 201
    assert [s["id"] for s in visitor.get("/api/banners?place=ORDER").json()] == [made.json()["id"]]
    assert visitor.get("/api/banners?place=HOME").json() == []


def test_home_shows_todays_training_this_week_and_the_weight(db, coach):
    person, me = _student(db)
    empty = me.get("/api/me/home").json()
    assert empty["training"] is None and empty["weight"] is None
    assert len(empty["week"]) == 7 and [d["today"] for d in empty["week"]].count(True) == 1
    assert empty["week"][0]["weekday"] == "شنبه"

    today = clock.today()
    for days, weight in ((30, 80), (15, None), (0, 77.5)):
        body_service.save_measurement(
            db, person.id, today - timedelta(days=days), {"weight": weight, "waist": 80})
    items = [workouts.ItemDraft(section=WorkoutSection.CARDIO, name=n) for n in ("الف", "ب")]
    workout = workouts.create(db, person.id, "پشت و بازو", today)
    workouts.save(db, workout.id, "پشت و بازو", today, None, None, items)
    assert me.get("/api/me/home").json()["training"] is None  # still the coach's draft
    workouts.send(db, workout.id)
    workouts.tick(db, workout, workout.items[0].id, True)

    home = me.get("/api/me/home").json()
    assert home["training"] == {"workout_id": workout.id, "title": "پشت و بازو",
                                "done": 1, "total": 2}
    assert [d["trained"] for d in home["week"] if d["today"]] == [True]
    assert (home["weight"]["latest"], home["weight"]["change"]) == (77.5, -2.5)
    assert home["weight"]["points"] == [80, 77.5]
    workouts.unsend(db, workout.id)
    assert me.get("/api/me/home").json()["training"] is None
