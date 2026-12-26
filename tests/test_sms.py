"""Text messages: only where no bot reaches, by day, within the ceiling, never twice."""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.main import app
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ConflictError, UnavailableError, ValidationError
from app.models import NotificationKind, Platform, Setting, SmsMessage, SmsStatus
from app.models.setting import KEY_SMS_KEY
from app.notifications import service as ledger
from app.services import identities as identities_service
from app.services import notifications, persons, sms, web_auth
from app.services import sms_panels as panels

KEY = "4A5B6C7D8E9F4A5B6C7D8E9F"


class Panel:
    def __init__(self):
        self.sent, self.fail, self.state = [], None, 10

    def __call__(self, method, url, **more):
        if url.endswith("account/info.json"):
            return 200, {"return": {"status": 200}, "entries": {"remaincredit": 12345}}
        if self.fail:
            if isinstance(self.fail, Exception):
                raise self.fail
            return self.fail, {"return": {"status": self.fail, "message": "نشد"}}
        if url.endswith("sms/status.json"):
            return 200, {"return": {"status": 200}, "entries": [{"status": self.state}]}
        if url.endswith("send/bulk"):
            self.sent.append(more["json"]["messageText"])
            return 200, {"status": 1, "data": {"messageIds": [5]}}
        self.sent.append((more["data"]["receptor"], more["data"]["message"]))
        return 200, {"return": {"status": 200}, "entries": [{"messageid": len(self.sent)}]}


@pytest.fixture()
def panel(db, monkeypatch):
    made = Panel()
    monkeypatch.setattr(panels, "_call", made)
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "app_base_url", "https://gym.example")
    _hour(monkeypatch, 12)
    assert "12,345" in sms.connect(db, "kavenegar", KEY, "10004346")
    sms.switch(db, True, 100)
    return made


def _hour(monkeypatch, hour):
    now = clock.local_now().replace(hour=hour)
    monkeypatch.setattr(clock, "local_now", lambda moment=None: now if moment is None else
                        moment.astimezone(now.tzinfo) if moment.tzinfo else now)


@pytest.fixture()
def mina(db):
    return persons.create(db, name="مینا", phone="09121112233")


def _rows(db):
    db.expire_all()
    return list(db.scalars(select(SmsMessage).order_by(SmsMessage.id)))


def test_only_who_has_no_bot_and_only_what_is_worth_it(db, panel, mina):
    with_bot = identities_service.get_or_create_person(db, Platform.BALE, "900", "نگار")
    with_bot.phone = "09120000000"
    abroad = persons.create(db, name="رضا", phone="+447700900123")
    db.commit()
    for person in (mina, with_bot, abroad):
        notifications.notify_person(db, person, "پرداختت رسید ✅\n\nمبلغ: ۱۰", by_sms=True)
        notifications.notify_person(db, person, "جلسه ثبت شد")
    assert sms.dispatch(db) == 1
    assert panel.sent == [("09121112233", "پرداختت رسید\nمبلغ: ۱۰")]
    assert notifications.reaches(db, mina) and not notifications.reaches(db, abroad)


def test_a_queued_reminder_goes_by_sms_but_a_campaign_does_not(db, panel, mina):
    for kind in (NotificationKind.PAYMENT_REMINDER, NotificationKind.BROADCAST):
        ledger.deliver(db, ledger.queue(db, mina.id, kind, kind.value))
    assert [r.text for r in _rows(db)] == ["PAYMENT_REMINDER"]


def test_not_at_night_and_not_over_the_ceiling(db, panel, mina, monkeypatch):
    sms.switch(db, True, 2)
    for n in range(3):
        sms.queue(db, mina, f"پیام {n}")
    _hour(monkeypatch, 23)
    assert sms.dispatch(db) == 0
    _hour(monkeypatch, 12)
    assert sms.dispatch(db) == 2 and sms.dispatch(db) == 0
    assert [r.status for r in _rows(db)] == [SmsStatus.SENT, SmsStatus.SENT, SmsStatus.QUEUED]


def test_an_empty_account_keeps_the_queue_and_says_why(db, panel, mina):
    sms.queue(db, mina, "یک")
    panel.fail = 418
    assert sms.dispatch(db) == 0
    assert _rows(db)[0].status == SmsStatus.QUEUED and "418" in sms.problem(db)
    panel.fail = None
    assert sms.dispatch(db) == 1 and sms.problem(db) is None


@pytest.mark.parametrize("fault", [panels.Unclear("?"), 411])
def test_what_may_have_gone_or_never_will_is_not_tried_again(db, panel, mina, fault):
    sms.queue(db, mina, "یک")
    panel.fail = fault
    sms.dispatch(db)
    panel.fail = None
    assert sms.dispatch(db) == 0 and _rows(db)[0].status == SmsStatus.FAILED


def test_out_of_reach_it_waits_and_after_two_days_it_is_given_up(db, panel, mina):
    sms.queue(db, mina, "یک")
    panel.fail = UnavailableError("down")
    sms.dispatch(db)
    row = _rows(db)[0]
    assert row.status == SmsStatus.QUEUED
    row.created_at = datetime(2020, 1, 1)
    db.commit()
    panel.fail = None
    assert sms.dispatch(db) == 0 and _rows(db)[0].status == SmsStatus.FAILED


def test_the_panel_is_asked_what_arrived(db, panel, mina):
    sms.queue(db, mina, "یک")
    sms.dispatch(db)
    sms.follow_up(db)
    assert _rows(db)[0].status == SmsStatus.SENT  # too early to ask
    row = _rows(db)[0]
    row.sent_at -= timedelta(hours=1)
    db.commit()
    sms.follow_up(db)
    assert _rows(db)[0].status == SmsStatus.DELIVERED


def test_the_same_message_is_queued_once(db, panel, mina):
    assert sms.queue(db, mina, "یک", key="k") and not sms.queue(db, mina, "یک", key="k")


def test_a_long_message_is_cut_and_leads_to_the_panel(panel):
    text = sms.shorten("سلام 👋\n\n" + "کلمه " * 200)
    assert sms.parts_of(text) == 3 and "👋" not in text
    assert text.endswith("ادامه: https://gym.example")
    assert sms.shorten("نیم‌فاصله") == "نیم‌فاصله"


def test_a_student_can_turn_it_off(db, panel, mina):
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, mina, None))
    assert api.get("/api/me/sms").json() == {"available": True, "on": True}
    api.put("/api/me/sms", json={"on": False})
    db.expire_all()
    assert not sms.queue(db, mina, "یک")


def test_the_key_is_sealed_and_a_wrong_one_is_refused(db, panel, mina):
    assert KEY not in db.get(Setting, KEY_SMS_KEY).value and sms.key_end(db) == "8E9F"
    for provider, key, line in (("x", KEY, "1000"), ("smsir", "short", "1000"),
                                ("smsir", KEY, "abc")):
        with pytest.raises(ValidationError):
            sms.connect(db, provider, key, line)
    sms.disconnect(db)
    assert not sms.queue(db, mina, "یک")
    with pytest.raises(ConflictError):
        sms.switch(db, True, 10)


def test_smsir_speaks_its_own_way(panel):
    assert panels.send(panels.Config("smsir", KEY, "3000"), "09121112233", "سلام") == "5"


def test_deleting_a_person_takes_their_messages(db, panel, mina):
    sms.queue(db, mina, "یک")
    persons.delete(db, mina.id)
    assert _rows(db) == []
