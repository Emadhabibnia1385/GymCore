"""What the student's assistant may do: read this student's own file, look in the coach's banks,
and keep the student's meal log. It changes nothing else by itself; a message to the coach waits
for the student's press."""

from __future__ import annotations

import json
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.copy import assistant_texts as T
from app.core import clock
from app.core.exceptions import DomainError
from app.core.jalali import format_jalali
from app.models import Exercise, Food, Person
from app.services import body as body_service
from app.services import catalog, exercises
from app.services import courses as courses_service
from app.services import crm as crm_service
from app.services import nutrition as nutrition_service
from app.services import plans as plans_service
from app.services import schedule as schedule_service
from app.services import workouts as workouts_service
from app.services.assistant import meals
from app.services.assistant.tools import Call, Outcome, Tool, shape, titled

_MOST = 15
_MOST_TEXT = 12_000


def plain(text: str) -> str:
    """Persian as it is typed on any keyboard, for looking things up."""
    text = text.translate(str.maketrans("يكۀة\u200c", "یکهه ")).lower()
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def _find(rows: list, words: str) -> list:
    """The rows whose name holds most of the words, the shortest names first."""
    wanted = plain(words).split()
    scored = []
    for row in rows:
        name = plain(row.name)
        hits = sum(word in name for word in wanted)
        if hits:
            scored.append((-hits, len(name), row.id, row))
    return [row for *_, row in sorted(scored, key=lambda one: one[:3])[:_MOST]]


def has_program(db: Session, person_id: int) -> bool:
    return bool(plans_service.list_assignments(db, person_id=person_id, only_active=True))


def banks(db: Session) -> str:
    """Changes when what the tools below would find changes; part of a kept answer's key."""
    return json.dumps([
        *db.execute(select(func.count(), func.max(Food.id), func.sum(Food.kcal))).one(),
        *db.execute(
            select(func.count(), func.max(Exercise.id)).where(Exercise.active.is_(True))
        ).one(),
        [[p.id, p.title, p.description, p.days] for p in catalog.products(db, only_active=True)],
    ], default=str, ensure_ascii=False)


def _said(data: object, **more: object) -> Outcome:
    return Outcome(True, json.dumps(data, ensure_ascii=False), **more)


