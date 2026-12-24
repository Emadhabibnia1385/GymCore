"""The calorie calculator against known results: maintain | loss | gain | bmr | macros."""

import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.core.config import get_settings
from app.models import Gender
from app.services import web_accounts
from app.services.calories import calculate

M, F = Gender.MALE, Gender.FEMALE


@pytest.mark.parametrize("given, maintain, loss, gain, bmr, macros", [
    ((M, 30, 180, 80, "moderate", "maintain"), 2760, [2485, 2210, 1660], [3035, 3310, 3860], 1780,
     (128, 389, 77)),
    ((M, 30, 180, 80, "moderate", "loss"), 2760, [2485, 2210, 1660], [3035, 3310, 3860], 1780,
     (144, 271, 61)),
    ((M, 30, 180, 80, "moderate", "gain"), 2760, [2485, 2210, 1660], [3035, 3310, 3860], 1780,
     (144, 426, 84)),
    ((F, 30, 165, 60, "sedentary", "loss"), 1585, [1310, 1200, 1200], [1860, 2135, 2685], 1320,
     (108, 118, 33)),
    ((M, 45, 172, 68, "sedentary", "loss"), 1840, [1565, 1500, 1500], [2115, 2390, 2940], 1535,
     (122, 159, 42)),
    ((F, 33, 163, 57, "light", "maintain"), 1735, [1460, 1200, 1200], [2010, 2285, 2835], 1265,
     (91, 235, 48)),
    ((M, 25, 175, 70, "very_high", "gain"), 3180, [2905, 2630, 2080], [3455, 3730, 4280], 1675,
     (126, 522, 96)),
])
def test_known_results(given, maintain, loss, gain, bmr, macros):
    got = calculate(*given)
    assert (got.maintain, got.loss, got.gain, got.bmr) == (maintain, loss, gain, bmr)
    assert (got.protein, got.carbs, got.fat) == macros


def test_a_cut_that_is_not_a_cut_is_not_offered():
    got = calculate(F, 60, 150, 45, "sedentary", "loss")
    assert got.maintain == 1110 and got.loss == [None, None, None] and got.target == 1110


def test_it_is_for_someone_signed_in_and_checks_its_numbers(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    web_accounts.signups.reset()
    client = TestClient(app)
    body = {"gender": "MALE", "age": 30, "height_cm": 180, "weight": 80, "activity": "moderate",
            "goal": "maintain"}
    assert client.post("/api/me/calories", json=body).status_code == 401
    client.post("/api/auth/register", json={
        "name": "سارا", "username": "sara", "password": "a-long-password-1"})
    assert client.get("/api/me/calories").json()["weight"] is None
    assert client.post("/api/me/calories", json=body).json()["maintain"] == 2760
    assert client.post("/api/me/calories", json={**body, "age": 12}).status_code == 422
