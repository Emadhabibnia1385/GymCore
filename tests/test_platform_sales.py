"""Selling the platform: the order form, the list of people it is sold to, what it earns, and a
panel that is only the platform's."""

from datetime import date, timedelta

import pytest
import sqlalchemy as sa
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.main import app
from app.core import clock
from app.core.config import base_settings
from app.models import Person, Role
from app.notifications import worker
from app.platform import db as platform_db
from app.platform import income, leads, provision
from app.platform import owner as platform_owner
from app.platform.models import Account, Lead, Payment, PaymentState, Period, PeriodKind
from app.services import notifications
from tests.test_platform import (
    DOMAIN,
    ME,
    _add,
    _join,
    _open_doors,
    _plan,
    _stranger,
    owner,  # noqa: F401
)

ASK = {
    "name": "کاوه نمونه", "phone": "۰۹۱۲۰۰۰۰۰۰۹", "business": "باشگاه نمونه", "city": "شیراز",
    "kind": "GYM", "size": "UP_TO_50", "source": "INSTAGRAM", "wants": "حضور و غیاب",
}


def _rows(api):
    return api.get("/api/platform/leads").json()["rows"]


@pytest.fixture()
def told(monkeypatch):
    said = []
    monkeypatch.setattr(notifications, "notify_owner", said.append)
    return said


# --- the order form ---


def test_an_order_waits_for_the_owner_also_while_sign_up_is_closed(owner, told):  # noqa: F811
    guest = _stranger()
    offer = guest.get("/api/start").json()
    assert not offer["open"] and "OWNER" not in [c["id"] for c in offer["sources"]]
    assert guest.post("/api/start/order", json=ASK).status_code == 201
    row = _rows(owner)[0]
    assert (row["phone"], row["stage"], row["business"], row["coach_id"]) == (
        "09120000009", "NEW", "باشگاه نمونه", None)
    assert "09120000009" in told[0] and "شیراز" in told[0]
    assert owner.get("/api/platform/waiting").json() == {"leads": 1, "payments": 0}
    for wrong in ({"phone": "123"}, {"name": " "}, {"kind": "X"}, {"source": "OWNER"}):
        assert guest.post("/api/start/order", json={**ASK, **wrong}).status_code == 422
    assert guest.get("/api/platform/leads").status_code == 401


def test_a_stranger_with_the_same_number_changes_nothing_known(owner, told):  # noqa: F811
    guest = _stranger()
    guest.post("/api/start/order", json={**ASK, "city": ""})
    row = _rows(owner)[0]
    owner.put(f"/api/platform/leads/{row['id']}", json={
        **ASK, "stage": "LOST", "lost_reason": "گران بود", "follow_up_on": "2030-01-01"})
    assert _rows(owner)[0]["follow_up_on"] is None  # nobody calls who said no
    guest.post("/api/start/order", json={**ASK, "name": "دیگری", "business": "چیز دیگر"})
    rows = _rows(owner)
    assert len(rows) == 1 and rows[0]["name"] == "کاوه نمونه"
    assert rows[0]["business"] == "باشگاه نمونه" and "چیز دیگر" in rows[0]["notes"][0]["text"]
    assert rows[0]["stage"] == "NEW" and rows[0]["lost_reason"] is None


def test_orders_are_not_endless(owner, monkeypatch):  # noqa: F811
    monkeypatch.setattr(leads, "_A_DAY", 1)
    guest = _stranger()
    assert guest.post("/api/start/order", json=ASK).status_code == 201
    again = {**ASK, "phone": "09120000010"}
    assert guest.post("/api/start/order", json=again).status_code == 409


def test_signing_up_keeps_what_was_written(owner, told):  # noqa: F811
    _open_doors(owner)
    guest = _stranger()
    guest.post("/api/start/order", json={**ASK, "phone": ME["phone"]})
    made = guest.post("/api/start", json={**ASK, **ME, "city": "تهران"})
    assert made.status_code == 201, made.text
    rows = _rows(owner)
    assert len(rows) == 1 and rows[0]["coach_id"] and rows[0]["stage"] == "TRIAL"
    assert rows[0]["size"] == "UP_TO_50" and rows[0]["name"] == ME["name"]
    api = _join({"invite": made.json()["url"]}, "nazanin")
    assert api.get("/api/platform/leads").status_code == 403
    assert api.get("/api/platform/income").status_code == 403


# --- the owner's list ---


