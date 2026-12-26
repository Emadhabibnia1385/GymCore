"""Selling: discount codes, invites, campaigns, who is at risk, and the sales report."""
# ruff: noqa: E501

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api import web_growth
from app.api.main import app
from app.copy import growth_texts as G
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.jalali import gregorian_to_jalali, jalali_to_gregorian
from app.models import (
    AttendanceStatus,
    BodyProfile,
    Campaign,
    DiscountCode,
    LeadSource,
    LeadStatus,
    LostReason,
    Notification,
    PaymentKind,
    PersonNote,
    Platform,
    SiteRegistration,
    StudentType,
)
from app.models.setting import KEY_REFERRAL_ON, KEY_REFERRAL_REWARD, KEY_SALES_GOAL
from app.notifications import service as ledger
from app.services import (
    attendance,
    campaigns,
    catalog,
    classes,
    courses,
    crm,
    discounts,
    identities,
    payments,
    person_merge,
    persons,
    retention,
    sales,
    web_auth,
)
from app.services import auth as auth_service
from app.services import settings as settings_service
from app.services import site_registrations as site_service

PRICE = 1_000_000


def _day(offset):
    return clock.today() + timedelta(days=offset)


def _api(db, person, account):
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, account))
    return api


@pytest.fixture()
def coach(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "app_base_url", "https://gym.example.com")
    web_growth.wrong_codes.reset()
    person = identities.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    auth_service.sync_owner_role(db, Platform.TELEGRAM, "111", person)
    return _api(db, person, "111")


@pytest.fixture()
def sent(monkeypatch):
    out = []
    monkeypatch.setattr(ledger, "sender", lambda platform, chat, text: out.append((chat, text)) or True)
    return out


@pytest.fixture()
def product(db):
    return catalog.save_product(db, None, "سه ماهه", PRICE, days=90)


def _student(db, name, account=None, kind=StudentType.ONLINE):
    if account is None:
        return persons.create(db, name, student_type=kind)
    person = identities.get_or_create_person(db, Platform.TELEGRAM, account, name)
    person.student_type = kind
    db.commit()
    return person


def _order(db, person, product, code=None):
    return site_service.order(
        db, person, product.id, phone=None, coupon=code, answers={},
        facts={"gender": "FEMALE", "birth_date": "2000-01-01", "height_cm": 165, "job": None},
        sizes={"weight": 60},
    )


# --- codes ---


def test_a_code_changes_the_price_the_server_works_out(db, coach, product):
    made = coach.post("/api/admin/growth/codes", json={"code": " nowruz ۲۰ ", "percent": 20})
    assert made.status_code == 201 and made.json()["code"] == "NOWRUZ20"
    assert made.json()["link"] == "https://gym.example.com/login?order=true&code=NOWRUZ20"
    person = _student(db, "نگار", "900")
    me = _api(db, person, "900")
    ask = {"product_id": product.id, "code": "nowruz20"}
    assert me.post("/api/me/orders/quote", json=ask).json() == {
        "code": "NOWRUZ20", "price": PRICE, "discount": 200_000, "total": 800_000}
    assert db.query(SiteRegistration).count() == 0
    row = _order(db, person, product, "nowruz20")
    assert (row.amount, row.discount) == (800_000, 200_000)
    # A use is taken by an alive order, and given back when it is cancelled.
    with pytest.raises(ConflictError, match=G.CODE_USED):
        discounts.quote(db, person, product, "NOWRUZ20")
    site_service.cancel(db, row.id, person.id)
    assert discounts.quote(db, person, product, "NOWRUZ20").total == 800_000


