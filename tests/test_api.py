"""Internal API: health/readiness probes, brand status page, webhook auth."""

import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.core.config import DEFAULT_SECRET, get_settings


def test_health_and_status_page():
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        ready = client.get("/health/ready")
        assert ready.status_code == 200

        home = client.get("/")
        assert home.status_code == 200
        assert "GymCore" in home.text


def test_webhook_rejects_bad_secret():
    with TestClient(app) as client:
        response = client.post("/webhook/telegram/wrong-secret", json={})
        assert response.status_code == 403


@pytest.mark.parametrize("unset", ["", DEFAULT_SECRET])
def test_webhook_is_closed_until_a_secret_is_set(monkeypatch, unset):
    monkeypatch.setattr(get_settings(), "secret_key", unset)
    with TestClient(app) as client:
        for secret in (DEFAULT_SECRET, "x"):
            answer = client.post(
                f"/webhook/telegram/{secret}", json={},
                headers={"X-Telegram-Bot-Api-Secret-Token": unset},
            )
            assert answer.status_code == 403


def test_webhook_lets_the_right_secret_in(monkeypatch):
    monkeypatch.setattr(get_settings(), "secret_key", "s3cret")
    with TestClient(app) as client:
        assert client.post("/webhook/nowhere/s3cret", json={}).status_code == 404
        by_header = {"X-Telegram-Bot-Api-Secret-Token": "s3cret"}
        assert client.post("/webhook/nowhere/x", json={}, headers=by_header).status_code == 404


def test_no_public_api_docs():
    with TestClient(app) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
