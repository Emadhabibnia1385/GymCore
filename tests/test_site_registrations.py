"""Forms from a website: accounts, orders, the one-time bot link and the key that guards them."""

import io
import json
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api import web_site
from app.api.main import app
from app.copy import site_texts as S
from app.core import clock
from app.core.config import get_settings
from app.models import (
    BodyMeasurement,
    BodyProfile,
    FollowUp,
    Lead,
    PackageAssignment,
    Payment,
    PaymentKind,
    Person,
    Platform,
    Role,
    SiteRegistration,
    WebCredential,
    WebSession,
)
from app.services import body as body_service
from app.services import catalog, identities, packages, persons, web_accounts
from app.services import classes as classes_service
from app.services import courses as courses_service
from app.services import site_registrations as site_service
from tests.fakes import (
    callback_update,
    contact_update,
    last_text,
    make_dispatcher,
    message_update,
    register,
)

KEY = "k" * 40
PHONE = "09121112233"


@pytest.fixture()
def api(db, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "web_cookie_secure", False)
    monkeypatch.setattr(settings, "site_api_key", KEY)
    monkeypatch.setattr(settings, "bale_bot_username", "some_bale_bot")
    monkeypatch.setattr(settings, "app_base_url", "https://panel.example.com/")
    web_site.submissions.reset()
    web_accounts.failed_logins.reset()
    return TestClient(app)


def _form(**over):
    return {
        "version": 1, "mode": "live", "intent": "SIGNUP", "form_title": "فرم",
        "submitted_at": "2026-12-20T08:30:00Z",
        "person": {"name": "سارا", "phone": "+98 912 111 2233", "gender": "FEMALE",
                   "birth_date": "1374-01-23", "height_cm": 165, "goal": "سلامتی"},
        "measurement": {"weight": 60, "waist": 70, "hip": 9999, "unknown": 3},
        "answers": [{"label": "بیماری", "value": ["الف", "ب"]}],
        "files": [{"label": "عکس", "url": "https://site.example/x.zip"}],
        "order": {"product": "برنامه", "amount": 1_400_000}, **over,
    }


def _send(api, key="site-1", auth=KEY, **over):
    return api.post("/api/site/registrations", json=_form(**over), headers={
        "Authorization": f"Bearer {auth}", "Idempotency-Key": key})


def _token(res, field="telegram_url"):
    return res.json()[field].rsplit("rg_", 1)[1]


def _admin(db):
    owner = TestClient(app)
    from app.services import web_auth
    person = identities.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    owner.cookies.set("gc_session", web_auth.start_session(db, person, "111", "t"))
    return owner


def _login(res):
    client = TestClient(app)
    body = {k: res.json()[k] for k in ("username", "password")}
    assert client.post("/api/auth/password", json=body).status_code == 200
    return client


def _png():
    out = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(out, "PNG")
    return {"file": ("r.png", out.getvalue(), "image/png")}


def _course(db, person_id):
    kind = classes_service.list_class_types(db, only_active=True)[0]
    courses_service.create(
        db, client_id=person_id, class_type_id=kind.id, sessions_total=12, tuition=1,
        start_date=clock.today(), weekdays="0", class_times="0@18:00")


def test_the_key_guards_the_door(api, monkeypatch):
    assert _send(api, auth="wrong").status_code == 401
    monkeypatch.setattr(get_settings(), "site_api_key", "")
    assert _send(api, auth="").status_code == 503