def test_from_a_call_to_a_panel(owner, told, monkeypatch):  # noqa: F811
    today = clock.today().isoformat()
    made = owner.post("/api/platform/leads", json={**ASK, "source": "FRIEND"})
    assert made.status_code == 201, made.text
    lead_id = made.json()["id"]
    note = owner.post(f"/api/platform/leads/{lead_id}/notes", json={"text": "زنگ زدم"})
    assert note.status_code == 201
    assert _rows(owner)[0]["stage"] == "TALKING"
    assert owner.get("/api/platform/waiting").json()["leads"] == 0
    owner.put(f"/api/platform/leads/{lead_id}", json={
        **ASK, "stage": "TALKING", "follow_up_on": today})
    assert _rows(owner)[0]["is_due"]
    assert owner.get("/api/platform/waiting").json()["leads"] == 1
    # Said once, in the morning.
    now = clock.local_now()
    monkeypatch.setattr(worker.clock, "local_now", lambda *_: now.replace(hour=3))
    worker.remind_of_calls()
    assert not told
    monkeypatch.setattr(worker.clock, "local_now", lambda *_: now.replace(hour=10))
    worker.remind_of_calls()
    worker.remind_of_calls()
    assert len(told) == 1 and "کاوه نمونه" in told[0]
    coach = owner.post("/api/platform/coaches", json={
        "name": "کاوه", "slug": "kaveh", "phone": "09120000009", "lead_id": lead_id})
    assert coach.status_code == 201, coach.text
    row = _rows(owner)[0]
    assert (row["coach_id"], row["stage"], row["name"]) == (coach.json()["id"], "TRIAL", "کاوه")
    assert owner.delete(f"/api/platform/leads/{lead_id}").status_code == 409
    assert owner.post("/api/platform/coaches", json={
        "name": "x", "slug": "again", "lead_id": lead_id}).status_code == 409


def test_a_wrong_order_is_removed_with_its_notes(owner):  # noqa: F811
    lead_id = owner.post("/api/platform/leads", json=ASK).json()["id"]
    owner.post(f"/api/platform/leads/{lead_id}/notes", json={"text": "شوخی بود"})
    assert owner.delete(f"/api/platform/leads/{lead_id}").status_code == 200
    assert _rows(owner) == []
    assert owner.delete(f"/api/platform/leads/{lead_id}").status_code == 404


# --- what it earns ---


def _paid(workspace_name, amount, starts_on, days=30, paid_on=None):
    with platform_db.platform_scope() as db:
        account = db.scalar(select(Account).where(Account.name == workspace_name))
        payment = Payment(
            account_id=account.id, plan_id=1, title="ماهانه", amount=amount, days=days,
            athletes=None, method="manual", state=PaymentState.APPROVED,
            decided_at=clock.local_now().replace(tzinfo=None) - timedelta(
                days=(clock.today() - (paid_on or starts_on)).days),
        )
        db.add(payment)
        db.flush()
        db.add(Period(
            account_id=account.id, payment_id=payment.id, kind=PeriodKind.PAID, title="ماهانه",
            starts_on=starts_on, ends_on=starts_on + timedelta(days=days - 1), athletes=None))


def _forget_trial(name, ended_on):
    with platform_db.platform_scope() as db:
        account = db.scalar(select(Account).where(Account.name == name))
        for period in account.periods:
            if period.kind == PeriodKind.TRIAL:
                period.starts_on, period.ends_on = ended_on - timedelta(days=13), ended_on


def test_the_figures_of_the_business(owner):  # noqa: F811
    _plan(owner, price=999_000)
    today = clock.today()
    for name, slug in (("الف", "aaa"), ("ب", "bbb"), ("ج", "ccc"), ("د", "ddd")):
        _add(owner, name, slug)
        _forget_trial(name, today - timedelta(days=60))
    _paid("الف", 999_000, today - timedelta(days=20))  # 9 days to go
    _paid("ب", 9_000_000, today - timedelta(days=5), days=300)  # ten months at once
    _paid("ج", 999_000, today - timedelta(days=45))  # paid a month ago, and left
    # «د» tried it and never paid; «ه» is trying it now.
    _add(owner, "ه", "eee")
    seen = owner.get("/api/platform/income").json()
    assert (seen["paying"], seen["monthly"]) == (2, 999_000 + 900_000)
    assert seen["total"] == 999_000 * 2 + 9_000_000
    assert sum(m["income"] for m in seen["months"]) == seen["total"] and len(seen["months"]) == 12
    assert (seen["tried"], seen["converted"]) == (4, 3)
    assert (seen["before"], seen["lost"]) == (1, 1)
    assert seen["expected"] == 999_000
    assert [(r["name"], r["days_left"]) for r in seen["renewals"]] == [("الف", 9)]
    stages = {row["name"]: row["stage"] for row in _rows(owner)}
    assert stages == {
        "الف": "CUSTOMER", "ب": "CUSTOMER", "ج": "ENDED", "د": "ENDED", "ه": "TRIAL"}


