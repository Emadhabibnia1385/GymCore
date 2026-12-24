"""The calorie calculator gives what the coach's spreadsheet gives."""
# ruff: noqa: E501

import csv
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.core.config import get_settings
from app.core.exceptions import ValidationError
from app.models import Gender, Platform
from app.services import auth as auth_service
from app.services import food_lookup, food_units, foods, meals, notifications, nutrition, web_auth
from app.services import identities as identities_service
from app.services import persons as persons_service
from app.services.nutrition import Body, Day, Target


@pytest.fixture()
def coach(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    person = identities_service.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    auth_service.sync_owner_role(db, Platform.TELEGRAM, "111", person)
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, person, "111"))
    return api


def test_the_same_figures_as_the_spreadsheet():
    man = Body(Gender.MALE, 30, 172, 76, 17)
    assert nutrition.target(man, Day(1.5, 15, 2, 25)) == Target(1690, 2915, 126, 420, 81)
    assert nutrition.target(man, Day(1.2, 5, 1.7, 20)) == Target(1690, 2129, 107, 319, 47)


def test_a_woman_and_an_unknown_body_fat():
    woman = nutrition.target(Body(Gender.FEMALE, 31, 172, 76), Day(1.5, -10, 2, 25))
    assert woman.bmr == 1519 and woman.calories == 2051  # 1519 × 1.5 × 0.9
    assert woman.protein == 152  # the whole weight counts until body fat is measured


FORM = {"gender": "MALE", "age": 30, "height_cm": 172, "weight": 76, "body_fat": 17, "training": {"activity": 1.5, "change": 15, "protein": 2, "fat": 25}}


def test_preview_save_list_delete(db, coach):
    student = persons_service.create(db, name="سارا")
    url = f"/api/admin/students/{student.id}/nutrition"
    shown = coach.post("/api/admin/nutrition/preview", json=FORM).json()
    assert shown["training"]["calories"] == 2915 and shown["rest"] is None
    assert coach.get(url).json() == []  # a preview stores nothing
    rest = {"activity": 1.2, "change": 5, "protein": 1.7, "fat": 20}
    saved = coach.post(url, json={**FORM, "rest": rest, "note": " آب کافی "}).json()
    assert saved["result"]["rest"]["calories"] == 2129 and saved["note"] == "آب کافی"
    assert coach.get(url).json() == [saved]
    assert coach.delete(f"/api/admin/nutrition/{saved['id']}").status_code == 200
    assert coach.get(url).json() == []


@pytest.mark.parametrize("bad", [{"weight": 5}, {"age": 300}, {"training": {**FORM["training"], "protein": 4}}, {"training": {**FORM["training"], "fat": 50}}, {"training": {**FORM["training"], "activity": 3}}])
def test_what_is_outside_the_coachs_ranges_is_refused(coach, bad):
    assert coach.post("/api/admin/nutrition/preview", json={**FORM, **bad}).status_code == 422


def test_a_student_cannot_reach_it(db, coach):
    api = TestClient(app)
    student = persons_service.create(db, name="سارا")
    api.cookies.set("gc_session", web_auth.start_session(db, student, None))
    assert api.get(f"/api/admin/students/{student.id}/nutrition").status_code == 403


def _student_api(db, student):
    api = TestClient(app)
    api.cookies.set("gc_session", web_auth.start_session(db, student, None))
    return api