def test_a_code_that_cannot_be_used_says_why_and_orders_nothing(db, coach, product):
    person, other = _student(db, "نگار", "900"), _student(db, "سارا", "901")
    more = catalog.save_product(db, None, "یک ماهه", 500_000)
    discounts.save(db, None, "OLD", percent=10, expires_on=_day(-1))
    discounts.save(db, None, "LAST-DAY", percent=10, expires_on=_day(0))
    discounts.save(db, None, "OFF", percent=10, active=False)
    discounts.save(db, None, "ONCE", percent=10, max_uses=1)
    discounts.save(db, None, "MONTH", percent=10, product_id=more.id)
    discounts.save(db, None, "FIRST", amount=50_000, new_only=True)
    _order(db, other, product, "ONCE")
    payments.record(db, person.id, 100, PaymentKind.OTHER, _day(0), notify=False)
    for code, why in (("OLD", G.CODE_EXPIRED), ("OFF", G.CODE_NOT_FOUND), ("NONE", G.CODE_NOT_FOUND),
                      ("ONCE", G.CODE_USED_UP), ("MONTH", G.CODE_OTHER_PRODUCT.format(title="یک ماهه")),
                      ("FIRST", G.CODE_NEW_ONLY)):
        with pytest.raises((ConflictError, NotFoundError)) as refused:
            _order(db, person, product, code)
        assert str(refused.value) == why
    assert db.query(SiteRegistration).filter_by(person_id=person.id).count() == 0
    assert discounts.quote(db, person, product, "LAST-DAY").discount == 100_000


def test_an_order_is_never_free_and_bad_codes_are_refused(db, coach, product):
    discounts.save(db, None, "HUGE", amount=PRICE * 5)
    assert discounts.quote(db, _student(db, "نگار"), product, "HUGE").total == PRICE // 10
    for wrong in ({"percent": 95}, {"percent": 10, "amount": 5}, {}, {"amount": 0}, {"percent": 10, "max_uses": 0}):
        with pytest.raises(ValidationError):
            discounts.save(db, None, "BAD", **wrong)
    with pytest.raises(ValidationError):
        discounts.save(db, None, "کد", percent=10)
    with pytest.raises(ConflictError):
        discounts.save(db, None, "huge", percent=10)


def test_guessing_at_codes_is_slowed_down(db, coach, product):
    me = _api(db, _student(db, "نگار", "900"), "900")
    answers = [me.post("/api/me/orders/quote", json={"product_id": product.id, "code": f"X{n}"}).status_code
               for n in range(21)]
    assert answers == [404] * 20 + [429]


def test_deleting_a_product_does_not_open_its_code_to_everything(db, coach, product):
    more = catalog.save_product(db, None, "یک ماهه", 500_000)
    discounts.save(db, None, "MONTH", percent=50, product_id=more.id)
    coach.delete(f"/api/admin/catalog/products/{more.id}")
    with pytest.raises(NotFoundError):
        discounts.quote(db, _student(db, "نگار"), product, "MONTH")


def test_a_used_code_is_kept(db, coach, product):
    row = discounts.save(db, None, "KEEP", percent=10)
    free = discounts.save(db, None, "FREE", percent=10)
    _order(db, _student(db, "نگار"), product, "KEEP")
    assert coach.delete(f"/api/admin/growth/codes/{row.id}").status_code == 409
    assert coach.delete(f"/api/admin/growth/codes/{free.id}").status_code == 200


# --- invites ---


def test_a_friend_pays_less_and_the_referrer_is_rewarded_once(db, coach, product):
    host = _student(db, "نگار", "900")
    me = _api(db, host, "900")
    assert me.get("/api/me/referral").json()["on"] is False
    settings_service.set_value(db, KEY_REFERRAL_ON, "1")
    settings_service.set_value(db, KEY_REFERRAL_REWARD, "15")
    mine = me.get("/api/me/referral").json()
    assert mine["code"] == me.get("/api/me/referral").json()["code"]  # made once
    with pytest.raises(ConflictError, match="خودت"):
        discounts.quote(db, host, product, mine["code"])

    friend = _student(db, "سارا", "901")
    order = _order(db, friend, product, mine["code"])
    assert order.amount == 900_000
    assert discounts.rewards(db, host.id) == []  # nothing before the money
    approve = f"/api/admin/site-registrations/{order.id}/approve"
    assert coach.post(approve, json={"amount": 900_000}).status_code == 200
    assert coach.post(approve, json={"amount": 900_000}).status_code == 409
    seen = me.get("/api/me/referral").json()
    assert (seen["joined"], len(seen["rewards"]), seen["rewards"][0]["percent"]) == (1, 1, 15)
    assert db.query(PersonNote).filter_by(person_id=host.id).count() == 1
    db.refresh(order)
    assert discounts.reward_referrer(db, order) is None

    reward = seen["rewards"][0]["code"]
    with pytest.raises(NotFoundError):  # it is hers alone
        discounts.quote(db, _student(db, "علی"), product, reward)
    _order(db, host, product, reward)
    assert me.get("/api/me/referral").json()["rewards"][0]["usable"] is False
    with pytest.raises(ConflictError):  # an invite is for a first purchase
        discounts.quote(db, friend, product, mine["code"])