def test_who_paid_before_the_trial_ended_is_a_customer(owner):  # noqa: F811
    _plan(owner)
    _add(owner, "آرش", "arash")
    _paid("آرش", 999_000, clock.today() + timedelta(days=10), paid_on=clock.today())
    seen = owner.get("/api/platform/income").json()
    assert (seen["paying"], seen["monthly"], seen["converted"], seen["tried"]) == (1, 999_000, 1, 1)


def test_the_last_twelve_months_cross_the_new_year():
    months = income._months([], date(2026, 4, 1))  # 12 Farvardin 1405
    assert (months[0].key, months[-1].key) == ("1404-02", "1405-01")


# --- a panel that is only the platform's ---


@pytest.fixture()
def alone(owner, db, monkeypatch):  # noqa: F811
    """No gym in the first panel, and no owner's account in `.env`."""
    monkeypatch.setattr(base_settings(), "platform_only", True)
    monkeypatch.setattr(base_settings(), "telegram_owner_ids", [])
    monkeypatch.setattr(base_settings(), "bale_owner_ids", [])
    for person in db.scalars(select(Person)):
        person.role = Role.CLIENT
    db.commit()
    return TestClient(app, base_url=f"http://{DOMAIN}")


def test_the_owner_comes_in_with_a_link_that_works_once(alone, db):
    lost = platform_owner.invite("صاحب").split("#")[1]
    link = platform_owner.invite("صاحب")
    assert link.startswith(f"https://{DOMAIN}/welcome#")
    token = link.split("#")[1]
    assert alone.post("/api/welcome/check", json={"token": lost}).status_code == 404
    assert alone.post("/api/welcome/check", json={"token": token}).json() == {"name": "صاحب"}
    chosen = {"token": token, "username": "boss", "password": "a-long-password"}
    assert alone.post("/api/welcome", json={**chosen, "password": "x"}).status_code == 422
    me = alone.post("/api/welcome", json=chosen)
    assert me.status_code == 200, me.text
    assert me.json()["runs_platform"] and me.json()["only_platform"]
    assert alone.get("/api/platform/overview").status_code == 200
    again = TestClient(app, base_url=f"http://{DOMAIN}")
    assert again.post("/api/welcome", json=chosen).status_code == 404
    signed = again.post("/api/auth/password", json={
        "username": "boss", "password": "a-long-password"})
    assert signed.json()["runs_platform"]
    assert len(db.scalars(select(Person).where(Person.role == Role.COACH)).all()) == 1


def test_nobody_trains_at_the_platforms_own_address(alone):
    config = alone.get("/api/auth/config").json()
    assert config["only_platform"] and not config["registration_open"]
    assert alone.post("/api/auth/register", json={
        "name": "کسی", "username": "someone", "password": "a-long-password"}).status_code == 403


def test_a_coach_of_the_first_panel_runs_nothing_when_there_is_a_gym_in_it(owner, db):  # noqa: F811
    other = Person(name="مربی دوم", role=Role.COACH)
    db.add(other)
    db.commit()
    from app.services import web_auth
    api = TestClient(app, base_url=f"http://{DOMAIN}")
    api.cookies.set("gc_session", web_auth.start_session(db, other, None))
    assert api.get("/api/platform/overview").status_code == 403
    with pytest.raises(SystemExit):
        platform_owner.invite("کسی")
    assert api.post("/api/welcome/check", json={"token": "x"}).status_code == 404


def test_the_shop_opens_once(alone):
    platform_owner.open_shop(999_000)
    platform_owner.open_shop(5)
    offer = alone.get("/api/start").json()
    assert offer["open"] and [(p["price"], p["days"]) for p in offer["plans"]] == [(999_000, 30)]


def test_coaches_from_before_are_in_the_list(owner):  # noqa: F811
    made = _add(owner, "قدیمی", "old-one")
    config = provision._config("migrations_platform")
    command.downgrade(config, "p002")
    provision.migrate_platform()
    row = _rows(owner)[0]
    assert (row["coach_id"], row["source"], row["name"]) == (made["id"], "OWNER", "قدیمی")
    with platform_db.platform_scope() as db:
        assert db.scalar(select(sa.func.count(Lead.id))) == 1
