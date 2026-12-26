"""Program templates: a program of one or more days without a student, used for many.

Using one makes drafts the coach looks over and sends; nothing reaches the student by itself.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.copy import template_texts as T
from app.core import clock
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import Exercise, ProgramTemplate, Workout, WorkoutSection
from app.services import workouts

MAX_DAYS = 14
_TEXTS = ("name", "amount", "pair_amount", "speed", "one_rm", "note")


@dataclass
class Used:
    drafts: list[Workout] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


def list_all(db: Session) -> list[ProgramTemplate]:
    return list(db.scalars(select(ProgramTemplate).order_by(ProgramTemplate.title)))


def get(db: Session, template_id: int) -> ProgramTemplate:
    row = db.get(ProgramTemplate, template_id)
    if row is None:
        raise NotFoundError(T.NOT_FOUND)
    return row


def _title(db: Session, raw: str, own: int | None = None) -> str:
    title = " ".join(raw.split())[:150]
    if not title:
        raise ValidationError(T.TITLE)
    taken = db.scalar(select(ProgramTemplate.id).where(ProgramTemplate.title == title))
    if taken is not None and taken != own:
        raise ConflictError(T.TAKEN)
    return title


def _movement(exercise: Exercise | None) -> dict | None:
    return {"id": exercise.id, "name": exercise.name} if exercise else None


def _day(workout: Workout) -> dict:
    """Weights stay out: they are one student's own."""
    if not workout.items:
        raise ValidationError(T.EMPTY)
    return {
        "title": workout.title, "rest_between": workout.rest_between, "note": workout.note,
        "items": [{
            "section": item.section.value, "exercise": _movement(item.exercise),
            "pair": _movement(item.pair),
            **{key: getattr(item, key) for key in _TEXTS if key != "one_rm"},
            "sets": [{key: getattr(line, key) for key in workouts.SET_FIELDS if key != "weight"}
                     for line in item.sets],
        } for item in workout.items],
    }


def save_new(db: Session, workout_id: int, title: str, note: str | None = None) -> ProgramTemplate:
    row = ProgramTemplate(title=_title(db, title), note=(note or "").strip() or None,
                          days=[_day(workouts.get(db, workout_id))])
    db.add(row)
    db.commit()
    return row


def add_day(db: Session, template_id: int, workout_id: int) -> ProgramTemplate:
    row = get(db, template_id)
    if len(row.days) >= MAX_DAYS:
        raise ConflictError(T.TOO_MANY_DAYS.format(n=MAX_DAYS))
    row.days = [*row.days, _day(workouts.get(db, workout_id))]
    db.commit()
    return row


def edit(db: Session, template_id: int, title: str, note: str | None) -> ProgramTemplate:
    row = get(db, template_id)
    row.title, row.note = _title(db, title, row.id), (note or "").strip() or None
    db.commit()
    return row


def remove_day(db: Session, template_id: int, index: int) -> ProgramTemplate:
    """The last day goes only with the template itself."""
    row = get(db, template_id)
    if not 0 <= index < len(row.days) or len(row.days) == 1:
        raise NotFoundError(T.NO_DAY)
    row.days = [day for n, day in enumerate(row.days) if n != index]
    db.commit()
    return row


def delete(db: Session, template_id: int) -> None:
    db.delete(get(db, template_id))
    db.commit()


def use(db: Session, template_id: int, person_id: int, by: str | None = None) -> Used:
    """One draft for each day, all dated today."""
    row, used = get(db, template_id), Used()
    bank = {one.id: one.name for one in db.scalars(select(Exercise))}
    by_name = {name: id_ for id_, name in bank.items()}

    def find(movement: dict | None) -> int | None:
        if movement is None:
            return None
        # The name decides: another gym's bank, or a re-made exercise, has other ids.
        found = by_name.get(movement["name"]) or (
            movement["id"] if movement.get("id") in bank else None)
        if found is None and movement["name"] not in used.missing:
            used.missing.append(movement["name"])
        return found

    for day in row.days:
        items = []
        for item in day["items"]:
            exercise, pair = find(item["exercise"]), find(item.get("pair"))
            if exercise is None and item["exercise"] is not None:
                exercise, pair = pair, None  # half of a superset is still worth keeping
                if exercise is None:
                    continue
            items.append(workouts.ItemDraft(
                section=WorkoutSection(item["section"]), exercise_id=exercise, pair_id=pair,
                sets=item["sets"], **{key: item.get(key) for key in _TEXTS},
            ))
        draft = workouts.create(db, person_id, day["title"], created_by=by)
        used.drafts.append(workouts.save(
            db, draft.id, day["title"], clock.today(), day["rest_between"], day["note"], items))
    return used


def add_samples(db: Session) -> int:
    """The ready-made ones the coach does not have yet."""
    have = set(db.scalars(select(ProgramTemplate.title)))
    fresh = [sample for sample in T.SAMPLES if sample[0] not in have]
    for title, note, days in fresh:
        db.add(ProgramTemplate(title=title, note=note, days=[
            {"title": name, "rest_between": None, "note": None, "items": [
                *(_line("WARMUP", movement, amount=amount) for movement, amount in T.WARM_UP),
                *(_line("MAIN", *line) for line in main),
                *(_line("CORE", *line) for line in core),
            ]} for name, main, core in days]))
    db.commit()
    return len(fresh)


def _line(section: str, movement: str, sets: str | None = None, reps: str | None = None,
          rest: str | None = None, amount: str | None = None) -> dict:
    return {
        "section": section, "exercise": {"id": None, "name": movement}, "pair": None,
        "amount": amount, "sets": [{"sets": sets, "reps": reps, "rest": rest}] if sets else [],
    }