def test_the_student_sees_a_plan_only_while_it_is_sent(db, coach):
    student, other = persons_service.create(db, name="سارا"), persons_service.create(db, name="مینا")
    plan = coach.post(f"/api/admin/students/{student.id}/nutrition", json=FORM).json()
    mine, page = _student_api(db, student), f"/api/me/nutrition/{plan['id']}"
    assert mine.get(page).status_code == 404 and mine.get("/api/me/programs").json() == []
    assert coach.post(f"/api/admin/nutrition/{plan['id']}/send").status_code == 200
    assert mine.get(page).json()["result"]["training"]["calories"] == 2915
    assert [p["nutrition_id"] for p in mine.get("/api/me/programs").json()] == [plan["id"]]
    file = mine.get(f"{page}/pdf")
    assert file.headers["content-type"] == "application/pdf" and file.content.startswith(b"%PDF")
    assert _student_api(db, other).get(page).status_code == 404  # nobody else's
    assert _student_api(db, other).get(f"{page}/pdf").status_code == 404
    assert coach.delete(f"/api/admin/nutrition/{plan['id']}").status_code == 409  # take it back first
    coach.post(f"/api/admin/nutrition/{plan['id']}/unsend")
    assert mine.get(page).status_code == 404 and mine.get(f"{page}/pdf").status_code == 404
    assert coach.delete(f"/api/admin/nutrition/{plan['id']}").status_code == 200


@pytest.mark.parametrize("note", [None, "آب کافی " * 125])
@pytest.mark.parametrize("rest", [None, Day(1.2, 5, 1.7, 20)])
def test_the_pdf_is_always_one_page(db, note, rest):
    student = persons_service.create(db, name="سارا")
    plan = nutrition.save(db, student.id, Body(Gender.MALE, 30, 172, 76), Day(1.5, 15, 2, 25), rest, note)
    assert nutrition.pdf(plan).count(b"/Type /Page\n") == 1


def test_a_chat_that_refuses_the_file_gets_the_figures_in_words(db):
    student = persons_service.create(db, name="سارا")
    plan = nutrition.save(db, student.id, Body(Gender.MALE, 30, 172, 76, 17), Day(1.5, 15, 2, 25), None, "آب کافی")
    [text] = nutrition.as_messages(plan)
    assert "2,915" in text and "126" in text and "آب کافی" in text
    assert "روز استراحت" not in text


def test_the_bot_delivers_the_plan_as_a_file(db):
    from app.bots.common import client_flow
    from app.bots.common.client import BotApiError

    student = persons_service.create(db, name="سارا")
    plan = nutrition.save(db, student.id, Body(Gender.MALE, 30, 172, 76, 17), Day(1.5, 15, 2, 25), None)
    nutrition.send(db, plan.id)
    sent = []

    class Client:
        refuse = False

        def send_document_path(self, chat, path, name, caption):
            if self.refuse:
                raise BotApiError("no")
            sent.append((name, path.read_bytes()[:4]))

    class Ctx:
        client = Client()

        def send(self, chat, text, *args, **kwargs):
            sent.append(text)

    client_flow._deliver_program(Ctx(), plan.assignment, "5", "caption")
    assert sent[0][0].startswith("سارا - ") and sent[0][1] == b"%PDF"
    Client.refuse = True
    client_flow._deliver_program(Ctx(), plan.assignment, "5", "caption")
    assert "2,915" in sent[1]


# --- the week of meals ---

EGG = {"name": "تخم‌مرغ", "unit": "عدد", "unit_grams": 50, "kcal": 155, "protein": 13, "carbs": 1.1, "fat": 11}
FOOD = {"name": "تخم‌مرغ", "units": [{"name": "عدد", "grams": 50}, {"name": "لیوان", "grams": 200}], "kcal": 155, "protein": 13, "carbs": 1.1, "fat": 11}


def _week(items, meals=5):
    return {
        "meals": [{"title": f"وعده {n}", "time": "ساعت 9"} for n in range(meals)],
        "days": [{"rest": n == 6, "meals": [list(items) for _ in range(meals)]} for n in range(7)],
    }


