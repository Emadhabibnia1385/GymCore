"""Many coaches on one installation: nothing of one is ever reachable from another, and a
subscription is paid once, ends when it should and opens again."""

import io
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from alembic import command
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select, text

from app.api import web_platform
from app.api.main import app
from app.bots.common import runner
from app.bots.common.client import BotApiError, BotClient
from app.bots.common.router import Dispatcher
from app.core import clock, tenancy
from app.core.config import base_settings, get_settings
from app.core.exceptions import UnavailableError
from app.db import session as sessions
from app.db.session import SessionLocal, session_scope
from app.models import ChannelIdentity, Person, Platform, Role, Setting
from app.models.setting import KEY_GYM_NAME
from app.notifications import worker
from app.platform import billing, channels, coaches, online, periods, provision, registry
from app.platform import db as platform_db
from app.platform.models import Account, Bot, OnlinePayment, Period, PhoneCode, WorkspaceRow, utcnow
from app.services import (
    ai,
    gateways,
    notifications,
    persons,
    sms,
    sms_panels,
    web_accounts,
    web_auth,
)
from app.services import classes as classes_service
from app.services import courses as courses_service
from app.services import settings as settings_service

DOMAIN = "gymcore.test"
TOKEN = "123456789:" + "A" * 35
OTHER_TOKEN = "987654321:" + "B" * 35


@pytest.fixture()
def owner(db, monkeypatch, tmp_path):
    """The platform switched on, and its owner signed in to the installation's own panel."""
    base = base_settings()
    for name, value in {
        "platform_domain": DOMAIN, "app_base_url": f"https://{DOMAIN}", "secret_key": "s" * 40,
        "upload_dir": tmp_path / "up", "web_cookie_secure": False,
    }.items():
        monkeypatch.setattr(base, name, value)
    person = Person(name="صاحب پلتفرم", role=Role.COACH)
    db.add(person)
    db.flush()
    db.add(ChannelIdentity(person_id=person.id, platform=Platform.TELEGRAM,
                           platform_user_id="111"))
    db.commit()
    registry.forget()
    web_platform.invite_tries.reset()
    web_platform.signup_tries.reset()
    provision.migrate_platform()
    api = TestClient(app, base_url=f"http://{DOMAIN}")
    api.cookies.set("gc_session", web_auth.start_session(db, person, "111"))
    yield api
    db.rollback()
    registry.forget()
    if base.is_sqlite:
        sessions._sqlite_engine.cache_clear()
        platform_db.platform_engine.cache_clear()
        for path in sessions.sqlite_beside("x").parent.glob("test-*.db"):
            path.unlink()
        return
    with sessions.engine.begin() as connection:
        for (name,) in connection.execute(text(
            "SELECT nspname FROM pg_namespace WHERE nspname ~ '^(ws_[0-9]+|platform)$'"
        )).all():
            connection.execute(text(f"DROP SCHEMA {name} CASCADE"))


def _add(owner, name, slug):
    made = owner.post("/api/platform/coaches", json={"name": name, "slug": slug})
    assert made.status_code == 201, made.text
    return made.json()


def _join(made, slug):
    """The coach opens the invitation and is signed in to their own panel."""
    api = TestClient(app, base_url=f"http://{slug}.{DOMAIN}")
    token = made["invite"].split("#")[1]
    assert api.post("/api/welcome/check", json={"token": token}).status_code == 200
    me = api.post("/api/welcome", json={
        "token": token, "username": "coach", "password": "a-long-password"})
    assert me.status_code == 200, me.text
    assert me.json()["role"] == "admin" and not me.json()["runs_platform"]
    return api


@pytest.fixture()
def two(owner):
    """Two coaches, each signed in, each with a student of the same id."""
    apis = []
    for name, slug in (("آرش", "arash"), ("بهار", "bahar")):
        made = _add(owner, name, slug)
        api = _join(made, slug)
        with tenancy.use(registry.get(made["id"])), session_scope() as db:
            student = persons.create(db, name=f"ورزشکار-{slug}", phone=None)
            kind = classes_service.create(db, title=f"کلاس-{slug}", key="k")
            courses_service.create(db, student.id, kind.id, 8, tuition=700_000)
        api.id, api.slug, api.student = made["id"], slug, student.id
        apis.append(api)
    return apis


def _receipt():
    picture = io.BytesIO()
    Image.new("RGB", (40, 60), "white").save(picture, "PNG")
    return {"file": ("r.png", picture.getvalue(), "image/png")}


def _plan(owner, **more):
    body = {"title": "ماهانه", "price": 500_000, "days": 30, "athletes": 20, **more}
    return owner.post("/api/platform/plans", json=body).json()["id"]


def _sell(owner):
    owner.put("/api/platform/settings", json={
        **periods.DEFAULTS, "card_number": "6037-9911 2233 4455", "card_name": "نمونه"})