def test_a_signup_makes_an_account_without_the_unproven_phone(db, api):
    res = _send(api)
    assert res.status_code == 201 and res.headers["cache-control"] == "no-store"
    body = res.json()
    assert body["login_url"] == "https://panel.example.com/login"
    assert body["bale_url"].startswith("https://ble.ir/some_bale_bot?start=rg_")
    _login(res)
    person = db.query(Person).filter(Person.name == "سارا").one()
    assert person.phone is None
    row = db.query(SiteRegistration).one()
    assert row.claimed_phone == PHONE
    # Neither secret is kept anywhere in the row.
    kept = " ".join(str(v) for v in vars(row).values())
    assert body["password"] not in kept and _token(res) not in kept
    profile = db.get(BodyProfile, person.id)
    assert profile.birth_date.isoformat() == "1995-04-12" and profile.height_cm == 165
    size = db.query(BodyMeasurement).one()
    assert (size.weight, size.waist, size.hip) == (60, 70, None)  # 9999 is left out, not fatal


def test_the_same_form_twice_is_one_account(db, api):
    _send(api)
    again = _send(api)
    assert again.status_code == 200 and again.json()["status"] == "received"
    assert again.json()["password"] is None
    assert db.query(WebCredential).count() == 1
    _send(api, mode="retry")
    _send(api, mode="retry")
    assert db.query(FollowUp).filter(FollowUp.note == S.FOLLOW_UNSEEN).count() == 1


def test_a_known_phone_changes_and_reveals_nothing_until_the_coach_agrees(db, api):
    real = persons.create(db, "سارای واقعی", PHONE)
    body = _send(api, intent="RENEWAL").json()
    assert body["status"] == "existing"
    assert body["username"] is None and body["password"] is None
    assert body["telegram_url"] == "https://t.me/" + get_settings().telegram_bot_username
    assert db.query(Person).filter(Person.name == "سارا").count() == 0
    assert db.query(BodyMeasurement).count() == 0
    assert site_service.orders_of(db, real.id) == []
    admin = _admin(db)
    row = admin.get("/api/admin/site-registrations?waiting=true").json()[0]
    assert row["person_id"] == real.id and row["confirmed"] is False
    url = f"/api/admin/site-registrations/{row['id']}"
    assert admin.post(f"{url}/approve", json={"amount": 5}).status_code == 409
    assert admin.post(f"{url}/accept").json()["person_name"] == "سارای واقعی"
    db.expire_all()
    assert db.query(BodyMeasurement).one().person_id == real.id
    assert len(site_service.orders_of(db, real.id)) == 1


def test_a_lead_is_followed_up_and_gets_no_account(db, api):
    res = _send(api, intent="LEAD", order=None, person={"phone": PHONE})
    assert res.json()["status"] == "received"
    assert db.query(Lead).one().phone == PHONE
    assert db.query(WebCredential).count() == 0
    assert _admin(db).get("/api/admin/site-registrations").json() == []


def test_an_import_is_silent_and_waits_for_the_coach(db, api):
    assert _send(api, mode="import").json()["status"] == "received"
    assert db.query(FollowUp).count() == 0 and db.query(WebCredential).count() == 0
    admin = _admin(db)
    row = admin.get("/api/admin/site-registrations").json()[0]
    assert row["imported"] and row["person_id"] is None
    assert admin.get("/api/admin/site-registrations?waiting=true").json() == []
    admin.post(f"/api/admin/site-registrations/{row['id']}/accept")
    db.expire_all()
    assert db.query(Person).filter(Person.phone == PHONE).one().name == "سارا"


@pytest.mark.parametrize("platform", [Platform.TELEGRAM, Platform.BALE])
def test_a_newcomer_shares_a_phone_then_the_link_goes_on(db, api, platform):
    res = _send(api)
    person_id = db.query(WebCredential).one().person_id
    token = _token(res, "bale_url" if platform == Platform.BALE else "telegram_url")
    _login(res)
    disp, client = make_dispatcher(platform)
    disp.handle_update(message_update(1, 700, 5001, f"/start rg_{token}"))
    disp.handle_update(contact_update(2, 700, 5001, PHONE))
    assert "سارا" in last_text(client)  # asked right after the phone, with no second tap
    disp.handle_update(callback_update(3, 700, 5001, f"sl:ok:{token}"))
    assert last_text(client) == S.LINKED
    db.expire_all()
    assert identities.find_person(db, platform, "5001").id == person_id
    assert db.get(Person, person_id).phone == PHONE
    assert db.query(BodyMeasurement).one().person_id == person_id  # nothing was lost
    # Coach rights are read from this column, so a Bale id must never be in it.
    expected = "5001" if platform == Platform.TELEGRAM else None
    assert db.query(WebSession).one().telegram_user_id == expected
    disp.handle_update(message_update(4, 700, 5001, f"/start rg_{token}"))
    assert last_text(client) == S.EXPIRED


