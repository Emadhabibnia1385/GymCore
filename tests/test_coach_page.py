"""The public page: closed until opened, and nothing of an athlete without their own yes."""

import io
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api.main import app
from app.core import clock
from app.core.config import get_settings
from app.models import PageReview, PageSample
from app.services import body, catalog, classes, coach_page, courses, persons
from tests.athlete import athlete, coach

SAMPLES = "/api/admin/coach-page/samples"


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)
    monkeypatch.setattr(get_settings(), "app_base_url", "https://gym.example")


@pytest.fixture()
def page(db):
    _, api = coach(db)
    assert api.put("/api/admin/coach-page/on", json={"on": True}).status_code == 409
    api.put("/api/admin/coach-page", json={
        "headline": "بدنسازی آنلاین", "about": "ده سال مربی‌گری", "points": ["پاسخ هرروزه", " "]})
    api.put("/api/admin/coach-page/on", json={"on": True})
    return api


@pytest.fixture()
def sara(db):
    person, api = athlete(db)
    kind = classes.list_class_types(db, only_active=True)[0]
    courses.create(db, client_id=person.id, class_type_id=kind.id, sessions_total=12, tuition=1,
                   start_date=clock.today(), weekdays="0", class_times="0@18:00")
    return person, api


def _born(db, person, day):
    body.save_profile(db, person.id, gender=None, height_cm=None, birth_date=day)


def _two_days(db, person, born=date(1995, 1, 1)):
    _born(db, person, born)
    days = []
    for back, weight in ((60, 80), (0, 72)):
        row = body.save_measurement(
            db, person.id, clock.today() - timedelta(days=back), {"weight": weight})
        picture = io.BytesIO()
        Image.new("RGB", (40, 60), "white").save(picture, "PNG")
        body.set_photo(db, row.id, 1, picture.getvalue())
        days.append(row.id)
    return days


def _ask(api, days, **more):
    return api.post(SAMPLES, json={"before_id": days[0], "after_id": days[1],
                                   "caption": "دو ماه تمرین", "slot": 1, **more})


def _seen():
    return TestClient(app).get("/api/coach-page")


def test_closed_until_the_coach_opens_it(db, page):
    product = catalog.save_product(db, None, "آنلاین", 900_000, days=30)
    seen = _seen().json()
    assert seen["headline"] == "بدنسازی آنلاین" and seen["points"] == ["پاسخ هرروزه"]
    assert [p["id"] for p in seen["products"]] == [product.id]
    page.put("/api/admin/coach-page/on", json={"on": False})
    assert _seen().status_code == 404


def test_a_sample_is_seen_only_after_the_athletes_yes_and_until_they_say_no(db, page, sara):
    person, api = sara
    days = _two_days(db, person)
    assert _ask(page, days).status_code == 201
    stranger, sample = TestClient(app), db.query(PageSample).one()
    public = f"/api/coach-page/samples/{sample.id}/before"
    own = f"/api/me/coach-page/samples/{sample.id}"
    assert _seen().json()["samples"] == [] and stranger.get(public).status_code == 404
    assert api.get(f"{own}/before").status_code == 200  # they see it first
    _, other = athlete(db, "مینا")
    assert other.get(f"{own}/before").status_code == 404
    assert other.put(own, json={"name": "م", "agree": True}).status_code == 404
    assert api.put(own, json={"name": "س.", "agree": False}).status_code == 422
    api.put(own, json={"name": "س.", "agree": True})
    shown = _seen().json()["samples"][0]
    assert (shown["name"], shown["days"], shown["weight_before"], shown["weight_after"]) == (
        "س.", 60, 80, 72)
    assert "سارا" not in _seen().text and "person" not in shown
    answer = stranger.get(public)
    assert answer.status_code == 200 and "no-store" in answer.headers["cache-control"]
    files = coach_page.files_of(db, person.id)
    assert len(files) == 2 and all(path.is_file() for path in files)
    api.delete(own)
    assert _seen().json()["samples"] == [] and stranger.get(public).status_code == 404
    assert not any(path.is_file() for path in files)
    assert len(body.photo_files(db, person.id)) == 2  # their own record is untouched


def test_nobody_under_age_or_of_unknown_age(db, page, sara):
    person, _ = sara
    today = clock.today()
    days = _two_days(db, person, born=date(today.year - 17, 1, 1))
    assert _ask(page, days).status_code == 409
    _born(db, person, None)
    assert _ask(page, days).status_code == 409
    assert db.query(PageSample).count() == 0


def test_what_cannot_be_asked(db, page, sara):
    person, _ = sara
    days = _two_days(db, person)
    assert _ask(page, days[::-1]).status_code == 422
    assert _ask(page, days, slot=2).status_code == 422
    assert _ask(page, days, slot=None, weights=False).status_code == 422
    assert _ask(page, days, caption=" ").status_code == 422
    assert _ask(page, days, slot=None).json()["samples"][0]["photos"] is False


def test_a_review_is_the_athletes_own_and_shown_by_the_coach(db, page, sara):
    _, api = sara
    mine = "/api/me/coach-page/review"
    words = {"name": "سارا م.", "text": "برنامه دقیق و پیگیر بود", "agree": True}
    assert api.put(mine, json={**words, "agree": False}).status_code == 422
    assert api.put(mine, json=words).json()["review_shown"] is False
    assert _seen().json()["reviews"] == []
    review = db.query(PageReview).one()
    page.put(f"/api/admin/coach-page/reviews/{review.id}", json={"on": True})
    assert _seen().json()["reviews"] == [{"name": "سارا م.", "text": words["text"]}]
    api.put(mine, json={**words, "text": "نظرم عوض شد، بد بود"})  # looked at again
    assert _seen().json()["reviews"] == []
    api.delete(mine)
    db.expire_all()
    assert db.query(PageReview).count() == 0
    _, stranger = athlete(db, "مینا")  # never had a course
    assert stranger.put(mine, json=words).status_code == 409


def test_a_deleted_person_leaves_nothing_on_the_page(db, page, sara):
    person, api = sara
    _ask(page, _two_days(db, person))
    api.put("/api/me/coach-page/review",
            json={"name": "س", "text": "خیلی راضی بودم", "agree": True})
    files = coach_page.files_of(db, person.id)
    persons.delete(db, person.id)
    assert db.query(PageReview).count() == db.query(PageSample).count() == 0
    assert files and not any(path.is_file() for path in files)


def test_the_coachs_picture(db, page):
    picture = io.BytesIO()
    Image.new("RGB", (40, 60), "white").save(picture, "PNG")
    saved = page.post("/api/admin/coach-page/picture",
                      files={"file": ("me.png", picture.getvalue(), "image/png")}).json()
    assert saved["picture"] and TestClient(app).get("/api/coach-page/picture").status_code == 200
    page.delete("/api/admin/coach-page/picture")
    assert TestClient(app).get("/api/coach-page/picture").status_code == 404
