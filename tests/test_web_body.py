"""Body profile, measurements and photos: the coach writes, the student reads their own."""
# ruff: noqa: E501  (request bodies read best on one line)

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api.main import app
from app.core.config import get_settings
from app.models import BodyMeasurement, Platform
from app.services import auth as auth_service
from app.services import identities as identities_service
from app.services import persons as persons_service
from app.services import web_auth


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)


def _signed_in(db, person, telegram_id=None):
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, telegram_id))
    return api


@pytest.fixture()
def coach(db):
    person = identities_service.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    auth_service.sync_owner_role(db, Platform.TELEGRAM, "111", person)
    return _signed_in(db, person, "111")


def _photo():
    image, buffer = Image.new("RGB", (2400, 1200), (9, 90, 40)), io.BytesIO()
    exif = image.getexif()
    exif[0x010E] = "secret place"
    image.save(buffer, "JPEG", exif=exif)
    return {"file": ("me.jpg", buffer.getvalue(), "image/jpeg")}


def test_the_profile_is_saved_with_its_age(db, coach):
    student = persons_service.create(db, name="سارا")
    url = f"/api/admin/students/{student.id}/body"
    assert coach.get(url).json()["profile"]["height_cm"] is None
    saved = coach.put(url, json={"gender": "FEMALE", "birth_date": "1995-03-21", "height_cm": 168, "goal": "کاهش وزن"}).json()["profile"]
    assert saved["gender"] == "FEMALE" and saved["age"] >= 31 and saved["goal"] == "کاهش وزن"
    assert coach.put(url, json={"height_cm": 1.68}).status_code == 422  # metres by mistake
    assert coach.put(url, json={"birth_date": "2090-01-01"}).status_code == 422


def test_measurements_and_photos_are_private_to_their_student(db, coach, tmp_path):
    sara, ali = persons_service.create(db, name="سارا"), persons_service.create(db, name="علی")
    url = f"/api/admin/students/{sara.id}/measurements"
    assert coach.post(url, json={"measured_on": "2026-01-01"}).status_code == 422  # nothing measured
    late = coach.post(url, json={"measured_on": "2026-02-01", "weight": 68.5, "waist": 74}).json()
    first = coach.post(url, json={"measured_on": "2026-01-01", "weight": 71}).json()
    assert coach.put(f"/api/admin/measurements/{first['id']}", json={"measured_on": "2026-01-01", "weight": 70}).json()["weight"] == 70
    photo = f"/measurements/{late['id']}/photos/1"
    assert coach.post(f"/api/admin{photo}", files=_photo()).json()["photos"][0]["slot"] == 1
    coach.post(f"/api/admin{photo}", files=_photo())  # replaced, the old file goes
    files = list((tmp_path / "body").iterdir())
    assert len(files) == 1
    picture = Image.open(files[0])
    assert max(picture.size) == 1600 and not picture.getexif()
    assert coach.post(f"/api/admin/measurements/{late['id']}/photos/4", files=_photo()).status_code == 422

    mine, other = _signed_in(db, sara), _signed_in(db, ali)
    assert [m["weight"] for m in mine.get("/api/me/body").json()["measurements"]] == [70, 68.5]
    assert mine.get(f"/api/me{photo}").status_code == 200
    assert other.get(f"/api/me{photo}").status_code == 404
    assert other.get(f"/api/admin{photo}").status_code == 403
    assert TestClient(app).get(f"/api/me{photo}").status_code == 401

    db.expire_all()
    persons_service.delete(db, sara.id)
    assert db.query(BodyMeasurement).count() == 0 and not list((tmp_path / "body").iterdir())


def test_a_measurement_is_deleted_with_its_photo(db, coach, tmp_path):
    student = persons_service.create(db, name="سارا")
    made = coach.post(f"/api/admin/students/{student.id}/measurements", json={"measured_on": "2026-01-01", "weight": 71}).json()["id"]
    coach.post(f"/api/admin/measurements/{made}/photos/2", files=_photo())
    assert coach.delete(f"/api/admin/measurements/{made}/photos/1").status_code == 404
    assert coach.delete(f"/api/admin/measurements/{made}").status_code == 200
    assert not list((tmp_path / "body").iterdir())