def test_one_link_joins_both_messengers_once_each(db, api):
    token = _token(_send(api))
    for platform in (Platform.TELEGRAM, Platform.BALE):
        disp, client = make_dispatcher(platform)
        register(disp, 700, 5001, PHONE)
        disp.handle_update(callback_update(2, 700, 5001, f"sl:ok:{token}"))
        assert last_text(client) == S.LINKED
    assert db.query(Person).filter(Person.phone == PHONE).count() == 1


def test_refusing_uses_the_link_up(db, api):
    token = _token(_send(api))
    disp, client = make_dispatcher()
    register(disp, 700, 5001)
    disp.handle_update(callback_update(2, 700, 5001, f"sl:no:{token}"))
    assert last_text(client) == S.REFUSED
    disp.handle_update(callback_update(3, 700, 5001, f"sl:ok:{token}"))
    assert last_text(client) == S.EXPIRED


def test_an_old_link_is_dead(db, api):
    token = _token(_send(api))
    db.query(SiteRegistration).update({"link_expires_at": site_service._now()})
    db.commit()
    assert site_service.pending_link(db, token, Platform.TELEGRAM) is None


@pytest.mark.parametrize("story", ["course", "sizes"])
def test_a_student_with_a_story_is_left_to_the_coach(db, api, story):
    token = _token(_send(api))
    disp, client = make_dispatcher()
    register(disp, 700, 5001, "09350000000")
    old = identities.find_person(db, Platform.TELEGRAM, "5001").id
    if story == "course":
        _course(db, old)
    else:  # joining used to delete an account that only had measurements
        body_service.save_measurement(db, old, clock.today(), {"weight": 80})
    disp.handle_update(callback_update(2, 700, 5001, f"sl:ok:{token}"))
    assert last_text(client) == S.NEEDS_COACH
    db.expire_all()
    assert identities.find_person(db, Platform.TELEGRAM, "5001").id == old
    assert db.query(FollowUp).filter(FollowUp.note == S.FOLLOW_LINK).count() == 1


def test_a_receipt_is_sent_reviewed_and_paid_once(db, api):
    res = _send(api)
    me, admin = _login(res), _admin(db)
    order = me.get("/api/me/orders").json()["rows"][0]
    assert order["amount"] == 1_400_000 and order["status"] == "PENDING"
    sent = me.post(f"/api/me/orders/{order['id']}/receipt", files=_png())
    assert sent.json()["rows"][0]["status"] == "RECEIPT_SENT"
    url = f"/api/admin/site-registrations/{order['id']}"
    assert admin.get(f"{url}/receipt").headers["content-type"] == "image/webp"
    assert me.get(f"{url}/receipt").status_code == 403
    assert admin.post(f"{url}/reject", json={"reason": " "}).status_code == 422
    admin.post(f"{url}/reject", json={"reason": "ناخوانا"})
    assert me.get("/api/me/orders").json()["rows"][0]["reject_reason"] == "ناخوانا"
    me.post(f"/api/me/orders/{order['id']}/receipt", files=_png())

    package = packages.create(db, "دوره", None)
    body = {"amount": 1_400_000, "package_id": package.id}
    assert admin.post(f"{url}/approve", json=body).status_code == 422  # empty: nothing is taken
    assert db.query(Payment).count() == 0
    packages.add_item(db, package.id, kind="text", text="سلام")
    assert admin.post(f"{url}/approve", json=body).json()["order_status"] == "APPROVED"
    assert admin.post(f"{url}/approve", json=body).status_code == 409
    assert db.query(Payment).one().amount == 1_400_000
    assert db.query(PackageAssignment).count() == 1
    assert me.post(f"/api/me/orders/{order['id']}/receipt", files=_png()).status_code == 409
    # The next order of the same product suggests the same package.
    _send(api, key="site-2", person={"name": "مینا", "phone": "09350000001"})
    newest = admin.get("/api/admin/site-registrations").json()[0]["id"]
    assert admin.get(f"/api/admin/site-registrations/{newest}").json()["package_id"] == package.id


