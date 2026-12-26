"""The MCP server: both generations of the protocol, what each key sees, and who is refused."""

import json

import pytest
from fastapi.testclient import TestClient

from app.api import mcp, tools
from app.api.main import app
from app.copy import api_texts as T
from app.models import Person, Role
from app.services import api_keys, persons

MODERN = mcp.MODERN


@pytest.fixture()
def client(db):
    with TestClient(app) as client:
        yield client


@pytest.fixture()
def coach_key(db):
    person = Person(name="مربی نمونه", role=Role.COACH)
    db.add(person)
    db.commit()
    return lambda **more: api_keys.create(db, "k", person.id, **{"can_write": True, **more})[1]


def _post(client, key, body, **headers):
    given = {"Authorization": f"Bearer {key}", "Accept": "application/json, text/event-stream"}
    return client.post("/api/mcp", json=body, headers=given | headers)


def _rpc(method, params=None, call_id=1):
    return {"jsonrpc": "2.0", "id": call_id, "method": method, "params": params or {}}


def _call(client, key, tool, **arguments):
    answer = _post(client, key, _rpc("tools/call", {"name": tool, "arguments": arguments}))
    return answer.json()["result"]


def _modern(client, key, method, params=None, **headers):
    meta = {"io.modelcontextprotocol/protocolVersion": MODERN}
    given = {"MCP-Protocol-Version": MODERN, "Mcp-Method": method}
    if method == "tools/call":
        given["Mcp-Name"] = params["name"]
    return _post(client, key, _rpc(method, {**(params or {}), "_meta": meta}), **given | headers)


