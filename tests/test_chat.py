"""Conversations: who reads what, what a file may be, and what the bots say."""

import io
from datetime import UTC, datetime, timedelta

import pytest
from PIL import Image

from app.core.config import get_settings
from app.models import ChatMessage
from app.services import chat, notifications
from tests.athlete import athlete, coach

MP4 = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 200


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)


@pytest.fixture()
def told(monkeypatch):
    rows = []
    monkeypatch.setattr(
        notifications, "notify_person", lambda db, person, text, *a, **k: rows.append(person.name))
    return rows


@pytest.fixture()
def people(db):
    chat.set_on(db, True)
    return coach(db), athlete(db), athlete(db, "مینا")


def test_closed_until_the_coach_opens_it(db):
    _, his = coach(db)
    _, sara = athlete(db)
    assert sara.get("/api/me/chats").json() == {"on": False, "rows": []}
    his.put("/api/admin/chats/switch", json={"on": True})
    assert len(sara.get("/api/me/chats").json()["rows"]) == 1


def test_direct_talk_unread_and_one_notice(db, people, told):
    (_, his), (person, sara), (_, mina) = people
    row = his.post(f"/api/admin/chats/students/{person.id}").json()
    for text in ("سلام", "برنامه‌ات آماده است"):
        assert his.post(f"/api/admin/chats/{row['id']}/messages", json={"text": text}).is_success
    assert told == ["سارا"]  # the second one finds the first still unread
    mine = sara.get("/api/me/chats").json()["rows"][0]
    assert mine["unread"] == 2 and mine["person_id"] is None
    thread = sara.get(f"/api/me/chats/{row['id']}").json()
    assert [m["text"] for m in thread["messages"]] == ["سلام", "برنامه‌ات آماده است"]
    sara.post(f"/api/me/chats/{row['id']}/read", json={"up_to": thread["messages"][-1]["id"]})
    assert sara.get("/api/me/waiting").json()["unread"] == 0
    sara.post(f"/api/me/chats/{row['id']}/messages", json={"text": "ممنون"})
    assert his.get("/api/admin/waiting").json()["unread"] == 1
    # Nobody else's.
    assert mina.get(f"/api/me/chats/{row['id']}").status_code == 404
    assert mina.post(f"/api/me/chats/{row['id']}/messages", json={"text": "x"}).status_code == 404
    assert mina.get("/api/admin/chats").status_code == 403


def test_group_shows_a_newcomer_only_what_comes_after(db, people, told):
    (_, his), (person, sara), (other, mina) = people
    group = {"title": "صبح", "member_ids": [person.id], "members_write": False}
    row = his.post("/api/admin/chats/groups", json=group).json()
    his.post(f"/api/admin/chats/{row['id']}/messages", json={"text": "قدیمی"})
    assert mina.get(f"/api/me/chats/{row['id']}").status_code == 404
    his.put(f"/api/admin/chats/groups/{row['id']}",
            json=group | {"member_ids": [person.id, other.id]})
    his.post(f"/api/admin/chats/{row['id']}/messages", json={"text": "تازه"})
    seen = mina.get(f"/api/me/chats/{row['id']}").json()
    assert [m["text"] for m in seen["messages"]] == ["تازه"] and not seen["chat"]["can_write"]
    refused = sara.post(f"/api/me/chats/{row['id']}/messages", json={"text": "سلام"})
    assert refused.status_code == 409
    assert mina.post(f"/api/me/chats/{row['id']}/leave").is_success
    assert mina.get(f"/api/me/chats/{row['id']}").status_code == 404


def test_form_video_and_its_verdict(db, people, told):
    (_, his), (person, sara), (_, mina) = people
    row = his.post(f"/api/admin/chats/students/{person.id}").json()
    url = f"/api/me/chats/{row['id']}/files"
    sent = sara.post(url, files={"file": ("a.mp4", io.BytesIO(MP4), "video/mp4")},
                     data={"kind": "video", "exercise": "اسکات"}).json()["messages"][-1]
    assert sent["verdict"] == "WAITING" and sent["file"] == "video"
    file = f"/api/me/chats/{row['id']}/messages/{sent['id']}/file"
    answer = sara.get(file)
    assert answer.content == MP4 and answer.headers["x-content-type-options"] == "nosniff"
    assert mina.get(file).status_code == 404
    waiting = his.get("/api/admin/chats/forms").json()
    assert [w["student"] for w in waiting] == ["سارا"]
    his.post(f"/api/admin/chats/forms/{sent['id']}", json={"verdict": "FIX", "text": "زانو"})
    assert his.get("/api/admin/chats/forms").json() == []
    assert "زانو" in sara.get(f"/api/me/chats/{row['id']}").json()["messages"][-1]["text"]
    # Old videos go, and the message says so.
    db.expire_all()
    db.get(ChatMessage, sent["id"]).created_at = datetime.now(UTC) - timedelta(days=100)
    db.commit()
    assert chat.drop_old_videos(db) == 1
    assert sara.get(f"/api/me/chats/{row['id']}").json()["messages"][0]["gone"]
    assert sara.get(file).status_code == 404


def test_only_real_pictures_and_videos(db, people, told, monkeypatch):
    (_, his), (person, sara), _ = people
    row = his.post(f"/api/admin/chats/students/{person.id}").json()
    url = f"/api/me/chats/{row['id']}/files"
    page = {"file": ("a.mp4", io.BytesIO(b"<html><script>"), "video/mp4")}
    assert sara.post(url, files=page, data={"kind": "video"}).status_code == 422
    page = {"file": ("a.png", io.BytesIO(b"<svg onload=x>"), "image/png")}
    assert sara.post(url, files=page).status_code == 422
    picture = io.BytesIO()
    Image.new("RGB", (40, 60), "white").save(picture, "PNG")
    sent = sara.post(url, files={"file": ("a.png", picture.getvalue(), "image/png")})
    assert sent.json()["messages"][-1]["file"] == "photo"
    monkeypatch.setattr(chat, "MAX_VIDEO_MB", 0)
    big = {"file": ("a.mp4", io.BytesIO(MP4), "video/mp4")}
    assert sara.post(url, files=big, data={"kind": "video"}).status_code == 422
    assert not list(chat.folder().glob("*.mp4"))  # nothing half-written stays


def test_taking_back_and_flooding(db, people, told):
    (_, his), (person, sara), _ = people
    row = his.post(f"/api/admin/chats/students/{person.id}").json()
    base = f"/api/me/chats/{row['id']}/messages"
    sent = sara.post(base, json={"text": "اشتباه"}).json()["messages"][-1]
    theirs = his.post(f"/api/admin/chats/{row['id']}/messages", json={"text": "ok"}).json()
    assert sara.delete(f"{base}/{theirs['messages'][-1]['id']}").status_code == 409
    assert sara.delete(f"{base}/{sent['id']}").is_success
    seen = his.get(f"/api/admin/chats/{row['id']}").json()["messages"][0]
    assert seen["removed"] and seen["text"] is None
    codes = [sara.post(base, json={"text": "x"}).status_code for _ in range(25)]
    assert codes[-1] == 409