def _end(workspace_id, days_ago):
    """Move the last paid day to `days_ago` days before today."""
    with platform_db.platform_scope() as db:
        row = db.get(WorkspaceRow, workspace_id)
        for period in db.scalars(select(Period).where(Period.account_id == row.account_id)):
            period.ends_on = clock.today() - timedelta(days=days_ago)
            period.starts_on = period.ends_on - timedelta(days=13)
    registry.forget()


# --- one coach never reaches another ---


def test_every_page_of_a_coach_speaks_only_of_their_own(two):
    routes = [
        path for path, methods in app.openapi()["paths"].items()
        if "get" in methods and path.startswith("/api/admin/")
    ]
    assert len(routes) > 60
    for me, other in (two, two[::-1]):
        seen = 0
        for path in routes:
            answer = me.get(re.sub(r"\{\w+\}", "1", path))
            assert f"-{other.slug}" not in answer.text, path
            seen += f"-{me.slug}" in answer.text
        assert seen > 5


def test_a_cookie_opens_only_the_panel_it_was_made_in(owner, two):
    one, other = two
    for host in (f"{other.slug}.{DOMAIN}", DOMAIN):
        stranger = TestClient(app, base_url=f"http://{host}")
        stranger.cookies.set("gc_session", one.cookies["gc_session"])
        assert stranger.get("/api/auth/me").status_code == 401
        assert stranger.get(f"/api/admin/students/{one.student}").status_code == 401
    taken = TestClient(app, base_url=f"http://{one.slug}.{DOMAIN}")
    taken.cookies.set("gc_session", owner.cookies["gc_session"])
    assert taken.get("/api/auth/me").status_code == 401


def test_a_key_of_one_coach_is_nobody_at_another(two):
    one, other = two
    made = one.post("/api/admin/api-keys", json={"name": "k", "can_write": True})
    assert made.status_code < 300, made.text
    key = next(v for v in made.json().values() if isinstance(v, str) and len(v) > 30)
    for host, status in ((one.slug, 200), (other.slug, 401)):
        api = TestClient(app, base_url=f"http://{host}.{DOMAIN}",
                         headers={"Authorization": f"Bearer {key}"})
        assert api.get("/api/admin/students").status_code == status
        call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "admin_students", "arguments": {}}}
        told = api.post("/api/mcp", json=call)
        assert told.status_code == status
        assert "ورزشکار-bahar" not in told.text
        assert ("ورزشکار-arash" in told.text) is (status == 200)


def test_an_unknown_address_is_nobodys_and_headers_do_not_help(two):
    one, other = two
    lost = TestClient(app, base_url="http://nobody.example")
    assert lost.get("/api/auth/config").status_code == 404
    answer = one.get("/api/admin/students", headers={
        "X-Forwarded-Host": f"{other.slug}.{DOMAIN}", "X-Workspace": str(other.id)})
    assert f"-{one.slug}" in answer.text and f"-{other.slug}" not in answer.text


def test_only_the_owner_runs_the_platform(owner, two, db):
    routes = [
        (method.upper(), re.sub(r"\{\w+\}", "1", path))
        for path, methods in app.openapi()["paths"].items()
        if path.startswith("/api/platform") for method in methods
    ]
    assert len(routes) > 15
    student = TestClient(app, base_url=f"http://{DOMAIN}")
    student.cookies.set("gc_session", web_auth.start_session(
        db, persons.create(db, name="سارا"), None))
    # A coach's role in the database, without being one of the accounts in .env.
    helper = Person(name="کمک‌مربی", role=Role.COACH)
    db.add(helper)
    db.commit()
    almost = TestClient(app, base_url=f"http://{DOMAIN}")
    almost.cookies.set("gc_session", web_auth.start_session(db, helper, None))
    for method, path in routes:
        for api in (two[0], student, almost):
            assert api.request(method, path).status_code == 403, (method, path)
    assert owner.get("/api/platform/overview").json()["coaches"] == 2
    assert owner.get("/api/auth/me").json()["runs_platform"] is True


def test_code_that_works_for_nobody_gets_nothing(owner):
    for ask in (SessionLocal, get_settings, lambda: tenancy.key("x")):
        with pytest.raises(tenancy.NoWorkspaceError):
            ask()


def test_many_at_once_never_mix(two):
    def look(n):
        me = two[n % 2]
        told = me.get(f"/api/admin/students/{me.student}").json()["name"]
        return told == f"ورزشکار-{me.slug}"

    with ThreadPoolExecutor(8) as pool:
        assert all(pool.map(look, range(80)))


def test_a_session_stays_with_its_coach_after_a_commit_and_in_threads(two):
    one, other = (registry.get(api.id) for api in two)
    found = {}
    with tenancy.use(one):
        db = SessionLocal()
        tenancy.start_thread(
            lambda: found.update(slug=tenancy.current().slug)).join()
    assert found == {"slug": "arash"}
    with tenancy.use(other):  # the context moved on; the session did not
        for _ in range(8):  # past the point where psycopg prepares a statement
            assert db.get(Person, two[0].student, populate_existing=True).name == "ورزشکار-arash"
            db.commit()
            with session_scope() as beside:
                assert beside.get(Person, two[1].student).name == "ورزشکار-bahar"
    db.close()


