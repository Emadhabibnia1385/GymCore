"""The health questionnaire and the contract: private, signed once, and never changed after."""

import pytest

from app.core.config import get_settings
from app.models import Contract
from app.services import onboarding
from tests.athlete import athlete, coach


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)


def test_health_answers_reach_only_the_coach(db):
    _, his = coach(db)
    person, sara = athlete(db)
    his.post(f"/api/admin/health/students/{person.id}")
    assert sara.get("/api/me/waiting").json()["health"]
    form = sara.get("/api/me/health").json()
    code = form["questions"][0]["code"]
    assert sara.post("/api/me/health", json={"yes": [code]}).status_code == 422  # say what it is
    assert sara.post("/api/me/health", json={"yes": ["nope"]}).status_code == 422
    done = sara.post("/api/me/health", json={"yes": [code], "details": "فشار خون"}).json()
    assert not done["waiting"] and done["latest"]["details"] == "فشار خون"
    board = his.get("/api/admin/health").json()
    assert board["to_review"][0]["student"] == "سارا"
    assert his.get("/api/admin/waiting").json()["health"] == 1
    row = his.get(f"/api/admin/health/students/{person.id}").json()[0]
    his.post(f"/api/admin/health/{row['id']}/review", json={"text": "نامهٔ پزشک را دیدم"})
    assert his.get("/api/admin/health").json()["to_review"] == []
    _, mina = athlete(db, "مینا")
    assert mina.get("/api/me/health").json()["latest"] is None


def test_contract_from_text_to_signature(db):
    _, his = coach(db)
    person, sara = athlete(db)
    _, mina = athlete(db, "مینا")
    made = his.post("/api/admin/contract-templates", json={
        "title": "قرارداد", "body": "این قرارداد بین {مربی} و {نام} در {تاریخ} بسته شد."}).json()
    text = made["rows"][0]
    sent = his.post(f"/api/admin/students/{person.id}/contracts",
                    json={"template_id": text["id"]}).json()
    assert "سارا" in sent["body"] and "{" not in sent["body"]
    url = f"/api/me/contracts/{sent['id']}"
    assert sara.get(url).is_success and mina.get(url).status_code == 404
    assert mina.post(f"{url}/sign", json={"name": "مینا", "agree": True}).status_code == 404
    assert sara.post(f"{url}/sign", json={"name": "سارا", "agree": False}).status_code == 422
    signed = sara.post(f"{url}/sign", json={"name": "سارا احمدی", "agree": True}).json()
    assert signed["status"] == "SIGNED" and signed["seal"]
    row = db.get(Contract, sent["id"])
    db.refresh(row)
    assert onboarding.seal(row) == row.seal
    row.body += " چیز تازه"
    assert onboarding.seal(row) != row.seal  # a changed text no longer fits its seal
    db.rollback()
    # What the coach does to the text later touches nothing that was sent.
    his.put(f"/api/admin/contract-templates/{text['id']}",
            json={"title": "ت", "body": "متن دیگر " * 5})
    his.delete(f"/api/admin/contract-templates/{text['id']}")
    assert sara.get(url).json()["body"] == sent["body"]
    assert his.post(f"/api/admin/contracts/{sent['id']}/cancel").status_code == 409
    assert sara.get(f"{url}/pdf").content.startswith(b"%PDF")
    assert mina.get(f"{url}/pdf").status_code == 404
