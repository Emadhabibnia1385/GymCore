"""Programs the coach builds: draft → sent, edited whole, copied to another student.

Sending creates a `PlanAssignment`, so a built program is a program like any other in the
student's list, history and bots; the chat gets its text at once. A later edit is live, and
«send again» delivers the new text without a second entry in the list.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.copy import workouts_texts as W
from app.core import clock
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.jalali import format_jalali
from app.models import (
    Exercise,
    Person,
    PlanType,
    Role,
    Workout,
    WorkoutCheck,
    WorkoutItem,
    WorkoutSection,
    WorkoutSet,
)
from app.services import notifications, workout_pdf
from app.services import plans as plans_service
from app.services.records import Figures

MAX_ITEMS = 60
MAX_SETS = 10
TYPE_KEY = "workout"
SET_FIELDS = ("intensity", "sets", "reps", "weight", "tempo", "rest")
_ITEM_TEXTS = ("amount", "pair_amount", "speed", "one_rm")


@dataclass
class ItemDraft:
    section: WorkoutSection
    id: int | None = None  # keeps the ticks of a line that stays
    exercise_id: int | None = None
    pair_id: int | None = None
    name: str | None = None
    amount: str | None = None
    pair_amount: str | None = None
    speed: str | None = None
    one_rm: str | None = None
    note: str | None = None
    sets: list[dict[str, str | None]] = field(default_factory=list)


def get(db: Session, workout_id: int) -> Workout:
    workout = db.get(Workout, workout_id)
    if workout is None:
        raise NotFoundError(W.WORKOUT_NOT_FOUND)
    return workout


def list_workouts(db: Session, person_id: int | None = None) -> list[Workout]:
    stmt = (
        select(Workout)
        .options(selectinload(Workout.person), selectinload(Workout.assignment))
        .order_by(Workout.program_date.desc(), Workout.id.desc())
    )
    if person_id is not None:
        stmt = stmt.where(Workout.person_id == person_id)
    return list(db.scalars(stmt))


def item_counts(db: Session) -> dict[int, int]:
    rows = db.execute(
        select(WorkoutItem.workout_id, func.count()).group_by(WorkoutItem.workout_id)
    )
    return {workout_id: n for workout_id, n in rows}


def is_sent(workout: Workout) -> bool:
    return workout.assignment is not None and workout.assignment.active


def open_for(db: Session, workout_id: int, person_id: int) -> Workout | None:
    """The workout, if it was sent to this student and not taken back."""
    workout = db.get(Workout, workout_id)
    if workout is None or workout.person_id != person_id or not is_sent(workout):
        return None
    return workout


def open_by_code(db: Session, code: str) -> Workout | None:
    """The program behind the link on its PDF. A draft opens too: the coach may hand the file over
    himself. One he took back from the student does not."""
    workout = db.scalar(select(Workout).where(Workout.share_code == code)) if code else None
    if workout is None or (workout.assignment is not None and not workout.assignment.active):
        return None
    return workout


def exercise_ids(workout: Workout) -> set[int]:
    return {i for item in workout.items for i in (item.exercise_id, item.pair_id) if i is not None}


def _student(db: Session, person_id: int) -> Person:
    person = db.get(Person, person_id)
    if person is None or person.role != Role.CLIENT:
        raise NotFoundError(W.STUDENT_NOT_FOUND)
    return person


def _title(raw: str) -> str:
    title = " ".join((raw or "").split())[:150]
    if not title:
        raise ValidationError(W.TITLE_REQUIRED)
    return title


def _text(raw: str | None) -> str | None:
    return (raw or "").strip() or None


def create(
    db: Session, person_id: int, title: str, program_date: date | None = None,
    created_by: str | None = None,
) -> Workout:
    workout = Workout(
        person_id=_student(db, person_id).id, title=_title(title),
        program_date=program_date or clock.today(), created_by=created_by,
    )
    db.add(workout)
    db.commit()
    return workout


def save(
    db: Session, workout_id: int, title: str, program_date: date,
    rest_between: str | None, note: str | None, items: list[ItemDraft],
) -> Workout:
    """Replace the whole program with what the builder holds."""
    workout = get(db, workout_id)
    if len(items) > MAX_ITEMS:
        raise ValidationError(W.TOO_MANY_ITEMS.format(n=MAX_ITEMS))
    wanted = {i for item in items for i in (item.exercise_id, item.pair_id) if i is not None}
    known = set(db.scalars(select(Exercise.id).where(Exercise.id.in_(wanted)))) if wanted else set()
    if wanted - known:
        raise NotFoundError(W.EXERCISE_NOT_FOUND)
    current = {item.id: item for item in workout.items}
    rows = [_build(item, order, current.pop(item.id, None)) for order, item in enumerate(items)]
    workout.title = _title(title)
    workout.program_date = program_date
    workout.rest_between = _text(rest_between)
    workout.note = _text(note)
    workout.items = rows
    if workout.assignment is not None:
        workout.assignment.title = workout.title
    db.commit()
    db.refresh(workout)
    return workout


def _build(item: ItemDraft, order: int, row: WorkoutItem | None) -> WorkoutItem:
    name = _text(item.name)
    if item.exercise_id is None and not (item.section == WorkoutSection.CARDIO and name):
        raise ValidationError(W.ITEM_NEEDS_EXERCISE)
    if len(item.sets) > MAX_SETS:
        raise ValidationError(W.TOO_MANY_SETS.format(n=MAX_SETS))
    lines = [{key: _text(line.get(key)) for key in SET_FIELDS} for line in item.sets]
    lines = [line for line in lines if any(line.values())]
    row = row or WorkoutItem()
    row.section, row.sort_order = item.section, order
    row.exercise_id, row.pair_id = item.exercise_id, item.pair_id
    row.name, row.note = name, _text(item.note)
    for key in _ITEM_TEXTS:
        setattr(row, key, _text(getattr(item, key)))
    row.sets = [WorkoutSet(sort_order=n, **line) for n, line in enumerate(lines)]
    return row


def duplicate(
    db: Session, workout_id: int, person_id: int, created_by: str | None = None
) -> Workout:
    """A fresh draft with the same exercises, for this student or another one."""
    source = get(db, workout_id)
    _student(db, person_id)
    same = source.person_id == person_id
    copy = Workout(
        person_id=person_id, program_date=clock.today(), created_by=created_by,
        title=(W.COPY_TITLE.format(title=source.title[:140]) if same else source.title),
        rest_between=source.rest_between, note=source.note,
        items=[
            WorkoutItem(
                section=i.section, sort_order=i.sort_order, exercise_id=i.exercise_id,
                pair_id=i.pair_id, name=i.name, note=i.note,
                **{key: getattr(i, key) for key in _ITEM_TEXTS},
                sets=[
                    WorkoutSet(sort_order=s.sort_order, **{k: getattr(s, k) for k in SET_FIELDS})
                    for s in i.sets
                ],
            )
            for i in source.items
        ],
    )
    db.add(copy)
    db.commit()
    return copy


def plan_type(db: Session) -> PlanType:
    """The program type built programs are filed under, made on first use."""
    return plans_service.get_type_by_key(db, TYPE_KEY) or plans_service.create_type(
        db, W.DEFAULT_TYPE, key=TYPE_KEY
    )


def send(db: Session, workout_id: int, created_by: str | None = None) -> int:
    """Put the program in the student's list and message it to their linked bots.

    Returns how many bot accounts it goes to; none means the panel only.
    """
    workout = get(db, workout_id)
    if not workout.items:
        raise ValidationError(W.EMPTY_WORKOUT)
    if workout.assignment is None:
        workout.assignment = plans_service.create_assignment(
            db, person_id=workout.person_id, plan_type_id=plan_type(db).id,
            title=workout.title, created_by=created_by, notify=False,
        )
    workout.assignment.active = True
    db.commit()
    accounts = len(notifications.person_targets(workout.person))
    if accounts:
        notifications.notify_person_file(
            workout.person, workout_pdf.render(workout), workout_pdf.filename(workout),
            caption(workout), instead=as_messages(workout),
        )
    return accounts


def unsend(db: Session, workout_id: int) -> Workout:
    """Take it back from the student's list; it stays with the coach."""
    workout = get(db, workout_id)
    if workout.assignment is not None:
        workout.assignment.active = False
        db.commit()
    return workout