def test_an_order_belongs_to_one_student(db, api):
    _send(api)
    other = _login(_send(api, key="site-2", person={"name": "مینا", "phone": "09350000001"}))
    first = db.query(SiteRegistration).order_by(SiteRegistration.id).first().id
    assert other.post(f"/api/me/orders/{first}/receipt", files=_png()).status_code == 404


def test_deleting_a_student_takes_the_form_and_the_receipt(db, api):
    res = _send(api)
    me = _login(res)
    order = me.get("/api/me/orders").json()["rows"][0]["id"]
    me.post(f"/api/me/orders/{order}/receipt", files=_png())
    path = site_service.receipt_path(db.query(SiteRegistration).one())
    persons.delete(db, db.query(WebCredential).one().person_id)
    assert db.query(SiteRegistration).count() == 0 and not path.exists()


def test_old_forms_of_one_person_join_one_student_and_keep_newer_facts(db, api):
    old = {"name": "سارا", "phone": PHONE, "height_cm": 150, "birth_date": "1374-13-45"}
    _send(api, key="old-1", mode="import", person=old)
    _send(api, key="old-2", mode="import", person={**old, "height_cm": 160})
    admin = _admin(db)
    first, second = admin.get("/api/admin/site-registrations").json()
    admin.post(f"/api/admin/site-registrations/{first['id']}/accept")
    url = f"/api/admin/site-registrations/{second['id']}"
    assert admin.get(url).json()["person_name"] == "سارا"  # told before it is joined
    assert admin.post(f"{url}/accept").status_code == 200
    db.expire_all()
    person = db.query(Person).filter(Person.phone == PHONE).one()
    profile = db.get(BodyProfile, person.id)
    assert profile.height_cm == 160 and profile.birth_date is None
    assert db.query(BodyMeasurement).count() == 2


def test_an_old_lead_is_kept_without_a_task_for_today(db, api):
    _send(api, intent="LEAD", mode="import", order=None)
    assert db.query(Lead).count() == 1 and db.query(FollowUp).count() == 0


def _rows(admin):
    return admin.get("/api/admin/site-registrations").json()


def test_ordering_twice_from_the_website_is_not_two_students(db, api):
    _send(api)
    second = _send(api, key="site-2", intent="RENEWAL")
    assert second.json()["status"] == "existing" and second.json()["password"] is None
    assert db.query(Person).filter(Person.name == "سارا").count() == 1
    admin = _admin(db)
    newest = _rows(admin)[0]
    assert not newest["confirmed"]
    joined = admin.post(f"/api/admin/site-registrations/{newest['id']}/accept").json()
    assert joined["confirmed"] and joined["person_id"] == _rows(admin)[1]["person_id"]


