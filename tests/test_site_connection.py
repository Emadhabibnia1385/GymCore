"""The website's key, made in the panel, and the plugin to download."""

import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.core.config import get_settings
from app.models.setting import KEY_SITE_KEY
from app.services import settings as settings_service
from app.services import site_connection
from tests.test_web_brand import coach  # noqa: F401

URL = "/api/admin/site-connection"


@pytest.fixture(autouse=True)
def no_key_in_env(monkeypatch):
    monkeypatch.setattr(get_settings(), "site_api_key", "")


def _site(key: str) -> int:
    headers = {"Authorization": f"Bearer {key}"}
    return TestClient(app).get("/api/site/catalog", headers=headers).status_code


def test_a_key_is_shown_once_and_only_its_hash_is_kept(db, coach):  # noqa: F811
    assert coach.get(URL).json()["ready"] is False
    assert _site("") == 503
    made = coach.post(f"{URL}/key")
    key = made.json()["key"]
    assert made.headers["cache-control"] == "no-store" and len(key) == 64
    assert key not in settings_service.get_value(db, KEY_SITE_KEY)
    assert coach.get(URL).json()["ready"] is True and key not in coach.get(URL).text
    assert _site(key) == 200
    assert _site(settings_service.get_value(db, KEY_SITE_KEY)) == 401  # the hash opens nothing
    newer = coach.post(f"{URL}/key").json()["key"]
    assert (_site(key), _site(newer)) == (401, 200)
    assert coach.delete(f"{URL}/key").status_code == 204
    assert _site(newer) == 503


def test_a_key_in_the_env_works_beside_it(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "site_api_key", "from-env")
    key = site_connection.new_key(db)
    assert (_site("from-env"), _site(key), _site("no")) == (200, 200, 401)


def test_the_plugin_is_a_zip_wordpress_can_install(coach):  # noqa: F811
    res = coach.get(f"{URL}/plugin")
    with zipfile.ZipFile(io.BytesIO(res.content)) as archive:
        assert "gymcore-forms/gymcore-forms.php" in archive.namelist()
        assert all(name.startswith("gymcore-forms/") for name in archive.namelist())
    assert TestClient(app).get(f"{URL}/plugin").status_code == 401
