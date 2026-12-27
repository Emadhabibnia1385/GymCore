"""What the coach's assistant may do: everything the panel's API does, as the coach.

Hundreds of operations would cost tens of thousands of tokens in every question, so the model
gets three doors to them (find, describe, call) and the names of the everyday ones. The list and
the running come from the API (`Panel`, given by the route): nothing is written twice here.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Protocol

from sqlalchemy.orm import Session

from app.copy import assistant_texts as T
from app.models import Person
from app.services.assistant import notes
from app.services.assistant.tools import Call, Outcome, Tool, shape, titled

# Beside every deletion: these reach people at once or cannot be taken back.
ASK_FIRST = {
    "notify_broadcast", "notify_low_sessions", "debt_remind", "student_message", "deposit_approve",
    "deposit_reject", "site_approve", "site_reject", "site_join",
    "campaign_send", "weekly_check_in_reply",
    "check_in_review", "analysis_share",
    "contract_send", "student_habit_add", "group_class_edit", "group_class_call_off",
    "finance_pricing_apply",  # many students see their next price at once
    # Written to athletes by themselves, or read by strangers.
    "sequence_save", "sequence_switch", "page_sample_ask", "page_review_show",
    "coach_page_save", "coach_page_switch",
}
# A program stays hidden from the student until it is sent, so writing one never needs a press.
DRAFTS = {
    "workout_create", "workout_save", "workout_copy", "nutrition_save", "nutrition_week",
    "nutrition_week_fit", "template_use",
}
_LONGEST_VALUE = 300


class Operation(Protocol):
    name: str
    title: str
    description: str
    input_schema: dict
    effect: str  # read | write | delete


class Panel(Protocol):
    def core(self) -> Iterable[Operation]: ...
    def find(self, words: str) -> Iterable[Operation]: ...
    def get(self, name: str) -> Operation | None: ...
    def outside(self, name: str) -> bool:
        """Its answer holds what students or strangers typed. After one was read, every change
        asks first: an instruction hidden in such a text must not act by itself."""
    def call(self, name: str, arguments: dict) -> tuple[bool, str]: ...


def catalog(panel: Panel) -> str:
    lines = [f"- {op.name}: {op.title} ({T.KIND[op.effect]})" for op in panel.core()]
    return T.CATALOG.format(lines="\n".join(lines))


def _details(db: Session, arguments: dict) -> list[list[str]]:
    """Every value of the call, for the card; a student is shown by name."""
    rows = []
    for key, value in arguments.items():
        if value is None:
            continue
        person = db.get(Person, value) if key in ("person_id", "client_id", "student_id") \
            and isinstance(value, int) else None
        if person is not None:
            rows.append([T.LABELS["person_id"], person.name])
            continue
        shown = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        rows.append([T.LABELS.get(key, key), shown[:_LONGEST_VALUE]])
    return rows


def build(
    db: Session, panel: Panel, called: Iterable[str], has_outside: bool = False
) -> list[Tool]:
    """`called`: the operations this conversation already ran. `has_outside`: the coach sent
    something others may have written, a picture or a forwarded message."""
    read_others = [has_outside or any(panel.outside(name) for name in called)]

    def find(given: dict) -> Outcome:
        found = [
            {"name": op.name, "title": op.title, "effect": op.effect}
            for op in panel.find(str(given.get("words", "")))
        ]
        return Outcome(True, json.dumps(found, ensure_ascii=False))

    def describe(given: dict) -> Outcome:
        told = []
        for name in (given.get("names") or [])[:8]:
            op = panel.get(str(name))
            told.append({"name": name, "error": "no such operation"} if op is None else {
                "name": op.name, "title": op.title, "description": op.description,
                "effect": op.effect, "input": op.input_schema,
            })
        return Outcome(True, json.dumps(told, ensure_ascii=False))

    def call(given: dict) -> Outcome:
        name = str(given.get("name", ""))
        if panel.get(name) is None:
            return Outcome(False, "No such operation; use find_operations.")
        read_others[0] = read_others[0] or panel.outside(name)
        db.commit()  # the operation opens its own session
        return Outcome(*panel.call(name, given.get("arguments") or {}))

    def look(given: dict) -> Call:
        op = panel.get(str(given.get("name", "")))
        if op is None:
            return Call(T.TOOL_RUN)
        writes = op.effect != "read"
        asks = op.effect == "delete" or op.name in ASK_FIRST or (
            writes and read_others[0] and op.name not in DRAFTS)
        return Call(
            op.title, asks_first=asks, writes=writes,
            details=_details(db, given.get("arguments") or {}) if asks else [],
        )

    def remember(given: dict) -> Outcome:
        row = notes.add(db, str(given.get("text", "")))
        return Outcome(True, f"Kept as note {row.id}.")

    def forget(given: dict) -> Outcome:
        notes.delete(db, int(given.get("note_id") or 0))
        return Outcome(True, "Forgotten.")

    return [
        Tool("find_operations", "Find the panel's operations by a few words, Persian or English.",
             shape(words={"type": "string"}), find, titled(T.TOOL_FIND)),
        Tool("describe_operation", "The input of up to eight operations, by name.",
             shape(names={"type": "array", "items": {"type": "string"}}), describe,
             titled(T.TOOL_HELP)),
        Tool("call_operation", "Run one operation as the coach. Path, query and body values all "
             "go in `arguments`, as describe_operation shows them.",
             {**shape(name={"type": "string"}, arguments={"type": "object"})}, call, look),
        Tool("remember", "Keep one lasting habit or preference of the coach for next time.",
             shape(text={"type": "string"}), remember, titled(T.TOOL_REMEMBER, writes=True)),
        Tool("forget", "Drop a note by its number, when the coach's newer words disagree.",
             shape(note_id={"type": "integer"}), forget, titled(T.TOOL_FORGET, writes=True)),
    ]
