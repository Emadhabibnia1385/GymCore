"""A coach's own formula, starting values and food table."""

import copy
from datetime import date

from app.models import Food
from app.services import food_table, foods, persons
from tests.test_nutrition import FORM, coach  # noqa: F401

URL = "/api/admin/nutrition-rules"


def _calories(api) -> int:
    return api.post("/api/admin/nutrition/preview", json=FORM).json()["training"]["calories"]


def test_a_new_formula_counts_from_now_on_and_leaves_old_plans_alone(db, coach):  # noqa: F811
    student = persons.create(db, name="سارا")
    url = f"/api/admin/students/{student.id}/nutrition"
    old = coach.post(url, json=FORM).json()
    rules = coach.get(URL).json()
    assert rules["formula"]["male"] == {"weight": 10, "height": 6.25, "age": -5, "base": 5}
    # Katch-McArdle: only the weight without the fat counts.
    line = {"weight": 21.6, "height": 0, "age": 0, "base": 370}
    rules["formula"] = {"male": line, "female": line, "lean_bmr": True, "lean_protein": False}
    rules["meals"] = [{"title": "فقط ناهار", "time": "۱۳"}]
    assert coach.put(URL, json=rules).json() == rules == coach.get(URL).json()
    new = coach.post(url, json=FORM).json()
    assert new["result"]["training"]["bmr"] == round(370 + 21.6 * 76 * 0.83)
    assert new["result"]["training"]["protein"] == 152
    first = next(plan for plan in coach.get(url).json() if plan["id"] == old["id"])
    assert first["result"] == old["result"]
    assert coach.delete(URL).json()["formula"]["lean_bmr"] is False
    kept = next(plan for plan in coach.get(url).json() if plan["id"] == new["id"])
    assert kept["result"] == new["result"]
    assert _calories(coach) == old["result"]["training"]["calories"]


def test_a_formula_that_cannot_be_is_refused(coach):  # noqa: F811
    rules = coach.get(URL).json()
    wrong = copy.deepcopy(rules)
    wrong["training"]["protein"] = 40
    assert coach.put(URL, json=wrong).status_code == 422
    zero = {"weight": 0, "height": 0, "age": 0, "base": 0}
    rules["formula"].update(male=zero, female=zero)
    assert coach.put(URL, json=rules).status_code == 200
    assert coach.post("/api/admin/nutrition/preview", json=FORM).status_code == 422


def _send(api, text: str, encoding: str = "utf-8"):
    file = ("foods.csv", text.encode(encoding), "text/csv")
    return api.post("/api/admin/foods/table", files={"file": file})


def test_a_coach_starts_from_zero_with_his_own_table(db, coach):  # noqa: F811
    foods.save(db, None, "نان", units=[], kcal=250.0)
    assert coach.delete("/api/admin/foods").status_code == 200
    assert db.query(Food).count() == 0
    assert foods.follow_library(db, date(2026, 12, 24)) == 0
    done = _send(coach, "نام;کالری;واحدها\nتخم‌مرغ;۱۵۵٫۵;عدد:50|لیوان:240\nبرنج;ناجور;\n", "utf-8")
    assert "1 غذای تازه" in done.json()["message"] and "ردیف 3" in done.json()["message"]
    egg = db.query(Food).one()
    assert egg.kcal == 155.5 and egg.protein is None
    assert egg.units == [{"name": "عدد", "grams": 50}, {"name": "لیوان", "grams": 240}]
    assert "1 غذا به‌روز" in _send(coach, "name,protein\nتخم‌مرغ,12\n").json()["message"]
    db.expire_all()
    assert (egg.kcal, egg.protein) == (155.5, 12)  # a column that is not there changes nothing


def test_the_table_goes_out_and_comes_back_the_same(db, coach):  # noqa: F811
    foods.save(db, None, "شیر, کم‌چرب", units=[{"name": "لیوان", "grams": 245}], kcal=42.0, fat=1.0)
    out = coach.get("/api/admin/foods/table").content
    foods.clear(db)
    assert food_table.read(db, out).added == 1
    assert food_table.write(db) == out


def test_a_file_that_is_no_table_is_refused(coach):  # noqa: F811
    assert _send(coach, "چیز,دیگر\n1,2\n").status_code == 422
    assert _send(coach, "").status_code == 422
    assert _send(coach, "نام,كالري\nنان,250\n", "cp1256").status_code == 200  # Excel's plain CSV