def test_approving_opens_the_online_course_it_paid_for_and_keeps_the_phone(db, api):
    product = catalog.save_product(db, None, "برنامه", 1_400_000, days=30)
    admin = _admin(db)
    for key in ("site-1", "site-2"):  # the second one is a renewal, before the first ends
        _send(api, key=key)
        row = _rows(admin)[0]
        url = f"/api/admin/site-registrations/{row['id']}"
        if not row["confirmed"]:
            admin.post(f"{url}/accept")
        assert admin.get(url).json()["days"] == product.days == 30
        done = admin.post(f"{url}/approve", json={"amount": 1_000_000, "days": 30})
        assert done.json()["order_status"] == "APPROVED"
    person = db.query(Person).filter(Person.phone == PHONE).one()
    later, first = courses_service.list_courses(db, client_id=person.id)
    if first.start_date > later.start_date:
        first, later = later, first
    assert (first.end_date - first.start_date).days == 30
    assert later.start_date == first.end_date + timedelta(days=1)
    paid = db.query(Payment).all()
    assert {p.course_id for p in paid} == {first.id, later.id}
    assert all(p.kind == PaymentKind.TUITION and p.amount == 1_000_000 for p in paid)


def test_the_coach_joins_a_made_account_to_a_student_he_has(db, api):
    real = persons.create(db, "سارا احمدی", "09350000009")
    db.add(BodyProfile(person_id=real.id, height_cm=170))
    db.commit()
    web_accounts.set_credentials(db, real.id, "sara_real", "a-good-password-1")
    made = _send(api)
    admin = _admin(db)
    row = _rows(admin)[0]
    url = f"/api/admin/site-registrations/{row['id']}"
    done = admin.post(f"{url}/join", json={"person_id": real.id})
    assert done.status_code == 200 and done.json()["person_id"] == real.id
    db.expire_all()
    assert db.get(Person, row["person_id"]) is None
    profile = db.get(BodyProfile, real.id)
    assert profile.height_cm == 170 and profile.birth_date is not None  # hers wins, gaps filled
    assert db.query(BodyMeasurement).one().person_id == real.id
    assert db.query(WebCredential).one().username == "sara_real"
    assert api.post("/api/auth/password", json={
        k: made.json()[k] for k in ("username", "password")}).status_code == 401
    # Once only: her file is not an account a form made.
    other = persons.create(db, "مینا")
    assert admin.post(f"{url}/join", json={"person_id": other.id}).status_code == 409


def test_a_form_is_joined_to_the_student_the_coach_picks_but_never_to_staff(db, api):
    persons.create(db, "سارا", PHONE)
    _send(api)
    admin = _admin(db)
    url = f"/api/admin/site-registrations/{_rows(admin)[0]['id']}"
    coach = identities.find_person(db, Platform.TELEGRAM, "111")
    coach.role = Role.COACH
    db.commit()
    assert admin.post(f"{url}/accept", json={"person_id": coach.id}).status_code == 409
    other = persons.create(db, "مینا")
    assert admin.post(f"{url}/accept", json={"person_id": other.id}).json()["person_id"] == other.id


def test_the_coach_hears_of_a_new_form_but_not_of_an_old_one(db, api, monkeypatch):
    heard = []
    monkeypatch.setattr(site_service.notifications, "notify_owner", heard.append)
    _send(api, key="old", mode="import")
    assert heard == []
    _send(api, key="site-1", person={"name": "مینا", "phone": "09350000001"})
    _send(api, key="site-2", intent="LEAD", order=None)
    assert S.ARRIVED_NEW in heard[0] and "مینا" in heard[0]
    assert S.ARRIVED_LEAD in heard[1]


def test_an_invalid_phone_is_kept_for_the_coach_to_read(api, db):
    assert _send(api, person={"name": "سارا", "phone": "912-12"}).status_code == 201
    row = db.query(SiteRegistration).one()
    assert row.claimed_phone is None
    answers = json.loads(row.payload)["answers"]
    assert answers[0] == {"label": S.INVALID_PHONE, "value": "912-12"} and len(answers) == 2


def test_a_lead_with_an_invalid_phone_still_tells_the_coach_what_was_typed(api, db, monkeypatch):
    heard = []
    monkeypatch.setattr(site_service.notifications, "notify_owner", heard.append)
    _send(api, intent="LEAD", order=None, person={"name": "سارا", "phone": "912-12"})
    assert "912-12" in db.query(FollowUp).one().note and "912-12" in heard[0]
