"""What the tests of the athlete's side share: signed-in people and a small program."""

from fastapi.testclient import TestClient

from app.api.main import app
from app.models import (
    ChannelIdentity,
    Exercise,
    Platform,
    Role,
    WorkoutItem,
    WorkoutSection,
    WorkoutSet,
)
from app.services import persons, web_auth, workouts


def signed_in(db, person):
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, None))
    return api


def coach(db):
    person = persons.create(db, name="مربی", role=Role.ADMIN)
    db.add(ChannelIdentity(person_id=person.id, platform=Platform.TELEGRAM, platform_user_id="111"))
    db.commit()
    return person, signed_in(db, person)


def athlete(db, name="سارا"):
    person = persons.create(db, name=name)
    return person, signed_in(db, person)


def program(db, person, sets="2", reps="8", weight="60", rest="90"):
    """A sent workout with one squat."""
    workout = workouts.create(db, person.id, "روز پا")
    exercise = Exercise(name="اسکات")
    db.add(exercise)
    db.flush()
    item = WorkoutItem(exercise_id=exercise.id, section=WorkoutSection.MAIN, sort_order=1)
    item.sets.append(WorkoutSet(sets=sets, reps=reps, weight=weight, rest=rest, sort_order=1))
    workout.items.append(item)
    db.commit()
    workouts.send(db, workout.id)
    return workout, item, exercise