def delete(db: Session, workout_id: int) -> None:
    workout = get(db, workout_id)
    if is_sent(workout):
        raise ConflictError(W.SENT_CANNOT_DELETE)
    db.delete(workout)
    db.commit()


# --- the student's checklist ---


def tick(db: Session, workout: Workout, item_id: int, done: bool) -> None:
    """Mark one exercise done today, or take the mark back."""
    if item_id not in {item.id for item in workout.items}:
        raise NotFoundError(W.EXERCISE_NOT_FOUND)
    today = clock.today()
    mark = db.scalar(
        select(WorkoutCheck).where(WorkoutCheck.item_id == item_id, WorkoutCheck.day == today)
    )
    if done and mark is None:
        db.add(WorkoutCheck(item_id=item_id, day=today))
    elif not done and mark is not None:
        db.delete(mark)
    try:
        db.commit()
    except IntegrityError:  # two taps at once: the mark is already there
        db.rollback()


def checks(db: Session, workout: Workout) -> dict[date, list[int]]:
    """`{day: [item ids done]}`, newest day first."""
    rows = db.scalars(
        select(WorkoutCheck).join(WorkoutItem, WorkoutCheck.item_id == WorkoutItem.id)
        .where(WorkoutItem.workout_id == workout.id)
        .order_by(WorkoutCheck.day.desc(), WorkoutItem.sort_order)
    )
    days: dict[date, list[int]] = {}
    for row in rows:
        days.setdefault(row.day, []).append(row.item_id)
    return days


