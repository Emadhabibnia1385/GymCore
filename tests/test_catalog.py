"""One list of courses: the coach edits it, a student orders from it, the website reads it."""

from datetime import date

import pytest

from app.api import web_site
from app.copy import site_texts as S
from app.core import clock
from app.models import (
    BodyMeasurement,
    BodyPhoto,
    FollowUp,
    Payment,
    Person,
    Product,
    SiteRegistration,
)
from app.services import packages, persons, settings, web_accounts
from tests.test_site_registrations import _admin, _login, _png, _send, api  # noqa: F401

BODY = {"gender": "FEMALE", "birth_date": "1995-04-12", "height_cm": 165, "weight": 60,
        "sizes": {"waist": 70}}


@pytest.fixture()
def shop(db, api):  # noqa: F811
    """A coach with one course and two questions, and a student who signed up in the panel."""
    from fastapi.testclient import TestClient

    from app.api.main import app
    web_accounts.signups.reset()
    coach = _admin(db)
    package = packages.create(db, "پکیج", None)
    coach.post("/api/admin/catalog/products", json={
        "title": "سه ماهه", "price": 1_400_000, "package_id": package.id})
    coach.post("/api/admin/catalog/questions", json={
        "label": "سیگار؟", "kind": "CHOICE", "options": ["بله", "خیر"], "required": True})
    view = coach.post("/api/admin/catalog/questions", json={
        "label": "روزها", "kind": "MULTI", "options": ["شنبه", "یکشنبه"]}).json()
    me = TestClient(app)
    assert me.get("/api/auth/config").json()["orders_open"] is True
    me.post("/api/auth/register", json={
        "name": "مینا", "username": "mina", "password": "a-long-password-1"})
    smoke, days = (q["id"] for q in view["questions"])
    order = {**BODY, "product_id": view["products"][0]["id"], "phone": "09350000001",
             "answers": {smoke: "خیر", days: ["شنبه"]}}
    return coach, me, order, smoke


def test_an_order_in_the_panel_is_the_same_as_one_from_the_website(db, shop):
    coach, me, order, _ = shop
    form = me.get("/api/me/order-form").json()
    assert form["products"][0]["price"] == 1_400_000 and form["ask_phone"] is True
    made = me.post("/api/me/orders", json=order)
    assert made.status_code == 201
    number = made.json()["id"]
    assert me.post(f"/api/me/orders/{number}/photos/1", files=_png()).status_code == 204
    assert db.query(BodyPhoto).count() == 1
    me.post(f"/api/me/orders/{number}/receipt", files=_png())
    row = coach.get("/api/admin/site-registrations?waiting=true").json()[0]
    assert (row["id"], row["amount"], row["confirmed"]) == (number, 1_400_000, True)
    seen = coach.get(f"/api/admin/site-registrations/{number}").json()
    assert seen["answers"] == [{"label": "سیگار؟", "value": "خیر"},
                               {"label": "روزها", "value": ["شنبه"]}]
    assert seen["package_id"] is not None  # the course's own package is offered
    assert db.query(BodyMeasurement).one().waist == 70
    assert db.query(Person).filter(Person.name == "مینا").one().phone is None  # typed, not proven
    assert db.query(FollowUp).filter(FollowUp.note.contains("سه ماهه")).count() == 1
    coach.post(f"/api/admin/site-registrations/{number}/approve", json={"amount": 1_400_000})
    assert db.query(Payment).one().amount == 1_400_000
    assert me.get("/api/me/order-form").json()["known"]["weight"] == 60  # the next one is shorter
    assert me.post("/api/me/orders", json=order).status_code == 201
    assert [r.intent.value for r in db.query(SiteRegistration).order_by(SiteRegistration.id)] == [
        "SIGNUP", "RENEWAL"]


def test_the_price_is_the_panels_and_the_answers_are_checked(db, shop):
    coach, me, order, smoke = shop
    assert me.post("/api/me/orders", json={**order, "amount": 1}).status_code == 201
    assert db.query(SiteRegistration).one().amount == 1_400_000
    again = me.post("/api/me/orders", json=order)
    assert again.status_code == 409 and again.json()["detail"] == S.ORDER_OPEN
    number = db.query(SiteRegistration).one().id
    assert me.post(f"/api/me/orders/{number}/cancel").json()["rows"] == []
    assert me.post(f"/api/me/orders/{number}/cancel").status_code == 409
    assert me.post(f"/api/me/orders/{number}/receipt", files=_png()).status_code == 409
    for wrong in ({}, {smoke: "شاید"}, {smoke: ["بله", "شاید"]}):
        assert me.post("/api/me/orders", json={**order, "answers": wrong}).status_code == 422
    coach.put(f"/api/admin/catalog/products/{order['product_id']}", json={
        "title": "سه ماهه", "price": 5, "active": False})
    assert me.post("/api/me/orders", json=order).status_code == 404