def test_the_food_bank_keeps_one_of_each_and_never_rewrites_a_plan(db, coach):
    food = coach.post("/api/admin/foods", json=FOOD).json()
    assert coach.post("/api/admin/foods", json=FOOD).status_code == 409
    student = persons_service.create(db, name="سارا")
    plan = coach.post(f"/api/admin/students/{student.id}/nutrition", json=FORM).json()
    week = _week([{**EGG, "amount": 3}])
    saved = coach.put(f"/api/admin/nutrition/{plan['id']}/week", json={"title": "دوره اول", "note": "آب", "week": week})
    assert saved.json()["title"] == "دوره اول"
    assert coach.put(f"/api/admin/foods/{food['id']}", json={**FOOD, "kcal": 999}).json()["kcal"] == 999
    assert coach.delete(f"/api/admin/foods/{food['id']}").status_code == 200
    kept = coach.get(f"/api/admin/nutrition/{plan['id']}").json()["week"]["days"][0]
    assert kept["meals"][0][0]["kcal"] == 155
    assert meals.day_sums(kept)["kcal"] == pytest.approx(5 * 232.5)
    assert [row["id"] for row in coach.get("/api/admin/nutrition/weeks").json()] == [plan["id"]]


def test_a_week_of_the_wrong_shape_is_refused_and_an_empty_one_is_none(db, coach):
    student = persons_service.create(db, name="سارا")
    plan = coach.post(f"/api/admin/students/{student.id}/nutrition", json=FORM).json()
    url = f"/api/admin/nutrition/{plan['id']}/week"
    short = _week([])
    short["days"].pop()
    assert coach.put(url, json={"week": short}).status_code in (400, 422)
    uneven = _week([])
    uneven["days"][3]["meals"].pop()
    assert coach.put(url, json={"week": uneven}).status_code in (400, 422)
    assert coach.put(url, json={"week": _week([])}).json()["week"] is None


@pytest.mark.parametrize(("count", "pages"), [(1, 3), (5, 3), (12, 3)])
def test_the_pdf_is_two_pages_of_figures_and_the_week_on_one(db, count, pages):
    student = persons_service.create(db, name="سارا")
    plan = nutrition.save(db, student.id, Body(Gender.MALE, 30, 172, 76), Day(1.5, 15, 2, 25), None)
    nutrition.save_week(db, plan.id, None, "یک\nدو\nسه", _week([{**EGG, "amount": 0.5}] * count))
    assert nutrition.pdf(plan).count(b"/Type /Page\n") == pages


def test_a_week_of_words_alone_prints_and_reads(db):
    student = persons_service.create(db, name="سارا")
    plan = nutrition.save(db, student.id, Body(Gender.MALE, 30, 172, 76), Day(1.5, 15, 2, 25), None)
    nutrition.save_week(db, plan.id, None, None, _week([{"name": "وعدهٔ آزاد"}]))
    assert nutrition.pdf(plan).startswith(b"%PDF")
    figures, *days = nutrition.as_messages(plan)
    assert len(days) == 7 and "وعدهٔ آزاد" in days[0]
    assert "کیلوکالری" not in days[0]  # the week itself carries no calories


def test_download_and_the_coachs_own_copy(db, coach, monkeypatch):
    student = persons_service.create(db, name="سارا")
    plan = coach.post(f"/api/admin/students/{student.id}/nutrition", json=FORM).json()
    page = f"/api/admin/nutrition/{plan['id']}"
    assert coach.get(f"{page}/pdf").headers["content-disposition"].startswith("inline")
    assert coach.get(f"{page}/pdf?download=true").headers["content-disposition"].startswith("attachment")
    sent = []
    monkeypatch.setattr(notifications, "send_file", lambda targets, *a, **k: sent.append(targets))
    assert coach.post(f"{page}/send-me").status_code == 200
    assert sent and all(chat for _, chat in sent[0])
    assert coach.get(page).json()["sent"] is False  # the student got nothing
    with pytest.raises(ValidationError):
        nutrition.send_copy(db, plan["id"], [])
    mine = _student_api(db, student)
    assert mine.post(f"{page}/send-me").status_code == 403
    assert mine.get("/api/admin/foods").status_code == 403