def test_the_older_protocol_opens_with_a_handshake(client, coach_key):
    key = coach_key()
    opened = _post(client, key, _rpc("initialize", {"protocolVersion": "2025-06-18"})).json()
    assert opened["result"]["protocolVersion"] == "2025-06-18"
    assert "مربی نمونه" in opened["result"]["instructions"]
    done = _post(client, key, {"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert done.status_code == 202 and done.content == b""
    assert _post(client, key, _rpc("ping")).json()["result"] == {}
    unknown = _post(client, key, _rpc("resources/list"))
    assert unknown.status_code == 200 and unknown.json()["error"]["code"] == -32601


def test_a_tool_runs_and_a_refusal_is_a_result(client, coach_key):
    key = coach_key()
    made = _call(client, key, "student_create", name="سارا")
    assert made["isError"] is False
    person_id = json.loads(made["content"][0]["text"])["id"]
    missing = _call(client, key, "admin_student", person_id=person_id + 1)
    assert missing["isError"] is True and missing["content"][0]["text"]
    wrong = _post(client, key, _rpc("tools/call", {"name": "nothing"})).json()
    assert wrong["error"]["code"] == -32602


def test_every_operation_can_be_found_and_run(client, coach_key):
    key = coach_key()
    listed = {tool["name"]: tool for tool in _post(client, key, _rpc("tools/list")).json()[
        "result"]["tools"]}
    assert len(listed) < 60  # a model reads them all at once
    assert listed["admin_students"]["annotations"]["readOnlyHint"] is True
    assert listed["tools_delete"]["annotations"]["destructiveHint"] is True
    assert "class_delete" not in listed
    found = json.loads(_call(client, key, "tools_find", query="حذف کلاس")["content"][0]["text"])
    assert found[0]["name"] == "class_delete" and found[0]["input_schema"]["required"]
    made = _call(client, key, "tools_run", name="class_create", arguments={"title": "پیلاتس"})
    class_id = json.loads(made["content"][0]["text"])["id"]
    gone = {"name": "class_delete", "arguments": {"class_id": class_id}}
    assert _call(client, key, "tools_run", **gone)["content"][0]["text"] == T.USE_DELETE.format(
        name="class_delete"
    )
    assert _call(client, key, "tools_delete", **gone)["isError"] is False


def test_a_reading_key_sees_and_does_no_writing(client, coach_key):
    key = coach_key(can_write=False)
    listed = _post(client, key, _rpc("tools/list")).json()["result"]["tools"]
    assert all(tool["annotations"]["readOnlyHint"] for tool in listed)
    assert not any(tool["annotations"]["destructiveHint"] for tool in listed)
    refused = _call(client, key, "tools_run", name="student_create", arguments={"name": "x"})
    assert refused["isError"] and refused["content"][0]["text"] == T.READ_ONLY


def test_a_students_key_sees_only_the_students_side(db, client):
    student = persons.create(db, "ورزشکار")
    _, key = api_keys.create(db, "k", student.id, can_write=True)
    names = {t["name"] for t in _post(client, key, _rpc("tools/list")).json()["result"]["tools"]}
    assert "me_home" in names and "admin_students" not in names
    assert _call(client, key, "me_home")["isError"] is False
    wrong = _call(client, key, "tools_run", name="admin_students")
    assert wrong["isError"] and wrong["content"][0]["text"] == T.UNKNOWN_TOOL.format(
        name="admin_students"
    )


def test_the_new_protocol_needs_no_handshake(client, coach_key):
    key = coach_key()
    found = _modern(client, key, "server/discover").json()["result"]
    assert MODERN in found["supportedVersions"] and found["resultType"] == "complete"
    assert found["cacheScope"] == "private" and found["ttlMs"] > 0
    assert _modern(client, key, "tools/list").json()["result"]["tools"]
    ran = _modern(client, key, "tools/call", {"name": "calendar", "arguments": {}})
    assert ran.json()["result"]["isError"] is False
    assert _modern(client, key, "initialize").status_code == 404


def test_the_new_protocol_refuses_headers_that_disagree(client, coach_key):
    key = coach_key()
    for headers in ({"Mcp-Method": "tools/call"}, {"MCP-Protocol-Version": "2025-11-25"}):
        wrong = _modern(client, key, "tools/list", **headers)
        assert wrong.status_code == 400 and wrong.json()["error"]["code"] == -32020
    wrong = _modern(client, key, "tools/call", {"name": "calendar"}, **{"Mcp-Name": "x"})
    assert wrong.json()["error"]["code"] == -32020
    meta = {"io.modelcontextprotocol/protocolVersion": "2030-01-01"}
    later = _post(
        client, key, _rpc("tools/list", {"_meta": meta}), **{"MCP-Protocol-Version": "2030-01-01"}
    )
    assert later.status_code == 400 and later.json()["error"]["data"]["supported"][0] == MODERN


def test_only_a_key_opens_it(db, client, coach_key):
    from app.api.web_deps import COOKIE
    from app.services import web_auth

    assert client.post("/api/mcp", json=_rpc("tools/list")).status_code == 401
    coach = db.query(Person).filter_by(name="مربی نمونه").first() or persons.create(db, "x")
    client.cookies.set(COOKIE, web_auth.start_session(db, coach, "111"))
    refused = client.post("/api/mcp", json=_rpc("tools/list"))
    assert refused.status_code == 401 and refused.headers["www-authenticate"] == "Bearer"
    assert client.get("/api/mcp").status_code == 405


def test_another_sites_page_is_turned_away(client, coach_key):
    key = coach_key()
    assert _post(client, key, _rpc("ping"), Origin="https://evil.example").status_code == 403
    assert _post(client, key, _rpc("ping"), Origin="http://testserver").status_code == 200
    assert _post(client, key, _rpc("ping"), Origin="vscode-webview://abc").status_code == 200


def test_nonsense_is_answered_in_the_protocol(client, coach_key):
    headers = {"Authorization": f"Bearer {coach_key()}"}
    broken = client.post("/api/mcp", content=b"{", headers=headers)
    assert broken.status_code == 400 and broken.json()["error"]["code"] == -32700
    assert client.post("/api/mcp", json=3, headers=headers).json()["error"]["code"] == -32600
    both = client.post(
        "/api/mcp", json=[_rpc("ping", call_id=1), _rpc("ping", call_id=2)], headers=headers
    )
    assert [one["id"] for one in both.json()] == [1, 2]


# --- keys in the panel, and the papers ---


def test_the_panel_makes_lists_and_takes_back_keys(db, client):
    from app.api.web_deps import COOKIE
    from app.services import web_auth

    coach = Person(name="مربی", role=Role.COACH)
    db.add(coach)
    db.commit()
    student = persons.create(db, "ورزشکار")
    client.cookies.set(COOKIE, web_auth.start_session(db, coach, "111"))
    made = client.post("/api/admin/api-keys", json={"name": "Claude", "days": 30})
    assert made.status_code == 200 and made.headers["cache-control"] == "no-store"
    theirs = client.post(
        "/api/admin/api-keys", json={"name": "app", "person_id": student.id, "can_write": True}
    ).json()
    assert client.post(
        "/api/admin/api-keys", json={"name": "x", "person_id": coach.id}
    ).status_code == 404
    rows = client.get("/api/admin/api-keys").json()
    assert [(row["name"], row["coach"], row["can_write"]) for row in rows] == [
        ("app", False, True), ("Claude", True, False)
    ]
    assert made.json()["key"] not in json.dumps(rows)
    with TestClient(app) as outside:
        bearer = {"Authorization": f"Bearer {theirs['key']}"}
        assert outside.get("/api/me/home", headers=bearer).status_code == 200
        assert outside.get("/api/admin/api-keys", headers=bearer).status_code == 403
        assert client.delete(f"/api/admin/api-keys/{theirs['id']}").status_code == 200
        assert outside.get("/api/me/home", headers=bearer).status_code == 401


def test_the_papers_are_for_those_inside_and_tell_only_their_side(db, client, coach_key):
    for path in ("/api/openapi.json", "/api/guide.md"):
        assert client.get(path).status_code == 401
    headers = {"Authorization": f"Bearer {coach_key(can_write=False)}"}
    spec = client.get("/api/openapi.json", headers=headers).json()
    assert spec["paths"]["/api/admin/students"]["post"]["summary"] == "ثبت ورزشکار جدید"
    assert not [path for path in spec["paths"] if "api-keys" in path or "/auth/pass" in path]
    text = json.dumps(spec)
    models = spec["components"]["schemas"]
    assert all(f'"#/components/schemas/{name}"' in text for name in models)
    guide = client.get("/api/guide.md", headers=headers).text
    assert all(f"`{tool.name}`" in guide for tool in tools.catalog("coach"))
    student = persons.create(db, "ورزشکار")
    _, key = api_keys.create(db, "k", student.id)
    theirs = client.get("/api/guide.md", headers={"Authorization": f"Bearer {key}"}).text
    assert "`me_home`" in theirs and "/api/admin/" not in theirs.split("## Operations")[1]