def test_students_with_codes_can_be_merged_and_deleted(db, coach, product):
    settings_service.set_value(db, KEY_REFERRAL_ON, "1")
    keep, extra, friend = _student(db, "نگار"), _student(db, "نگار ۲"), _student(db, "سارا")
    discounts.invite_code(db, keep)
    code = discounts.invite_code(db, extra).code
    order = _order(db, friend, product, code)
    person_merge.merge(db, keep.id, extra.id, apply=True)
    assert discounts.quote(db, _student(db, "علی"), product, code).code.referrer_id == keep.id
    persons.delete(db, keep.id)
    db.refresh(order)
    assert order.code_id is None and db.query(DiscountCode).count() == 0


# --- at risk ---


def _in_gym(db, name, start, outcomes):
    person = _student(db, name, kind=StudentType.IN_PERSON)
    course = courses.create(db, person.id, classes.list_class_types(db)[0].id, 12, start_date=_day(start))
    for offset, status in outcomes:
        attendance.record(db, course.id, _day(offset), status, notify=False)
    return person


def test_students_who_went_quiet_are_found_with_the_reason(db):
    P, A = AttendanceStatus.PRESENT, AttendanceStatus.ABSENT_UNAUTHORIZED
    _in_gym(db, "منظم", -20, [(-6, P), (-1, P)])
    _in_gym(db, "تازه", -2, [])
    never = _in_gym(db, "نیامده", -10, [])
    quiet = _in_gym(db, "ساکت", -40, [(-30, P), (-20, P)])
    absent = _in_gym(db, "غایب", -20, [(-10, P), (-5, A), (-2, A)])
    # A correction wins: she did come.
    fixed = _in_gym(db, "اصلاح", -20, [(-10, P), (-5, A), (-2, A)])
    attendance.record(db, courses.active_course(db, fixed.id).id, _day(-2), P, notify=False)
    away = _in_gym(db, "سفر", -40, [(-30, P)])
    courses.active_course(db, away.id).travel_declared = True
    db.commit()
    found = {row.person.id: row for row in retention.at_risk(db)}
    assert set(found) == {never.id, quiet.id, absent.id}
    assert found[never.id].high and found[quiet.id].high and not found[absent.id].high
    assert found[quiet.id].reasons == [G.RISK_QUIET.format(n=20)]
    crm.add_note(db, quiet.id, "زنگ زدم")
    assert [row.contacted for row in retention.at_risk(db)] == [False, False, True]


# --- campaigns ---


