"""Paying at the bank: only the gateway's word counts, and one payment is booked once."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.main import app
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ConflictError, UnavailableError, ValidationError
from app.models import (
    Course,
    CourseStatus,
    OnlineFor,
    OnlinePayment,
    OnlineStatus,
    OrderStatus,
    Payment,
    Platform,
    Setting,
    SiteIntent,
    SiteRegistration,
)
from app.models.setting import KEY_GATEWAY_CODE
from app.services import auth as auth_service
from app.services import (
    catalog,
    courses,
    gateways,
    online_payments,
    payments,
    persons,
    receipts,
    web_auth,
)
from app.services import classes as classes_service
from app.services import identities as identities_service

CODE = "12345678-1234-1234-1234-1234567890ab"


class Bank:
    """Zarinpal and Zibal, as their own SDKs describe them."""

    def __init__(self):
        self.paid, self.down, self.asked, self.opened = set(), False, [], 0

    def __call__(self, url, body):
        self.asked.append((url, body))
        if self.down:
            raise UnavailableError("down")
        number = str(body.get("authority") or body.get("trackId") or "")
        if url.endswith("request.json"):
            self.opened += 1
            return {"data": {"code": 100, "authority": f"A{self.opened}"}, "errors": []}
        if url.endswith("verify.json"):
            if number in self.paid:
                return {"data": {"code": 100, "ref_id": 777, "card_pan": "6037-****-1"},
                        "errors": []}
            return {"data": [], "errors": {"code": -51, "message": "no"}}
        if url.endswith("/v1/request"):
            self.opened += 1
            return {"result": 100, "trackId": self.opened}
        if number in self.paid:
            return {"result": 100, "status": 1, "amount": self.amount, "refNumber": 88}
        return {"result": 202}


@pytest.fixture()
def bank(monkeypatch, db, tmp_path):
    made = Bank()
    monkeypatch.setattr(gateways, "_post", made)
    monkeypatch.setattr(get_settings(), "app_base_url", "https://gym.example")
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)
    online_payments.connect(db, "zarinpal", CODE)
    online_payments.switch(db, True)
    made.opened = 0
    return made


@pytest.fixture()
def sara(db):
    return persons.create(db, name="سارا", phone="09121112233")


@pytest.fixture()
def course(db, sara):
    kind = classes_service.list_class_types(db, only_active=True)[0]
    return courses.create(
        db, client_id=sara.id, class_type_id=kind.id, sessions_total=12, tuition=1_000_000,
        start_date=clock.today(), weekdays="0", class_times="0@18:00",
    )


def _api(db, person, telegram=None):
    api = TestClient(app, follow_redirects=False)
    api.cookies.set("gc_session", web_auth.start_session(db, person, telegram))
    return api


def _pay(api, purpose, target):
    return api.post("/api/me/payments/online", json={"purpose": purpose, "id": target})


def _row(db):
    db.expire_all()
    return db.scalars(select(OnlinePayment).order_by(OnlinePayment.id.desc())).first()


def _money(db):
    return [p.amount for p in db.scalars(select(Payment).order_by(Payment.id))]


def test_a_debt_is_paid_once_however_often_the_bank_sends_them_back(db, bank, sara, course):
    api = _api(db, sara)
    assert api.get("/api/me/payments").json()["online"] is True
    url = _pay(api, "COURSE", course.id).json()["url"]
    assert url == "https://payment.zarinpal.com/pg/StartPay/A1"
    sent = bank.asked[-1][1]
    assert (sent["amount"], sent["currency"]) == (10_000_000, "IRR")  # a million Toman
    token = _row(db).token
    assert sent["callback_url"] == f"https://gym.example/api/pay/{token}/return"

    bank.paid.add("A1")
    for _ in range(3):
        back = TestClient(app, follow_redirects=False).get(
            f"/api/pay/{token}/return?Authority=A1&Status=OK"
        )
        assert (back.status_code, back.headers["location"]) == (303, f"/pay/{token}")
    assert _money(db) == [1_000_000]
    assert payments.course_balance(db, course)["outstanding"] == 0
    seen = TestClient(app).get(f"/api/pay/{token}").json()
    assert seen == {
        "status": "PAID", "amount": 1_000_000, "reference": "777", "gateway": "زرین‌پال",
    }
    assert _pay(api, "COURSE", course.id).status_code == 409


def test_what_the_address_says_is_not_believed(db, bank, sara, course):
    _pay(_api(db, sara), "COURSE", course.id)
    token = _row(db).token
    TestClient(app, follow_redirects=False).get(f"/api/pay/{token}/return?Status=OK")
    assert _row(db).status == OnlineStatus.FAILED and _money(db) == []
    # The bank was slow, and now says yes: the money is not lost.
    bank.paid.add("A1")
    TestClient(app, follow_redirects=False).get(f"/api/pay/{token}/return?Status=NOK")
    assert _row(db).status == OnlineStatus.PAID and _money(db) == [1_000_000]


def test_a_closed_browser_is_finished_by_the_worker(db, bank, sara, course):
    _pay(_api(db, sara), "COURSE", course.id)
    bank.paid.add("A1")
    assert online_payments.follow_up(db) == 0  # they may still be at the bank
    bank.down = True
    assert online_payments.follow_up(db, datetime.now(UTC) + timedelta(minutes=5)) == 0
    assert _row(db).status == OnlineStatus.STARTED
    bank.down = False
    assert online_payments.follow_up(db, datetime.now(UTC) + timedelta(minutes=5)) == 1
    assert _money(db) == [1_000_000]


def test_money_that_could_not_be_booked_is_booked_later(db, bank, sara, course, monkeypatch):
    _pay(_api(db, sara), "COURSE", course.id)
    bank.paid.add("A1")
    token = _row(db).token
    with monkeypatch.context() as broken:
        broken.setattr(payments, "record", lambda *a, **k: 1 / 0)
        online_payments.settle(db, online_payments.by_token(db, token), back=True)
    assert _row(db).status == OnlineStatus.VERIFIED and _money(db) == []
    assert online_payments.follow_up(db) == 1
    assert _money(db) == [1_000_000] and _row(db).status == OnlineStatus.PAID


def test_a_silent_gateway_ends_as_unknown_not_as_unpaid(db, bank, sara, course):
    _pay(_api(db, sara), "COURSE", course.id)
    bank.down = True
    online_payments.follow_up(db, datetime.now(UTC) + timedelta(days=2))
    assert _row(db).status == OnlineStatus.UNKNOWN
    bank.down = False
    bank.paid.add("A1")
    online_payments.ask_again(db, _row(db).id)
    assert _money(db) == [1_000_000]


def test_paying_again_first_asks_about_the_one_before(db, bank, sara, course):
    api = _api(db, sara)
    _pay(api, "COURSE", course.id)
    bank.paid.add("A1")
    assert _pay(api, "COURSE", course.id).status_code == 409
    assert _money(db) == [1_000_000] and bank.opened == 1


def test_the_next_period_opens_when_it_is_paid(db, bank, sara, course):
    courses.set_next_fees(db, course.id, 1_200_000, 0)
    course.status = CourseStatus.FINISHED
    db.commit()
    _pay(_api(db, sara), "NEXT", course.id)
    bank.paid.add("A1")
    online_payments.settle(db, _row(db))
    newer = db.scalars(select(Course).order_by(Course.id.desc())).first()
    assert newer.id != course.id and newer.tuition == 1_200_000
    assert payments.course_balance(db, newer)["outstanding"] == 0


def _order(db, person, product):
    row = SiteRegistration(
        source_key="panel-1", intent=SiteIntent.SIGNUP, mode="panel", name=person.name,
        payload='{"person": {}, "answers": [], "files": []}', product=product.title,
        product_id=product.id, amount=product.price, order_status=OrderStatus.PENDING,
        person_id=person.id, confirmed=True,
    )
    db.add(row)
    db.commit()
    return row


def test_a_bought_course_opens_by_itself(db, bank, sara):
    product = catalog.save_product(db, None, "آنلاین یک‌ماهه", 900_000, days=30)
    order = _order(db, sara, product)
    api = _api(db, sara)
    assert api.get("/api/me/orders").json()["online"] is True
    _pay(api, "ORDER", order.id)
    bank.paid.add("A1")
    online_payments.settle(db, _row(db))
    db.refresh(order)
    assert order.order_status == OrderStatus.APPROVED
    opened = db.scalar(select(Course).where(Course.client_id == sara.id))
    assert (opened.end_date - opened.start_date).days == 30
    assert _money(db) == [900_000] and _row(db).warning is None


def test_money_for_an_order_cancelled_meanwhile_is_kept_and_flagged(db, bank, sara):
    order = _order(db, sara, catalog.save_product(db, None, "آنلاین", 900_000, days=30))
    _pay(_api(db, sara), "ORDER", order.id)
    order.order_status = OrderStatus.CANCELLED
    db.commit()
    bank.paid.add("A1")
    online_payments.settle(db, _row(db))
    assert _money(db) == [900_000] and _row(db).warning
    assert db.scalar(select(Course).where(Course.client_id == sara.id)) is None


def test_a_receipt_already_sent_is_not_paid_twice(db, bank, sara, course):
    import io

    from PIL import Image

    picture = io.BytesIO()
    Image.new("RGB", (40, 60), "white").save(picture, "PNG")
    receipts.submit(db, sara, course.id, 1_000_000, picture.getvalue())
    assert _pay(_api(db, sara), "COURSE", course.id).status_code == 409


def test_nobody_pays_or_learns_anything_of_another(db, bank, sara, course):
    other = _api(db, persons.create(db, name="مینا"))
    assert _pay(other, "COURSE", course.id).status_code == 404
    assert _pay(other, "ORDER", 1).status_code == 404
    assert TestClient(app).get("/api/pay/none").status_code == 404
    assert bank.opened == 0


def test_the_code_is_checked_sealed_and_never_shown(db, bank):
    coach = identities_service.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    auth_service.sync_owner_role(db, Platform.TELEGRAM, "111", coach)
    api = _api(db, coach, "111")
    seen = api.get("/api/admin/gateway")
    assert seen.json() == {
        "provider": "zarinpal", "code_end": "90ab", "on": True, "has_address": True,
    }
    assert CODE not in db.get(Setting, KEY_GATEWAY_CODE).value
    with pytest.raises(ValidationError):
        online_payments.connect(db, "zibal", "zibal")  # its trial code moves no money
    # Another gateway starts switched off.
    api.put("/api/admin/gateway", json={"provider": "zibal", "code": "5f1a2b3c4d5e6f7a8b9c0d1e"})
    assert api.get("/api/admin/gateway").json()["on"] is False
    api.delete("/api/admin/gateway")
    with pytest.raises(ConflictError):
        online_payments.switch(db, True)


def test_a_code_the_gateway_refuses_is_not_saved(db, bank, monkeypatch):
    online_payments.disconnect(db)
    monkeypatch.setattr(
        gateways, "_post", lambda url, body: {"data": [], "errors": {"code": -11}}
    )
    with pytest.raises(UnavailableError, match="فعال نیست"):
        online_payments.connect(db, "zarinpal", CODE)
    assert online_payments.config(db) is None


def test_zibal_must_name_the_same_amount(bank):
    zibal = gateways.Config("zibal", "5f1a2b3c4d5e6f7a8b9c0d1e")
    started = gateways.start(zibal, 5_000, "https://gym.example/x", "x")
    assert started.url.endswith("/start/1")
    assert gateways.verify(zibal, started.authority, 5_000).paid is False
    bank.paid.add(started.authority)
    bank.amount = 50_000
    assert gateways.verify(zibal, started.authority, 5_000).reference == "88"
    bank.amount = 10
    with pytest.raises(UnavailableError):
        gateways.verify(zibal, started.authority, 5_000)


def test_switched_off_nothing_starts(db, bank, sara, course):
    online_payments.switch(db, False)
    api = _api(db, sara)
    assert api.get("/api/me/payments").json()["online"] is False
    assert _pay(api, OnlineFor.COURSE.value, course.id).status_code == 409
