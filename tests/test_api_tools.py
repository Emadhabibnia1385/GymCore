"""The operations agents call, and the keys they call them with."""

import json

import pytest
from fastapi.testclient import TestClient

from app.api import tools
from app.api.main import app
from app.api.tools import Actor
from app.copy import api_texts as T
from app.models import ApiKey, ChannelIdentity, Person, Platform, Role
from app.services import api_keys, person_merge, persons


@pytest.fixture()
def coach(db):
    person = Person(name="مربی", role=Role.COACH)
    person.identities.append(ChannelIdentity(platform=Platform.TELEGRAM, platform_user_id="111"))
    db.add(person)
    db.commit()
    return Actor(person.id, "111")


def _run(name, actor, /, **arguments):
    result = tools.run(name, arguments, actor)
    return result, json.loads(result.text) if result.ok and result.text[:1] in "[{" else None


def _bearer(key):
    return {"Authorization": f"Bearer {key}"}


# --- the list ---


@pytest.mark.parametrize("side", ["coach", "student"])
def test_every_operation_has_a_persian_name_and_words_for_the_agent(side):
    for tool in tools.catalog(side):
        assert any("آ" <= letter <= "ی" for letter in tool.title), tool.name
        assert tool.description, tool.name


def test_the_words_belong_to_operations_that_exist():
    names = {tool.name for side in ("coach", "student") for tool in tools.catalog(side)}
    assert not T.OPERATIONS.keys() - names
    assert not (tools.CORE | tools.OUTSIDE_WORDS) - names


def test_ways_in_secrets_and_files_are_not_operations():
    names = {tool.name for side in ("coach", "student") for tool in tools.catalog(side)}
    assert not names & {
        "auth_password_set", "auth_telegram_link", "site_new_key", "site_remove_key",
        "workout_pdf", "exercise_image_set", "foods_table",
    }
    assert not [name for name in names if "api_key" in name]


def test_a_field_called_title_survives_and_references_are_filled_in():
    schema = tools.get("workout_save").input_schema
    assert "title" in schema["properties"] and "workout_id" in schema["required"]
    assert "$ref" not in json.dumps(schema)


def test_search_speaks_persian_and_english():
    assert "nutrition_save" in [tool.name for tool in tools.search("ساخت برنامه غذایی")]
    assert tools.search("attendance record")[0].name == "attendance_record"
    assert tools.search("  ") == []


# --- running ---


def test_an_operation_runs_through_its_own_route(coach):
    result, made = _run("student_create", coach, name="رضا", phone="09121234567")
    assert result.ok
    _, profile = _run("admin_student", coach, person_id=made["id"])
    assert profile["name"] == "رضا"
    _, found = _run("admin_students", coach, q="رضا")
    assert "رضا" in json.dumps(found, ensure_ascii=False)


def test_refusals_come_back_in_words(coach):
    assert tools.run("nothing", {}, coach) == tools.Result(
        False, T.UNKNOWN_TOOL.format(name="nothing")
    )
    assert "person_id" in tools.run("admin_student", {}, coach).text
    assert "colour" in tools.run("student_create", {"name": "x", "colour": 1}, coach).text
    assert "amount" in tools.run(
        "payment_record", {"person_id": 1, "amount": "x", "kind": "OTHER", "paid_at": "x"}, coach
    ).text
    missing = tools.run("admin_student", {"person_id": 999}, coach)
    assert not missing.ok and missing.text


def test_a_student_never_reaches_the_coachs_operations(db):
    student = persons.create(db, "ورزشکار")
    result = tools.run("admin_students", {}, Actor(student.id))
    assert not result.ok
    assert tools.run("me_home", {}, Actor(student.id), "student").ok


def test_a_reader_reads_and_computes_but_writes_nothing(db, coach):
    reader = Actor(coach.person_id, "111", can_write=False)
    assert tools.run("admin_students", {}, reader).ok
    assert tools.run("student_create", {"name": "x"}, reader).text == T.READ_ONLY
    day = {"activity": 1.4, "change": -20, "protein": 2, "fat": 25}
    assert tools.run(
        "nutrition_preview",
        {"gender": "MALE", "age": 30, "height_cm": 180, "weight": 80, "training": day}, reader,
    ).ok


def test_a_long_list_keeps_its_first_rows_and_says_so(monkeypatch):
    monkeypatch.setattr(tools, "MAX_CHARS", 100)
    cut = json.loads(tools._fit(json.dumps([{"n": n} for n in range(200)])))
    assert cut["total"] == 200 and 0 < cut["shown"] < 200 and cut["rows"][0] == {"n": 0}


# --- keys ---


def test_a_key_is_shown_once_and_kept_as_a_hash(db, coach):
    row, key = api_keys.create(db, " Claude  Code ", coach.person_id, "111", can_write=True)
    assert row.name == "Claude Code" and key.endswith(row.hint)
    assert key not in {row.token_hash, row.hint, row.name}
    with TestClient(app) as client:
        assert client.get("/api/admin/students", headers=_bearer(key)).status_code == 200
        made = client.post("/api/admin/students", json={"name": "x"}, headers=_bearer(key))
        assert made.status_code == 200
        api_keys.delete(db, row.id)
        assert client.get("/api/admin/students", headers=_bearer(key)).status_code == 401


def test_a_bad_key_is_refused_even_beside_a_good_cookie(db, coach):
    from app.api.web_deps import COOKIE
    from app.services import web_auth

    with TestClient(app) as client:
        person = db.get(Person, coach.person_id)
        client.cookies.set(COOKIE, web_auth.start_session(db, person, "111"))
        assert client.get("/api/admin/students").status_code == 200
        refused = client.get("/api/admin/students", headers=_bearer("gck_wrong"))
        assert refused.status_code == 401
        assert refused.headers["www-authenticate"] == "Bearer"


def test_an_expired_key_and_one_of_a_switched_off_person_are_dead(db, coach):
    from datetime import UTC, datetime, timedelta

    row, key = api_keys.create(db, "k", coach.person_id, "111", days=1)
    assert api_keys.resolve(db, key)
    row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    assert api_keys.resolve(db, key) is None
    student = persons.create(db, "ورزشکار")
    _, theirs = api_keys.create(db, "k", student.id)
    persons.update(db, student.id, is_active=False)
    assert api_keys.resolve(db, theirs) is None


def test_no_key_reaches_ways_in_or_keys(db, coach):
    _, key = api_keys.create(db, "k", coach.person_id, "111", can_write=True)
    with TestClient(app) as client:
        for path in ("/api/admin/site-connection/key", "/api/auth/password/set"):
            body = {"username": "someone", "password": "long-enough-1"}
            answer = client.post(path, json=body, headers=_bearer(key))
            assert answer.status_code == 403 and answer.json()["detail"] == T.PEOPLE_ONLY
        assert client.get("/api/auth/me", headers=_bearer(key)).status_code == 200


def test_a_students_key_goes_with_the_student_and_never_becomes_the_coachs(db, coach):
    gone = persons.create(db, "ورزشکار")
    api_keys.create(db, "k", gone.id)
    persons.delete(db, gone.id)
    assert db.query(ApiKey).count() == 0
    double = persons.create(db, "خود مربی")
    api_keys.create(db, "k", double.id)
    person_merge.merge(db, coach.person_id, double.id, apply=True)
    assert db.query(ApiKey).count() == 0


def test_search_knows_the_other_word_for_an_athlete():
    said, ours = tools.search("ثبت شاگرد"), tools.search("ثبت ورزشکار")
    assert said and [tool.name for tool in said] == [tool.name for tool in ours]