def test_secrets_and_files_are_apart(two):
    one, other = (registry.get(api.id) for api in two)
    assert one.settings.upload_dir != other.settings.upload_dir
    assert len({one.settings.secret_key, other.settings.secret_key, "s" * 40}) == 3
    with tenancy.use(one), session_scope() as db:
        ai.set_key(db, "sk-of-arash-1234567890")
        sealed = settings_service.get_value(db, "ai_key")
    with tenancy.use(other), session_scope() as db:
        settings_service.set_value(db, "ai_key", sealed)  # carried over, it opens nothing
        assert ai.key(db) == ""


def test_failed_sign_ins_at_one_panel_do_not_lock_another(two):
    web_accounts.failed_logins.reset()
    wrong = {"username": "coach", "password": "not-the-password"}
    for _ in range(6):
        last = TestClient(app, base_url=f"http://arash.{DOMAIN}").post(
            "/api/auth/password", json=wrong)
    assert last.status_code == 429
    right = TestClient(app, base_url=f"http://bahar.{DOMAIN}").post(
        "/api/auth/password", json={**wrong, "password": "a-long-password"})
    assert right.status_code == 200


# --- the invitation ---


def test_an_invitation_works_once_in_its_own_panel_only(owner):
    made, _ = _add(owner, "آرش", "arash"), _add(owner, "بهار", "bahar")
    token = made["invite"].split("#")[1]
    body = {"token": token, "username": "thief", "password": "a-long-password"}
    for host in (f"bahar.{DOMAIN}", DOMAIN):
        assert TestClient(app, base_url=f"http://{host}").post(
            "/api/welcome", json=body).status_code == 404
    first = _join(made, "arash")
    assert TestClient(app, base_url=f"http://arash.{DOMAIN}").post(
        "/api/welcome", json=body).status_code == 404
    # A forgotten password: a new link, the same coach, and the old browser is signed out.
    link = owner.post(f"/api/platform/coaches/{made['id']}/invite").json()["url"]
    _join({"invite": link}, "arash")
    assert first.get("/api/auth/me").status_code == 401
    with tenancy.use(registry.get(made["id"])), session_scope() as db:
        assert len(db.scalars(select(Person).where(Person.role == Role.COACH)).all()) == 1


def test_addresses_are_checked(owner):
    _add(owner, "آرش", "arash")
    for slug in ("arash", "ARASH", "admin", "a", "a_b", "x--y", "xn--abc", "1abc", "a.b"):
        answer = owner.post("/api/platform/coaches", json={"name": "ب", "slug": slug})
        assert answer.status_code in (409, 422), slug


def test_a_panel_that_could_not_be_built_is_built_later(owner, monkeypatch):
    def broken(_schema):
        raise RuntimeError("disk full")

    with monkeypatch.context() as m:
        m.setattr(provision, "migrate_schema", broken)
        made = _add(owner, "آرش", "arash")
    assert made["invite"] is None
    assert owner.get(f"/api/platform/coaches/{made['id']}").json()["state"] == "BUILDING"
    assert TestClient(app, base_url=f"http://arash.{DOMAIN}").get("/api/brand").status_code == 404
    assert owner.post(f"/api/platform/coaches/{made['id']}/build").status_code == 200
    assert owner.get(f"/api/platform/coaches/{made['id']}").json()["state"] == "READY"


# --- bots and address ---


@pytest.fixture()
def telegram(monkeypatch):
    """The platforms' answers, without the network."""
    asked = []

    def answer(self, method, payload=None, files=None, data=None):
        asked.append((self._token, method, payload))
        if "bad" in self._token:
            raise BotApiError("TELEGRAM API getMe failed: Unauthorized")
        return {"username": f"bot_{self._token[:3]}"} if method == "getMe" else True

    monkeypatch.setattr(BotClient, "_request", answer)
    monkeypatch.setattr(BotClient, "send_message",
                        lambda self, chat, text, *a, **k: asked.append((self._token, chat, text)))
    return asked


def test_a_coach_connects_their_own_bot(two, telegram, caplog):
    one, other = two
    where = "/api/admin/channels/bots/TELEGRAM"
    assert one.put(where, json={"token": "hello"}).status_code == 422
    assert one.put(where, json={"token": "123456789:" + "bad" * 12}).status_code == 422
    assert one.put(where, json={"token": f" {TOKEN}\n"}).json() == {"username": "bot_123"}
    assert other.put(where, json={"token": TOKEN}).status_code == 409  # one bot, one panel
    assert other.put(where, json={"token": OTHER_TOKEN}).status_code == 200
    assert registry.get(one.id).settings.telegram_bot_token == TOKEN
    assert registry.get(other.id).settings.telegram_bot_token == OTHER_TOKEN
    assert one.get("/api/auth/config").json()["bot_username"] == "bot_123"
    with platform_db.platform_scope() as db:  # sealed where it is kept
        assert all(TOKEN[10:] not in row.token for row in db.scalars(select(Bot)))
    assert TOKEN not in one.get("/api/admin/channels").text
    assert one.delete(where).status_code == 200
    assert registry.get(one.id).settings.telegram_bot_token == ""
    assert other.put(where, json={"token": TOKEN}).status_code == 200