def test_a_campaign_reaches_its_group_once_and_shows_what_came_back(db, coach, sent):
    code = discounts.save(db, None, "BACK", percent=30)
    gone, again, no_bot = _student(db, "نگار", "900"), _student(db, "سارا", "901"), _student(db, "علی")
    for person in (gone, again, no_bot):
        courses.create_term(db, person.id, _day(-90), _day(-40), 100)
        courses.finish_ended_terms(db)
    courses.create_term(db, again.id, _day(-1), _day(30), 100)  # renewed: not in the group
    rows = coach.get("/api/admin/growth/audiences/ended_long").json()
    assert {(r["name"], r["status"]) for r in rows} == {("نگار", "send"), ("علی", "no_bot")}
    body = {"title": "برگشت", "audience": "ended_long", "text": "سلام {نام}: {کد} {لینک}", "code_id": code.id}
    assert coach.post("/api/admin/growth/campaigns", json=body).status_code == 201
    assert sent == [("900", "سلام نگار: BACK https://gym.example.com/login?order=true&code=BACK" + G.STOP_LINE)]
    # Pressed twice: the week's rest keeps it from going out again.
    assert coach.post("/api/admin/growth/campaigns", json=body).status_code == 409
    assert len(sent) == 1 and db.query(Campaign).count() == 1
    payments.record(db, gone.id, 700_000, PaymentKind.TUITION, _day(0), notify=False)
    row = coach.get("/api/admin/growth/campaigns").json()[0]
    assert (row["delivered"], row["returned"], row["revenue"]) == (1, 1, 700_000)
    assert coach.post("/api/admin/growth/campaigns", json={**body, "include_recent": True}).status_code == 201


def test_a_campaign_is_checked_before_anything_is_sent(db, coach, sent):
    _student(db, "نگار", "900")
    settings_service.set_value(db, KEY_REFERRAL_ON, "1")
    invite = discounts.invite_code(db, _student(db, "سارا"))
    for title, text, code_id in (("", "سلام", None), ("ع", " ", None), ("ع", "کد: {کد}", None), ("ع", "سلام", invite.id)):
        with pytest.raises((ValidationError, ConflictError)):
            campaigns.send(db, title, "all", text, code_id)
    assert db.query(Notification).count() == 0 and sent == []
    code = discounts.save(db, None, "HELLO", percent=5)
    assert campaigns.send(db, "ع", "all", "سلام", code.id).text.endswith("{کد}")  # never forgotten


def test_groups_hold_the_right_people(db, product):
    born = _student(db, "تولد")
    jy, jm, jd = gregorian_to_jalali(*(_day(3).timetuple()[:3]))
    db.add(BodyProfile(person_id=born.id, birth_date=jalali_to_gregorian(jy - 25, jm, min(jd, 29))))
    db.commit()
    waiting = _student(db, "منتظر")
    order = _order(db, waiting, product)
    order.created_at = datetime.now() - timedelta(days=3)
    db.commit()
    fan = _student(db, "وفادار")
    courses.create_term(db, fan.id, _day(-60), _day(-30))
    courses.finish_ended_terms(db)
    courses.create_term(db, fan.id, _day(-20), _day(20), 5_000)
    names = {key: {p.name for p in campaigns.audience(db, key)} for key in G.AUDIENCES}
    assert names["unpaid_order"] == {"منتظر"} and names["loyal"] == {"وفادار"} == names["debtors"]
    assert names["never_bought"] == {"تولد"}
    assert "تولد" in names["birthday"] and "وفادار" not in names["birthday"]
    persons.set_active(db, fan.id, False)
    assert campaigns.audience(db, "loyal") == []


# --- the report and the advice ---


def test_the_report_follows_a_lead_to_its_money(db, coach, product):
    lead = crm.create_lead(db, "مینا", "09121112233", LeadSource.INSTAGRAM)
    person = crm.convert_lead(db, lead.id).person
    payments.record(db, person.id, 2_000_000, PaymentKind.OTHER, _day(0), notify=False)
    payments.record(db, person.id, -500_000, PaymentKind.OTHER, _day(0), notify=False)
    lost = crm.create_lead(db, "پدرام", source=LeadSource.INSTAGRAM)
    lost_url = f"/api/admin/leads/{lost.id}"
    shown = coach.patch(lost_url, json={"status": "LOST", "lost_reason": "PRICE", "value": 900}).json()
    assert (shown["lost_reason"], shown["value"]) == ("PRICE", 900)
    crm.set_lead_value(db, crm.create_lead(db, "سارا").id, 3_000_000)
    paid = _order(db, _student(db, "نگار"), product)
    coach.post(f"/api/admin/site-registrations/{paid.id}/approve", json={"amount": 950_000})
    _order(db, _student(db, "علی"), product)
    data = coach.get("/api/admin/growth/report?days=30").json()
    assert data["sources"][0] == {"source": "INSTAGRAM", "label": "اینستاگرام", "leads": 2, "won": 1, "revenue": 1_500_000}
    assert data["lost"] == [{"reason": "PRICE", "label": "قیمت", "count": 1}]
    assert (data["pipeline"], data["open_leads"]) == (3_000_000, 1)
    assert data["products"] == [{"title": "سه ماهه", "orders": 2, "paid": 1, "revenue": 950_000}]
    assert (data["orders"], data["waiting_receipt"], data["average"]) == (2, 1, 950_000)
    db.expire_all()
    crm.set_lead_status(db, lost.id, LeadStatus.NEW)
    assert crm.get_lead(db, lost.id).lost_reason is None
    assert crm.set_lead_status(db, lost.id, LeadStatus.LOST, LostReason.TIME).lost_reason == LostReason.TIME