RESULTS = """<div class='search-result-body'>
<!-- Search Result Box --><div class='search-result-box'><a href='read_one.php?id=7'><h1>شیر &amp; موز</h1><span class='cal'>89<sub>Cal</sub></span><div class='organics'>کربوهیدرات: <span class='amount'>16<sub>g</sub></span>پروتئین: <span class='amount'>4<sub>g</sub></span>چربی: <span class='amount'>2.5<sub>g</sub></span></div></a></div>
<!-- Search Result Box --><div class='search-result-box'><a href='read_one.php?id=8'><h1>موز</h1></a></div></section>"""
UNITS = "<select id='rate-select' name='amount'><option value='100'>100 گرم</option><option value='150'>یک فنجان</option><option value='0'>هیچ</option></select>"


def test_a_food_is_looked_up_outside_and_a_dead_site_says_so(coach, monkeypatch):
    pages = {"search.php": RESULTS, "read_one.php": UNITS}
    monkeypatch.setattr(food_lookup.httpx, "get", lambda url, **_: httpx.Response(200, text=pages[url.rsplit("/", 1)[1]], request=httpx.Request("GET", url)))
    first, second = coach.get("/api/admin/foods/lookup?q=موز").json()
    assert first == {"id": 7, "name": "شیر & موز", "kcal": 89, "protein": 4, "carbs": 16, "fat": 2.5}
    assert second["kcal"] is None and second["fat"] is None  # not known is not zero
    assert coach.get("/api/admin/foods/lookup/7").json() == [{"name": "فنجان", "grams": 150}]

    def dead(url, **_):
        raise httpx.ConnectTimeout("no")

    monkeypatch.setattr(food_lookup.httpx, "get", dead)
    answer = coach.get("/api/admin/foods/lookup?q=موز")
    assert answer.status_code == 503 and "مانکن" in answer.json()["detail"]


@pytest.mark.parametrize(("written", "plain"), [
    ("یک ق غ", "قاشق غذاخوری"), ("قاشق چای خوری", "قاشق چای‌خوری"), ("یک کف گیر", "کفگیر"),
    ("یک هر تکه  5 در 5", "تکه"), ("یک لیوان، خرد شده", "لیوان خرد شده"),
    ("100 گرم", ""), ("یک عدد (120 گرمی)", "عدد (120 گرمی)"),
])
def test_units_are_written_in_whole_words(written, plain):
    assert food_units.plain(written) == plain


def _library_page(name: str, kcal: float = 60) -> str:
    amounts = "".join(f"<span id='main-{k}-amount'>{v}</span>" for k, v in
                      {"calory": kcal, "protein": 3, "carbo": 5, "fat": 3}.items())
    return f"<div class='read-one'><h1>{name}</h1>{amounts}</div>" + UNITS


def test_new_foods_of_the_library_come_in_once_a_day_and_a_deleted_one_stays_out(db, monkeypatch):
    pages = {2072: _library_page("غذای تازه"), 2074: _library_page("عدد غلط", kcal=9000)}
    asked = []

    def get(url, params, **_):
        asked.append(params["id"])
        return httpx.Response(200, text=pages.get(params["id"], "Fatal error"),
                              request=httpx.Request("GET", url))

    monkeypatch.setattr(food_lookup.httpx, "get", get)
    day = date(2026, 12, 24)
    assert foods.follow_library(db, day) == 1
    food = foods.list_all(db)[0]
    assert (food.name, food.kcal, food.units) == ("غذای تازه", 60, [{"name": "فنجان", "grams": 150}])
    foods.delete(db, food.id)
    asked.clear()
    assert foods.follow_library(db, day) == 0 and asked == []
    assert foods.follow_library(db, date(2026, 12, 25)) == 0
    assert asked == [2075, 2076, 2077, 2078, 2079] and foods.list_all(db) == []


def test_the_bank_in_the_repository_is_sound():
    from scripts.import_foods import BANK, _units

    with BANK.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    names = [row["name"].lower() for row in rows]
    assert len(names) == len(set(names)) > 2000
    for row in rows:
        units = _units(row["units"])
        assert units and len(units) <= 8, row["name"]
        assert all(0 < u["grams"] <= 5000 and 0 < len(u["name"]) <= 30 for u in units), row["name"]
        assert sum(float(row[key] or 0) for key in ("protein", "carbs", "fat")) <= 103, row["name"]
