"""Joining two records of the same human."""

from datetime import date

import pytest

from app.core.exceptions import ConflictError
from app.models import (
    BodyMeasurement,
    BodyProfile,
    Payment,
    Person,
    PersonNote,
    Platform,
    Role,
    WebCredential,
)
from app.services import auth, identities, person_merge, web_auth
from app.services import persons as persons_service


def _pair(db):
    coach = persons_service.create(db, name="Coach", role=Role.COACH)
    identities.link_identity(db, coach.id, Platform.TELEGRAM, "111")
    extra = persons_service.create(db, name="مربی", phone="09121111111", note="یادداشت")
    identities.link_identity(db, extra.id, Platform.BALE, "900")
    db.add_all([
        Payment(person_id=extra.id, amount=5000, paid_at=date(2026, 1, 1)),
        BodyMeasurement(person_id=extra.id, measured_on=date(2026, 1, 1), weight=80),
    ])
    db.commit()
    return coach.id, extra.id


def test_everything_moves_and_the_role_covers_the_new_account(db):
    keep, extra = _pair(db)
    assert not auth.is_admin(db, Platform.BALE, "900")
    moved = person_merge.merge(db, keep, extra, apply=True)
    assert moved == {"channel_identities": 1, "payments": 1, "body_measurements": 1}
    person = db.query(Person).one()
    assert (person.id, person.name, person.role) == (keep, "Coach", Role.COACH)
    assert (person.phone, person.note) == ("09121111111", "یادداشت")
    assert {i.platform_user_id for i in person.identities} == {"111", "900"}
    assert db.query(Payment).one().amount == 5000
    assert auth.is_admin(db, Platform.BALE, "900")


def test_a_trial_changes_nothing(db):
    keep, extra = _pair(db)
    assert person_merge.merge(db, keep, extra)["payments"] == 1
    assert db.query(Person).count() == 2 and db.query(Payment).one().person_id == extra
    assert db.get(Person, extra).phone == "09121111111" and db.get(Person, keep).phone is None


def test_what_would_be_lost_is_refused(db):
    keep, extra = _pair(db)
    with pytest.raises(ConflictError):
        person_merge.merge(db, extra, keep, apply=True)  # a coach into a student
    with pytest.raises(ConflictError):
        person_merge.merge(db, keep, keep, apply=True)
    db.add_all([BodyProfile(person_id=keep), BodyProfile(person_id=extra)])
    db.commit()
    with pytest.raises(ConflictError):
        person_merge.merge(db, keep, extra, apply=True)
    assert db.query(Person).count() == 2 and db.get(Person, extra).phone == "09121111111"
    persons_service.update(db, keep, phone="09122222222", phone2="09123333333")
    with pytest.raises(ConflictError):
        person_merge.merge(db, keep, extra, apply=True)


def test_a_deleted_person_leaves_no_way_in(db):
    person = persons_service.create(db, name="رفتنی")
    token = web_auth.start_session(db, person, None)
    db.add_all([
        WebCredential(person_id=person.id, username="gone", password_hash="x"),
        PersonNote(person_id=person.id, text="n"),
    ])
    db.commit()
    persons_service.delete(db, person.id)
    assert web_auth.resolve_session(db, token) is None
    assert db.query(WebCredential).count() == 0 and db.query(PersonNote).count() == 0