def test_one_student_cannot_touch_anothers_order(db, shop):
    _, me, order, _ = shop
    number = me.post("/api/me/orders", json=order).json()["id"]
    from fastapi.testclient import TestClient

    from app.api.main import app
    other = TestClient(app)
    other.post("/api/auth/register", json={
        "name": "علی", "username": "alii", "password": "a-long-password-1"})
    assert other.post(f"/api/me/orders/{number}/cancel").status_code == 404
    assert other.post(f"/api/me/orders/{number}/photos/1", files=_png()).status_code == 404
    assert other.get("/api/admin/catalog").status_code == 403


def test_the_website_reads_the_list_and_copies_its_own_in_once(db, api, shop):  # noqa: F811
    from app.core.config import get_settings
    key = {"Authorization": f"Bearer {get_settings().site_api_key}"}
    assert api.get("/api/site/catalog").status_code == 401
    assert [p["title"] for p in api.get("/api/site/catalog", headers=key).json()] == ["سه ماهه"]
    theirs = {"products": [{"title": "سه ماهه", "price": 9}, {"title": "یک ماهه", "price": 500_000},
                           {"title": "رایگان", "price": 0}],
              "questions": [{"label": "روزها", "kind": "TEXT"}, {"label": "ناقص", "kind": "CHOICE"},
                            {"label": "شغل دوم", "kind": "TEXT"}]}
    assert api.post("/api/site/catalog", headers=key, json=theirs).json() == {"added": 2}
    assert api.post("/api/site/catalog", headers=key, json=theirs).json() == {"added": 0}
    assert db.query(Product).filter(Product.title == "سه ماهه").one().price == 1_400_000


def test_a_website_order_of_a_known_course_offers_its_package(db, api, shop):  # noqa: F811
    web_site.submissions.reset()
    coach = shop[0]
    _login(_send(api, order={"product": "سه ماهه", "amount": 1_000_000}))
    row = db.query(SiteRegistration).one()
    assert row.product_id is not None and row.amount == 1_000_000
    seen = coach.get(f"/api/admin/site-registrations/{row.id}").json()
    assert seen["package_id"] is not None


def test_the_coach_orders_the_list_and_a_deleted_course_keeps_its_orders(db, shop):
    coach, me, order, _ = shop
    coach.post("/api/admin/catalog/products", json={"title": "یک ماهه", "price": 5})
    same = coach.post("/api/admin/catalog/products", json={"title": "یک ماهه", "price": 6})
    assert same.status_code == 409
    second = coach.get("/api/admin/catalog").json()["products"][1]["id"]
    moved = coach.post(f"/api/admin/catalog/products/{second}/move", json={"direction": -1}).json()
    assert [p["title"] for p in moved["products"]] == ["یک ماهه", "سه ماهه"]
    me.post("/api/me/orders", json=order)
    coach.delete(f"/api/admin/catalog/products/{order['product_id']}")
    assert me.get("/api/me/orders").json()["rows"][0]["product"] == "سه ماهه"
    persons.delete(db, db.query(SiteRegistration).one().person_id)
    assert db.query(SiteRegistration).count() == 0


@pytest.mark.parametrize(("day", "season"), [
    (date(2026, 3, 21), "بهار"), (date(2026, 6, 21), "بهار"), (date(2026, 6, 22), "تابستان"),
    (date(2026, 9, 23), "پاییز"), (date(2026, 12, 21), "پاییز"), (date(2026, 12, 22), "زمستان"),
    (date(2027, 3, 20), "زمستان"),
])
def test_the_order_page_names_the_season_of_the_day(db, shop, monkeypatch, day, season):
    _, me, _, _ = shop
    monkeypatch.setattr(clock, "today", lambda: day)
    title = me.get("/api/me/order-form").json()["title"]
    assert title == f"دورهٔ {season} را با ما شروع کن"


def test_the_order_page_carries_the_coachs_words(db, shop):
    _, me, _, _ = shop
    settings.set_value(db, "order_title", "دورهٔ ویژه")
    settings.set_value(db, "order_text", " ")  # emptied: the page is never left without words
    form = me.get("/api/me/order-form").json()
    assert (form["title"], form["text"]) == ("دورهٔ ویژه", settings.default_value("order_text"))