def build(db: Session, person: Person) -> list[Tool]:
    def my_file(_: dict) -> Outcome:
        profile = body_service.profile(db, person.id)
        course = courses_service.active_course(db, person.id)
        weights = [m for m in body_service.measurements(db, person.id) if m.weight]
        counts = schedule_service.summary(db, course) if course else None
        return _said({
            "name": person.name,
            "gender": profile.gender.value if profile and profile.gender else None,
            "age": body_service.age(profile.birth_date) if profile else None,
            "height_cm": profile.height_cm if profile else None,
            "goal": profile.goal if profile else None,
            "injuries": profile.injuries if profile else None,
            "weights": [[format_jalali(m.measured_on), m.weight] for m in weights[-6:]],
            "course": course and {
                "class": course.class_type.title, "sessions_left": counts["remaining"],
                "days_left": courses_service.days_left(course),
            },
            "programs": [
                a.title or a.plan_type.title for a in plans_service.list_assignments(
                    db, person_id=person.id, only_active=True)
            ],
            "daily_target": meals.target(db, person.id),
        }, personal=True)

    def my_program(_: dict) -> Outcome:
        workout = next(
            (w for w in workouts_service.list_workouts(db, person.id)
             if workouts_service.is_sent(w)), None,
        )
        plan = next(
            (p for p in nutrition_service.plans(db, person.id) if nutrition_service.is_sent(p)),
            None,
        )
        parts = [*(workouts_service.as_messages(workout) if workout else []),
                 *(nutrition_service.as_messages(plan) if plan else [])]
        text = "\n\n".join(parts)[:_MOST_TEXT]
        return Outcome(True, text or "The coach has sent no program yet.", personal=True)

    def food_search(given: dict) -> Outcome:
        rows = _find(list(db.scalars(select(Food))), str(given.get("words", "")))
        return _said([
            {"name": f.name, "per_100g": {k: getattr(f, k) for k in meals.FIGURES},
             "units": {u["name"]: u["grams"] for u in f.units}}
            for f in rows
        ])

    def exercise_search(given: dict) -> Outcome:
        rows = [e for e in exercises.list_all(db) if e.active]
        for key in ("muscle", "equipment"):
            code = given.get(key)
            if code:
                rows = [e for e in rows if code in getattr(
                    e, "muscles" if key == "muscle" else key).split()]
        if given.get("words"):
            rows = _find(rows, str(given["words"]))
        return _said([
            {"name": e.name, "muscles": e.muscles, "equipment": e.equipment}
            for e in rows[:_MOST]
        ])

    def day() -> dict:
        rows = meals.of_day(db, person.id)
        return {
            "meals": [{"title": m.title, "kcal": round(m.kcal)} for m in rows],
            "today_total": meals.totals(rows), "daily_target": meals.target(db, person.id),
        }

    def meal_add(given: dict) -> Outcome:
        meals.add(db, person.id, str(given.get("title", "")), given.get("items") or [])
        return _said(day(), personal=True)

    def products(_: dict) -> Outcome:
        return _said([
            {"id": p.id, "title": p.title, "about": p.description, "days": p.days,
             "price": f"[[P{p.id}]]"}
            for p in catalog.products(db, only_active=True)
        ])

    def offer_product(given: dict) -> Outcome:
        product = catalog.for_sale(db, int(given.get("product_id") or 0))
        return Outcome(True, "The button is under your answer.", offer=product.id)

    def ask_coach(given: dict) -> Outcome:
        crm_service.request_course(db, person, T.FROM_ASSISTANT, str(given.get("message", "")))
        return Outcome(True, "The coach has it now.", personal=True)

    figure = {"type": "number", "minimum": 0}
    nothing = shape()
    return [
        Tool("my_file", "This student's own file: goal, age, injuries, weights, course, programs "
             "and daily calorie target.", nothing, my_file, titled(T.TOOL_ME)),
        Tool("my_program", "The training and food program the coach sent this student.", nothing,
             my_program, titled(T.TOOL_PROGRAM)),
        Tool("food_search", "Foods of the coach's bank by a few Persian words: figures per 100 "
             "grams and what one unit weighs.", shape(words={"type": "string"}), food_search,
             titled(T.TOOL_FOOD)),
        Tool("exercise_search", "Exercises of the coach's bank. Give words of the name, a muscle, "
             "an equipment, or several of them.", shape(
                 words={"type": "string", "optional": True},
                 muscle={"type": "string", "enum": list(exercises.MUSCLES), "optional": True},
                 equipment={"type": "string", "enum": list(exercises.EQUIPMENT),
                            "optional": True},
             ), exercise_search, titled(T.TOOL_EXERCISE)),
        Tool("meal_add", "Write a meal the student has eaten in today's log. Figures are for the "
             "eaten amount, not per 100 grams. Returns the day so far.", shape(
                 title={"type": "string"},
                 items={"type": "array", "items": shape(
                     name={"type": "string"}, grams=figure, kcal=figure, protein=figure,
                     carbs=figure, fat=figure)},
             ), meal_add, titled(T.TOOL_MEAL, writes=True)),
        Tool("meals_today", "Today's logged meals, their total and the daily target.", nothing,
             lambda _: _said(day(), personal=True), titled(T.TOOL_MEALS)),
        Tool("products", "What the coach sells now. A price is a sign to copy unchanged.", nothing,
             products, titled(T.TOOL_PRODUCTS)),
        Tool("offer_product", "Put a button to one product under your answer.",
             shape(product_id={"type": "integer"}), offer_product, titled(T.TOOL_OFFER)),
        Tool("ask_coach", "Offer to send the coach a message for the student.",
             shape(message={"type": "string"}), ask_coach,
             lambda given: Call(
                 T.TOOL_ASK_COACH, asks_first=True, writes=True,
                 details=[[T.LABEL_MESSAGE, str(given.get("message", ""))]],
             )),
    ]


def safely(tool: Tool, given: dict) -> Outcome:
    """A refusal of the services is an answer for the model, in the words a person would read."""
    try:
        return tool.run(given)
    except DomainError as exc:
        return Outcome(False, str(exc))


def today_line() -> str:
    today = clock.today()
    return T.TODAY.format(
        weekday=schedule_service.weekday_name(today), jalali=format_jalali(today),
        iso=today.isoformat(),
    )