def test_the_coachs_own_account_is_followed(two, telegram):
    one, _ = two
    one.put("/api/admin/channels/bots/TELEGRAM", json={"token": TOKEN})
    with tenancy.use(registry.get(one.id)), session_scope() as db:
        coach = db.scalar(select(Person).where(Person.role == Role.COACH))
        db.add(ChannelIdentity(person_id=coach.id, platform=Platform.TELEGRAM,
                               platform_user_id="5550"))
        db.commit()
        channels.sync_owners(db)
    assert registry.get(one.id).settings.telegram_owner_id_list == (5550,)
    assert one.get("/api/admin/channels").json()["bots"][0]["linked"] is True


def test_a_domain_opens_after_it_leads_here(two, monkeypatch):
    one, other = two
    where = {"panel.arash-fit.ir": {"9.9.9.9"}, DOMAIN: {"1.1.1.1"}}
    monkeypatch.setattr(channels, "_addresses", lambda host: where.get(host, set()))
    put = "/api/admin/channels/domain"
    for bad in ("https://a.ir/x", "localhost", "1.2.3.4", DOMAIN, f"x.{DOMAIN}"):
        assert one.put(put, json={"host": bad}).status_code == 422, bad
    host = {"host": "Panel.Arash-Fit.ir"}
    assert one.put(put, json=host).json() == {"verified": False}
    assert other.put(put, json=host).status_code == 409
    visitor = TestClient(app, base_url="http://panel.arash-fit.ir")
    assert visitor.get("/api/brand").status_code == 404
    edge = TestClient(app, base_url=f"http://{DOMAIN}")
    ask = "/api/edge/host?domain=panel.arash-fit.ir"
    assert edge.get(ask).status_code == 404  # no certificate for it yet
    where["panel.arash-fit.ir"] = {"1.1.1.1"}
    assert one.post(f"{put}/check").json() == {"verified": True}
    assert visitor.get("/api/brand").status_code == 200
    assert edge.get(ask).status_code == 204
    assert registry.get(one.id).settings.app_base_url == "https://panel.arash-fit.ir"
    assert one.delete(put).status_code == 200
    assert visitor.get("/api/brand").status_code == 404


def test_each_bot_answers_for_its_own_coach(owner, two, telegram, monkeypatch):
    for api, token in zip(two, (TOKEN, OTHER_TOKEN), strict=True):
        api.put("/api/admin/channels/bots/TELEGRAM", json={"token": token})
        with tenancy.use(registry.get(api.id)), session_scope() as db:
            settings_service.set_value(db, KEY_GYM_NAME, f"باشگاه-{api.slug}")
    heard, both = {}, threading.Barrier(3, timeout=20)

    def updates(self, offset=None, timeout=30):
        if timeout == 0:
            return []
        if offset is not None:
            threading.Event().wait(0.05)
            return []
        return [{"update_id": 1, "message": {}}]

    def handle(_self, _update):
        with session_scope() as db:
            heard[tenancy.current().slug] = db.get(Setting, KEY_GYM_NAME).value
        both.wait()

    monkeypatch.setattr(BotClient, "get_updates", updates)
    monkeypatch.setattr(Dispatcher, "handle_update", handle)
    bots = runner.BotSupervisor(Platform.TELEGRAM)
    bots.look()
    both.wait()
    assert heard == {"arash": "باشگاه-arash", "bahar": "باشگاه-bahar"}
    assert set(bots.running) == {api.id for api in two}
    # Suspended, a coach's bot rests; the other one goes on.
    owner.post(f"/api/platform/coaches/{two[0].id}/suspend", json={"reason": "آزمایش"})
    gone = bots.running[two[0].id].thread
    bots.look()
    gone.join(5)
    bots.look()
    assert set(bots.running) == {two[1].id}
    owner.post(f"/api/platform/coaches/{two[1].id}/suspend", json={"reason": "آزمایش"})
    last = bots.running[two[1].id].thread
    bots.look()
    last.join(5)
    assert not last.is_alive()


# --- the subscription ---


def test_a_receipt_is_approved_once(owner, two, monkeypatch):
    one, other = two
    told = []
    monkeypatch.setattr(notifications, "notify_owner",
                        lambda text: told.append((tenancy.current().slug, text)))
    plan = _plan(owner)
    send = {"data": {"plan_id": plan}, "files": _receipt()}
    _sell(owner)
    assert one.post("/api/admin/subscription/payments", **send).status_code == 201
    assert one.post("/api/admin/subscription/payments", **send).status_code == 409
    waiting = owner.get("/api/platform/overview").json()["waiting"]
    assert [(w["coach"], w["amount"]) for w in waiting] == [("آرش", 500_000)]
    number = waiting[0]["id"]
    assert owner.get(f"/api/platform/payments/{number}/receipt").status_code == 200
    # The price changes meanwhile; what was paid for does not.
    owner.put(f"/api/platform/plans/{plan}", json={
        "title": "گران", "price": 900_000, "days": 10, "athletes": 5})
    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(lambda _: owner.post(
            f"/api/platform/payments/{number}/approve").status_code, range(4)))
    assert codes == [200, 409, 409, 409]
    mine = one.get("/api/admin/subscription").json()
    assert mine["standing"]["days_left"] == 13 + 30  # after the trial, not instead of it
    assert mine["payments"][0]["state"] == "APPROVED" and not mine["waiting"]
    assert [who for who, _ in told] == ["main", "arash"]
    assert other.get("/api/admin/subscription").json()["payments"] == []
    assert owner.get("/api/platform/overview").json()["income"] == 500_000


