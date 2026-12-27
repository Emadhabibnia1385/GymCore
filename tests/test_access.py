"""Who may open what, over every route there is: a new one is covered the day it is added.

A visitor gets only what is public, a student nothing of the coach's, and one student nothing
of another's, whatever id they try.
"""

import io
import re

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api.main import app
from app.core import clock
from app.core.config import get_settings
from app.models import Exercise, PaymentKind, WorkoutItem
from app.models.assistant import AssistantChat, AssistantSide
from app.models.workout import WorkoutSection
from app.services import (
    body,
    courses,
    packages,
    payments,
    persons,
    plans,
    web_auth,
    workouts,
)
from app.services import classes as classes_service

PUBLIC = {
    "/health", "/health/ready", "/api/brand", "/api/banners", "/api/avatars",
    "/api/auth/config", "/api/auth/logout",
    # Ways in: each checks what it is given.
    "/api/auth/telegram", "/api/auth/bot-login", "/api/auth/bot-login/status",
    "/api/auth/password", "/api/auth/register",
    "/api/welcome", "/api/welcome/check",
    # A coach signing up alone; 404 unless many coaches share the installation (test_platform.py).
    "/api/start", "/api/start/code", "/api/start/order",
    # A shared program's own secret address.
    "/api/shared/workouts/{code}", "/api/shared/workouts/{code}/exercises/{exercise_id}/image",
    # The result of one payment, by its own secret address: amount and reference only.
    "/api/pay/{token}",
    # Written to be read by strangers, and 404 until the coach opens it (test_coach_page.py).
    "/api/coach-page",
}
KEYED = "/api/site/"  # the coach's website, with its key; 503 while there is none

ROUTES = [
    (method.upper(), path)
    for path, methods in app.openapi()["paths"].items() for method in methods
    if method in ("get", "post", "put", "patch", "delete")
]


def _filled(path: str) -> str:
    return re.sub(r"\{\w+\}", "1", path)


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)


def _signed_in(db, person):
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, None))
    return api


def test_a_visitor_opens_nothing_that_is_not_public(db):
    visitor = TestClient(app)
    opened = {
        (method, path, status)
        for method, path in ROUTES if path not in PUBLIC
        if (status := visitor.request(method, _filled(path)).status_code) not in (
            (401, 403, 503) if path.startswith(KEYED) else (401,)
        )
    }
    assert not opened


def test_a_student_opens_nothing_of_the_coach(db):
    student = _signed_in(db, persons.create(db, name="سارا"))
    admin = [(method, path) for method, path in ROUTES if path.startswith("/api/admin")]
    assert len(admin) > 100
    opened = {
        (method, path, status) for method, path in admin
        if (status := student.request(method, _filled(path)).status_code) != 403
    }
    assert not opened


@pytest.fixture()
def sara(db):
    """A student with one of everything, and the ids of it."""
    person = persons.create(db, name="سارا")
    kind = classes_service.list_class_types(db, only_active=True)[0]
    course = courses.create(
        db, client_id=person.id, class_type_id=kind.id, sessions_total=12, tuition=1_000_000,
        start_date=clock.today(), weekdays="0", class_times="0@18:00",
    )
    payments.record(
        db, person.id, 400_000, PaymentKind.TUITION, clock.today(), course_id=course.id,
        notify=False,
    )
    measured = body.save_measurement(db, person.id, clock.today(), {"weight": 60})
    picture = io.BytesIO()
    Image.new("RGB", (40, 60), "white").save(picture, "PNG")
    body.set_photo(db, measured.id, 1, picture.getvalue())
    package = packages.create(db, "پکیج")
    item = packages.add_item(db, package.id, "text", title="متن", text="سلام")
    packages.assign(db, package.id, [person.id])
    workout = workouts.create(db, person.id, "روز اول")
    exercise = Exercise(name="Row")
    db.add(exercise)
    db.flush()
    workout.items.append(
        WorkoutItem(exercise_id=exercise.id, section=WorkoutSection.MAIN, sort_order=1)
    )
    db.commit()
    workouts.send(db, workout.id)
    program = plans.list_assignments(db, person_id=person.id)[0]
    chat = AssistantChat(person_id=person.id, side=AssistantSide.STUDENT, title="گفتگو")
    db.add(chat)
    db.commit()
    return person, {
        "course_id": course.id, "measurement_id": measured.id, "slot": 1,
        "package_id": package.id, "item_id": item.id, "workout_id": workout.id,
        "assignment_id": program.id, "chat_id": chat.id,
    }


def test_one_student_opens_nothing_of_another(db, sara):
    person, ids = sara
    owner, other = _signed_in(db, person), _signed_in(db, persons.create(db, name="مینا"))
    tried = 0
    for method, path in ROUTES:
        names = re.findall(r"\{(\w+)\}", path)
        if not path.startswith("/api/me/") or method != "GET" or not names:
            continue
        if not set(names) <= set(ids):
            assert path in ELSEWHERE, f"give {path} an example in `sara`"
            continue
        url = path.format(**ids)
        assert owner.get(url).status_code == 200, url  # the ids are real
        assert other.get(url).status_code in (403, 404), url
        tried += 1
    assert tried >= 5


# Read by their owner alone too, each with a test of its own.
ELSEWHERE = {
    "/api/me/nutrition/{plan_id}", "/api/me/nutrition/{plan_id}/pdf",  # test_nutrition.py
    # test_training.py, test_chat.py, test_onboarding.py
    "/api/me/training/{training_id}", "/api/me/chats/{talk_id}",
    "/api/me/chats/{talk_id}/messages/{message_id}/file",
    "/api/me/coach-page/samples/{sample_id}/{side}",  # test_coach_page.py
    "/api/me/contracts/{contract_id}", "/api/me/contracts/{contract_id}/pdf",
}


def test_one_student_changes_nothing_of_another(db, sara):
    _, ids = sara
    other = _signed_in(db, persons.create(db, name="مینا"))
    for method, path, sent in (
        ("POST", "/api/me/programs/{assignment_id}/send", None),
        ("POST", "/api/me/packages/{package_id}/items/{item_id}/send", None),
        ("PUT", "/api/me/workouts/{workout_id}/tick", {"item_id": 1, "done": True}),
        ("DELETE", "/api/me/assistant/chats/{chat_id}", None),
    ):
        assert other.request(method, path.format(**ids), json=sent).status_code in (403, 404), path
    picture = io.BytesIO()
    Image.new("RGB", (40, 60), "white").save(picture, "PNG")
    answer = other.post(
        "/api/me/payments/receipts", data={"course_id": ids["course_id"], "amount": 1000},
        files={"file": ("r.png", picture.getvalue(), "image/png")},
    )
    assert answer.status_code == 404