# --- the program in words, for the bots ---


def caption(workout: Workout) -> str:
    return W.PDF_CAPTION.format(title=workout.title, date=format_jalali(workout.program_date))


_MESSAGE_LIMIT = 4000


def item_name(item: WorkoutItem) -> str:
    names = [item.exercise.name if item.exercise else item.name, item.pair and item.pair.name]
    return " + ".join(n for n in names if n)


def _set_line(line: WorkoutSet, weight: str | None) -> str:
    parts = (
        (W.SET_SETS, line.sets), (W.SET_REPS, line.reps), (W.SET_WEIGHT, weight),
        (W.SET_INTENSITY, line.intensity), (W.SET_TEMPO, line.tempo), (W.SET_REST, line.rest),
    )
    return " · ".join(text.format(v=value) for text, value in parts if value)


def _item_block(item: WorkoutItem, number: int, known: Figures) -> str:
    lines = [f"{number}. {item_name(item)}"]
    minutes = " + ".join(v for v in (item.amount, item.pair_amount) if v)
    facts = (
        (W.LINE_ONE_RM, known.one_rm(item)), (W.LINE_MINUTES, minutes), (W.LINE_SPEED, item.speed),
    )
    extra = " · ".join(text.format(v=value) for text, value in facts if value)
    lines += [f"   {extra}"] if extra else []
    lines += [f"   ▫️ {_set_line(s, known.weight(item, s))}" for s in item.sets]
    lines += [f"   {item.note}"] if item.note else []
    return "\n".join(lines)


def as_messages(workout: Workout) -> list[str]:
    """The whole program as chat messages, split between exercises, never inside one."""
    known = Figures(workout)
    blocks = [
        W.HEAD.format(title=workout.title) + "\n"
        + W.HEAD_DATE.format(date=format_jalali(workout.program_date))
    ]
    for section in WorkoutSection:
        items = [i for i in workout.items if i.section == section]
        for number, item in enumerate(items, start=1):
            block = _item_block(item, number, known)
            blocks.append(f"{W.SECTION[section.value]}\n{block}" if number == 1 else block)
    if workout.rest_between:
        blocks.append(W.REST_BETWEEN.format(v=workout.rest_between))
    if workout.note:
        blocks.append(W.COACH_NOTE.format(v=workout.note))
    if any((i.exercise and i.exercise.image_version) for i in workout.items):
        blocks.append(W.SEE_PICTURES)
    messages: list[str] = []
    current = ""
    for block in blocks:
        while len(block) > _MESSAGE_LIMIT:  # a very long note
            messages += [current] if current else []
            current, block = "", block
            messages.append(block[:_MESSAGE_LIMIT])
            block = block[_MESSAGE_LIMIT:]
        joined = f"{current}\n\n{block}" if current else block
        if len(joined) > _MESSAGE_LIMIT:
            messages.append(current)
            current = block
        else:
            current = joined
    return [*messages, current] if current else messages