def test_a_refused_payment_gives_nothing_and_may_be_sent_again(owner, two):
    one, _ = two
    _sell(owner)
    send = {"data": {"plan_id": _plan(owner)}, "files": _receipt()}
    one.post("/api/admin/subscription/payments", **send)
    number = owner.get("/api/platform/overview").json()["waiting"][0]["id"]
    assert owner.post(f"/api/platform/payments/{number}/reject",
                      json={"reason": ""}).status_code == 422
    owner.post(f"/api/platform/payments/{number}/reject", json={"reason": "مبلغ کم است"})
    assert owner.post(f"/api/platform/payments/{number}/approve").status_code == 409
    mine = one.get("/api/admin/subscription").json()
    assert mine["payments"][0]["reason"] == "مبلغ کم است"
    assert mine["standing"]["days_left"] == 13
    assert one.post("/api/admin/subscription/payments", **send).status_code == 201


def test_a_gateways_reference_never_counts_twice(owner, two):
    plan = _plan(owner)
    body = {"plan_id": plan, "amount": 500_000, "reference": "A-1"}
    where = f"/api/platform/coaches/{two[0].id}/payments"
    assert owner.post(where, json=body).status_code == 200
    assert owner.post(where, json=body).status_code == 409


def test_sales_can_be_stopped(owner, two):
    plan = _plan(owner)
    owner.put("/api/platform/settings", json={**periods.DEFAULTS, "sales_open": "0"})
    answer = two[0].post(
        "/api/admin/subscription/payments", data={"plan_id": plan}, files=_receipt())
    assert answer.status_code == 409


def test_what_happens_when_the_time_is_up(owner, two):
    one, other = two
    student = TestClient(app, base_url=f"http://arash.{DOMAIN}")
    with tenancy.use(registry.get(one.id)), session_scope() as db:
        student.cookies.set("gc_session", web_auth.start_session(
            db, db.get(Person, one.student), None))
    new = {"name": "تازه", "kind": "ONLINE"}

    def works(api):
        return api.post("/api/admin/students", json=new).status_code

    _end(one.id, 5)  # the last day of grace
    assert works(one) < 300
    _end(one.id, 6)
    assert works(one) == 402
    assert one.get("/api/admin/students").status_code == 200
    assert one.get("/api/admin/export").status_code == 200  # their data stays theirs
    assert student.get("/api/auth/me").status_code == 200
    assert one.get("/api/auth/me").json()["panel"] == {"access": "read_only", "days_left": -6}
    assert works(other) < 300
    _end(one.id, 36)
    assert student.get("/api/auth/me").status_code == 402
    assert one.get("/api/admin/subscription").status_code == 200
    assert registry.get(one.id) not in registry.running()
    # Paying opens it at once, from today.
    owner.post(f"/api/platform/coaches/{one.id}/payments", json={
        "plan_id": _plan(owner), "amount": 500_000})
    assert works(one) < 300 and student.get("/api/auth/me").status_code == 200
    assert one.get("/api/admin/subscription").json()["standing"]["days_left"] == 29


def test_suspended_is_closed_for_everyone_and_keeps_everything(owner, two):
    one, other = two
    where = f"/api/platform/coaches/{one.id}"
    assert owner.post(f"{where}/suspend", json={"reason": ""}).status_code == 422
    owner.post(f"{where}/suspend", json={"reason": "شکایت"})
    assert one.get("/api/admin/students").status_code == 403
    assert one.get("/api/brand").status_code == 403
    assert other.get("/api/admin/students").status_code == 200
    owner.post(f"{where}/resume")
    assert f"-{one.slug}" in one.get("/api/admin/students").text
    history = [e["text"] for e in owner.get(where).json()["events"]]
    assert any("شکایت" in line for line in history)


def test_the_plan_limits_running_courses_not_people(owner, two):
    one, _ = two
    owner.post(f"/api/platform/coaches/{one.id}/payments", json={
        "plan_id": _plan(owner, athletes=1), "amount": 0})
    with platform_db.platform_scope() as db:  # today is the paid period, not the trial
        row = db.get(WorkspaceRow, one.id)
        db.scalar(select(Period).where(
            Period.account_id == row.account_id, Period.payment_id.is_not(None)
        )).starts_on = clock.today()
        db.scalar(select(Period).where(
            Period.account_id == row.account_id, Period.payment_id.is_(None)
        )).ends_on = clock.today() - timedelta(days=1)
    registry.forget()
    with tenancy.use(registry.get(one.id)), session_scope() as db:
        kind = classes_service.list_class_types(db, only_active=True)[0]
        first = courses_service.list_courses(db, client_id=one.student)[0]
        courses_service.create(db, one.student, kind.id, 8)  # already training
        other = persons.create(db, name="دومی")
        with pytest.raises(coaches.ConflictError):
            courses_service.create(db, other.id, kind.id, 8)
        assert first.client_id == one.student