def test_advice_points_at_what_waits_and_falls_silent_when_done(db, coach):
    keys = {row["key"] for row in coach.get("/api/admin/growth/suggestions").json()["rows"]}
    assert keys == {"referral", "no_products", "check_in_off", "goal"}
    settings = coach.get("/api/admin/growth/settings").json()
    assert settings["checkin_on"] is False and settings["referral_on"] is False
    settings |= {"checkin_on": True, "referral_on": True, "sales_goal": 10_000_000}
    assert coach.put("/api/admin/growth/settings", json=settings).json() == settings
    catalog.save_product(db, None, "سه ماهه", PRICE)
    assert sales.suggestions(db) == []
    _student(db, "نگار")
    row = coach.get("/api/admin/growth/suggestions").json()["rows"][0]
    assert (row["key"], row["count"], row["wants_code"]) == ("never_bought", 1, True)
    assert row["title"].startswith("1 نفر")


def test_the_goal_counts_what_is_left_for_each_day(db):
    settings_service.set_value(db, KEY_SALES_GOAL, "1000")
    goal = sales.goal(db)
    assert goal["left"] == 1000 and goal["per_day"] * goal["days"] >= 1000
    payments.record(db, _student(db, "نگار").id, 5_000, PaymentKind.OTHER, _day(0), notify=False)
    assert sales.goal(db)["left"] == 0


def test_every_message_the_advice_offers_can_be_sent(db, coach):
    """A key of the copy that the services do not know would only fail in front of the coach."""
    assert set(G.AUDIENCES) == set(campaigns._FIND)
    for title, body, text in G.SUGGESTIONS.values():
        assert title and body
        rendered = campaigns.render(text or "", "نگار", "CODE")
        assert "{" not in rendered


def test_a_student_cannot_open_the_coachs_pages(db, coach):
    me = _api(db, _student(db, "نگار", "900"), "900")
    for page in ("settings", "suggestions", "at-risk", "audiences", "campaigns", "codes", "report"):
        assert me.get(f"/api/admin/growth/{page}").status_code == 403
    assert me.get("/api/admin/weekly-check-ins").status_code == 403


def test_a_student_who_wants_no_campaigns_gets_none(db, coach, sent):
    person, other = _student(db, "نگار", "900"), _student(db, "سارا", "901")
    me = _api(db, person, "900")
    assert me.get("/api/me/campaigns").json() == {"on": True}
    assert me.put("/api/me/campaigns", json={"on": False}).json() == {"on": False}
    rows = coach.get("/api/admin/growth/audiences/all?include_recent=true").json()
    assert {r["person_id"]: r["status"] for r in rows} == {person.id: "stopped", other.id: "send"}
    body = {"title": "عید", "audience": "all", "text": "سلام {نام}", "include_recent": True}
    assert coach.post("/api/admin/growth/campaigns", json=body).status_code == 201
    assert [chat for chat, _ in sent] == ["901"] and sent[0][1] == "سلام سارا" + G.STOP_LINE