def test_two_years_of_renewals_leave_no_gap(owner, two):
    one, _ = two
    plan = _plan(owner)
    for _ in range(24):
        owner.post(f"/api/platform/coaches/{one.id}/payments",
                   json={"plan_id": plan, "amount": 500_000})
    with platform_db.platform_scope() as db:
        row = db.get(WorkspaceRow, one.id)
        held = sorted(db.scalars(select(Period).where(Period.account_id == row.account_id)),
                      key=lambda p: p.starts_on)
    assert len(held) == 25
    for before, after in zip(held, held[1:], strict=False):
        assert after.starts_on == before.ends_on + timedelta(days=1)
    assert (held[-1].ends_on - clock.today()).days == 13 + 24 * 30


# --- the worker ---


def test_a_coach_is_warned_once_at_each_stage(owner, two, telegram, monkeypatch):
    one, _ = two
    one.put("/api/admin/channels/bots/TELEGRAM", json={"token": TOKEN})
    with tenancy.use(registry.get(one.id)), session_scope() as db:
        coach = db.scalar(select(Person).where(Person.role == Role.COACH))
        db.add(ChannelIdentity(person_id=coach.id, platform=Platform.TELEGRAM,
                               platform_user_id="5550"))
    told = []
    monkeypatch.setattr(notifications, "notify_owner",
                        lambda text: told.append((tenancy.current().slug, text)))
    counts = []
    for days_ago in (-10, -7, -6, -3, -1, 0, 1, 3, 6, 9):
        _end(one.id, days_ago)
        for _ in range(2):
            worker.for_every_coach(worker.look_after_subscription)
        counts.append(len(told))
    # Every end date is a new one here, so each stage speaks once and never twice.
    assert counts == [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
    assert {who for who, _ in told} == {"arash"}


def test_one_broken_panel_does_not_stop_the_others(two):
    worked = []

    def work():
        slug = tenancy.current().slug
        if slug == "arash":
            raise RuntimeError("broken")
        worked.append(slug)

    worker.for_every_coach(work)
    assert worked == ["main", "bahar"]


def test_updating_brings_every_database_along(two):
    assert provision.migrate_all() == 0
    for api in two:
        with tenancy.use(registry.get(api.id)), session_scope() as db:
            assert db.scalar(text("SELECT version_num FROM alembic_version"))


def test_without_a_platform_nothing_changes(db):
    assert not tenancy.is_multi()
    assert tenancy.current().is_main and get_settings() is base_settings()
    assert registry.running() == [tenancy.main()]


def test_a_platform_needs_a_real_secret():
    from app.core.config import Settings

    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(platform_domain=DOMAIN, secret_key="")


def test_money_is_only_added(owner, two):
    """A row of money has no way to be edited or deleted through the API."""
    paths = app.openapi()["paths"]
    for path, methods in paths.items():
        if "payment" in path and path.startswith(("/api/platform", "/api/admin/subscription")):
            assert not {"put", "patch", "delete"} & set(methods), path
    assert billing.MAX_PRICE == 10_000_000_000


def test_the_platforms_migrations_make_what_the_models_say(owner):
    command.check(provision._config("migrations_platform"))


# --- paying at the bank ---

CODE = "12345678-1234-1234-1234-123456789012"


@pytest.fixture()
def bank(owner, monkeypatch):
    """The owner's gateway, connected and on; `bank.paid` is what it answers."""

    class Bank:
        paid, asked, started = True, 0, []

    def start(config, amount, callback_url, description, mobile=None):
        Bank.started.append((config.merchant, amount, callback_url))
        return gateways.Started(f"A{len(Bank.started)}", f"https://bank.test/{len(Bank.started)}")

    def verify(config, authority, amount):
        Bank.asked += 1
        if Bank.paid is None:
            raise UnavailableError("no answer")
        return gateways.Verified(Bank.paid, "778899" if Bank.paid else "")

    Bank.started = []
    monkeypatch.setattr(gateways, "start", start)
    monkeypatch.setattr(gateways, "verify", verify)
    saved = owner.put("/api/platform/gateway", json={"provider": "zarinpal", "code": CODE})
    assert saved.json() == {
        "provider": "zarinpal", "code_end": "9012", "on": False, "has_address": True}
    assert owner.put("/api/platform/gateway/on", json={"on": True}).json()["on"]
    Bank.started.clear()
    return Bank


def _buy(api, plan):
    return api.post("/api/admin/subscription/online", json={"plan_id": plan})


def _back(owner, bank, number=-1):
    """The way back from the bank, at the installation's own address."""
    where = bank.started[number][2].removeprefix(f"https://{DOMAIN}")
    return owner.get(where, follow_redirects=False)


def test_a_coach_pays_at_the_bank_and_the_days_are_added_once(owner, two, bank, monkeypatch):
    one, other = two
    told = []
    monkeypatch.setattr(notifications, "notify_owner",
                        lambda text: told.append((tenancy.current().slug, text)))
    plan = _plan(owner)
    assert owner.get("/api/platform/overview").json()["ready_to_sell"]  # with no card at all
    mine = one.get("/api/admin/subscription").json()
    assert mine["online"] and mine["sales_open"] and not mine["card_number"]
    assert _buy(one, plan).json()["url"] == "https://bank.test/1"
    assert bank.started[0][:2] == (CODE, 500_000)
    # The price changes while the coach is at the bank.
    owner.put(f"/api/platform/plans/{plan}", json={
        "title": "گران", "price": 900_000, "days": 10, "athletes": 5})
    with ThreadPoolExecutor(4) as pool:
        backs = list(pool.map(lambda _: _back(owner, bank), range(4)))
    assert {b.headers["location"] for b in backs} == {
        f"https://arash.{DOMAIN}/subscription?payment=paid"}
    mine = one.get("/api/admin/subscription").json()
    assert mine["standing"]["days_left"] == 13 + 30
    assert [(p["amount"], p["state"]) for p in mine["payments"]] == [(500_000, "APPROVED")]
    assert [who for who, _ in told] == ["arash", "main"] and "778899" in told[1][1]
    assert other.get("/api/admin/subscription").json()["payments"] == []
    # The way back is not a door into a coach's panel, and a made-up one leads nowhere.
    path = bank.started[0][2].removeprefix(f"https://{DOMAIN}")
    assert one.get(path, follow_redirects=False).status_code == 404
    assert owner.get("/api/subscription-pay/nope/return").status_code == 404


def test_coming_back_proves_nothing(owner, two, bank):
    one, _ = two
    plan = _plan(owner)
    _buy(one, plan)
    bank.paid = False
    assert _back(owner, bank).headers["location"].endswith("payment=failed")
    assert one.get("/api/admin/subscription").json()["standing"]["days_left"] == 13


def test_a_closed_browser_loses_no_money(owner, two, bank, monkeypatch):
    one, _ = two
    plan = _plan(owner)
    _buy(one, plan)
    bank.paid = None
    assert _back(owner, bank).headers["location"].endswith("payment=waiting")
    bank.paid = True
    online.follow_up()  # too early to ask
    assert one.get("/api/admin/subscription").json()["payments"] == []
    # Buying again asks about the first one before anything is taken twice.
    assert _buy(one, plan).status_code == 409
    assert one.get("/api/admin/subscription").json()["standing"]["days_left"] == 43
    assert _buy(one, plan).status_code == 200
    # And one nobody comes back for is found by the worker.
    with platform_db.platform_scope() as db:
        for row in db.scalars(select(OnlinePayment)):
            row.created_at -= timedelta(minutes=5)
    with tenancy.use(tenancy.main()):
        worker.every_minute()
    assert one.get("/api/admin/subscription").json()["standing"]["days_left"] == 73


def test_a_booking_that_fails_is_done_later(owner, two, bank, monkeypatch):
    one, _ = two
    _buy(one, _plan(owner))
    with monkeypatch.context() as broken:
        broken.setattr(billing, "open_days", lambda *_: 1 / 0)
        assert _back(owner, bank).headers["location"].endswith("payment=waiting")
    assert one.get("/api/admin/subscription").json()["payments"] == []
    assert _back(owner, bank).headers["location"].endswith("payment=paid")
    assert one.get("/api/admin/subscription").json()["standing"]["days_left"] == 43


def test_the_owner_is_told_when_the_bank_never_answers(owner, two, bank, monkeypatch):
    told = []
    monkeypatch.setattr(notifications, "notify_owner", told.append)
    _buy(two[0], _plan(owner))
    bank.paid = None
    online.follow_up(utcnow() + timedelta(days=2))
    online.follow_up(utcnow() + timedelta(days=2))
    assert len(told) == 1 and "A1" in told[0]


def test_only_when_the_owner_allows_it(owner, two, bank):
    one, _ = two
    plan = _plan(owner)
    assert one.get("/api/platform/gateway").status_code == 403
    assert CODE not in owner.get("/api/platform/gateway").text
    with platform_db.platform_scope() as db:
        assert CODE not in "".join(online._get(db, k) for k in ("gateway", "gateway_code"))
    owner.put("/api/platform/gateway/on", json={"on": False})
    assert _buy(one, plan).status_code == 409
    owner.put("/api/platform/gateway/on", json={"on": True})
    _end(one.id, 60)  # closed: paying is the one thing left
    assert _buy(one, plan).status_code == 200
    assert _back(owner, bank).headers["location"].endswith("payment=paid")
    assert one.get("/api/auth/me").json()["panel"]["access"] == "open"
    assert owner.delete("/api/platform/gateway").json()["provider"] == ""
    assert _buy(one, plan).status_code == 409


# --- signing up alone ---


def _open_doors(owner, **more):
    owner.put("/api/platform/settings", json={**periods.DEFAULTS, "signup_open": "1", **more})


def _stranger():
    return TestClient(app, base_url=f"http://{DOMAIN}")


ME = {"name": "نازنین", "slug": "nazanin", "phone": "۰۹۱۲۰۰۰۰۰۰۱"}


def test_a_coach_signs_up_and_is_in_their_own_panel(owner, monkeypatch):
    told = []
    monkeypatch.setattr(notifications, "notify_owner", told.append)
    guest = _stranger()
    assert not guest.get("/api/start").json()["open"]
    assert not guest.get("/api/auth/config").json()["coach_signup"]
    assert guest.post("/api/start", json=ME).status_code == 409
    _open_doors(owner)
    _plan(owner)
    offer = guest.get("/api/start").json()
    assert (offer["open"], offer["trial_days"], offer["needs_code"]) == (True, 14, False)
    assert offer["domain"] == DOMAIN and len(offer["plans"]) == 1
    assert guest.get("/api/auth/config").json()["coach_signup"]
    made = guest.post("/api/start", json=ME)
    assert made.status_code == 201, made.text
    assert made.json()["url"].startswith(f"https://nazanin.{DOMAIN}/welcome#")
    api = _join({"invite": made.json()["url"]}, "nazanin")
    assert api.get("/api/admin/subscription").json()["standing"]["days_left"] == 13
    assert "nazanin" in told[0]
    # One panel for a number, and an address only once.
    assert guest.post("/api/start", json={**ME, "slug": "other"}).status_code == 409
    assert guest.post("/api/start", json={**ME, "phone": "09120000002"}).status_code == 409
    assert guest.post("/api/start", json={
        "name": "x", "slug": "home-line", "phone": "02122223333"}).status_code == 422
    # In a coach's own panel nobody signs up as a coach.
    assert api.get("/api/start").status_code == 404
    assert api.post("/api/start", json=ME).status_code == 404


def test_so_many_panels_a_day(owner):
    _open_doors(owner, signup_daily="1")
    guest = _stranger()
    _add(owner, "آرش", "arash")  # the owner's own do not count
    assert guest.post("/api/start", json=ME).status_code == 201
    again = guest.post("/api/start", json={**ME, "slug": "second", "phone": "09120000002"})
    assert again.status_code == 409


def test_the_number_is_proven_when_sms_is_on(owner, monkeypatch):
    sent = []
    monkeypatch.setattr(sms, "is_on", lambda db: True)
    monkeypatch.setattr(sms, "config", lambda db: "panel")
    monkeypatch.setattr(sms_panels, "send", lambda config, phone, text: sent.append((phone, text)))
    _open_doors(owner)
    guest, phone = _stranger(), {"phone": ME["phone"]}
    assert guest.get("/api/start").json()["needs_code"]
    assert guest.post("/api/start", json=ME).status_code == 422  # no code
    assert guest.post("/api/start/code", json=phone).status_code == 200
    assert guest.post("/api/start/code", json=phone).status_code == 409  # a minute apart
    code = re.search(r"\d{5}", sent[0][1]).group()
    assert sent[0][0] == "09120000001"
    with platform_db.platform_scope() as db:
        assert code not in db.scalar(select(PhoneCode.code_hash))
    wrong = "11111" if code != "11111" else "22222"
    for _ in range(4):
        assert guest.post("/api/start", json={**ME, "code": wrong}).status_code == 422
    # A taken address does not spend the code.
    _add(owner, "آرش", "arash")
    assert guest.post(
        "/api/start", json={**ME, "slug": "arash", "code": code}).status_code == 409
    farsi = code.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
    assert guest.post("/api/start", json={**ME, "code": farsi}).status_code == 201


def test_five_guesses_and_the_code_is_dead(owner, monkeypatch):
    sent = []
    monkeypatch.setattr(sms, "is_on", lambda db: True)
    monkeypatch.setattr(sms, "config", lambda db: "panel")
    monkeypatch.setattr(sms_panels, "send", lambda config, phone, text: sent.append(text))
    _open_doors(owner)
    guest = _stranger()
    guest.post("/api/start/code", json={"phone": ME["phone"]})
    code = re.search(r"\d{5}", sent[0]).group()
    for _ in range(5):
        guest.post("/api/start", json={**ME, "code": "00000"})
    assert guest.post("/api/start", json={**ME, "code": code}).status_code == 422
    with platform_db.platform_scope() as db:
        assert db.scalar(select(Account.id).where(Account.self_made)) is None


def test_a_sign_up_whose_panel_was_not_built_reaches_the_owner(owner, monkeypatch):
    told = []
    monkeypatch.setattr(notifications, "notify_owner", told.append)
    _open_doors(owner)
    monkeypatch.setattr(provision, "build", lambda _: 1 / 0)
    made = _stranger().post("/api/start", json=ME)
    assert made.json() == {"url": None} and "ساخت دوباره" in told[0]
