"""An analysis of one student's progress, written by the AI from the figures alone.

No name, phone or account leaves the server: only sex, age, height, the goal, the figures and
what the student wrote in their reports. The coach reads it first; the student sees their part
only when the coach sends it.
"""

from __future__ import annotations

import importlib
import json
from types import ModuleType

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.copy import progress_texts as T
from app.copy import workouts_texts as W
from app.core.exceptions import NotFoundError, UnavailableError, ValidationError
from app.core.jalali import format_jalali
from app.models import BodyMeasurement, CheckIn, Gender, ProgressAnalysis
from app.services import body as body_service
from app.services import notifications, progress

MEASUREMENTS, REPORTS = 12, 6  # how much of the past is told


def _ai() -> ModuleType | None:
    """The shared AI connection; a build without it simply has no analyses."""
    try:
        return importlib.import_module("app.services.ai")
    except ModuleNotFoundError as exc:
        if exc.name != "app.services.ai":
            raise
        return None


def is_ready(db: Session) -> bool:
    ai = _ai()
    return ai is not None and ai.is_ready(db)


def _ask(db: Session, system: str, user: str) -> str:
    ai = _ai()
    if ai is None or not ai.is_ready(db):
        raise UnavailableError(T.AI_OFF)
    return ai.complete(db, system=system, user=user)


# --- the facts ---


def _sizes(row: BodyMeasurement) -> str:
    known = [
        f"{W.FIELDS[key]} {getattr(row, key):g}"
        for key in body_service.SIZES if getattr(row, key) is not None
    ]
    return f"- {format_jalali(row.measured_on)}: " + "، ".join(known)


def _report(row: CheckIn) -> str:
    parts = [f"{label} {value}" for key, label in T.SCORES.items()
             if (value := getattr(row, key)) is not None]
    parts += [
        line.format(v=value) for line, value in (
            (T.FACT_WIN, row.win), (T.FACT_OBSTACLE, row.obstacle), (T.FACT_PAIN, row.pain),
            (T.FACT_QUESTION, row.question),
        ) if value
    ]
    return f"- {format_jalali(row.day)}: " + "، ".join(parts)


def facts(db: Session, person_id: int) -> str:
    """Everything the analysis may lean on, as plain lines; who they are is left out."""
    known = progress.insight(db, person_id)
    profile = body_service.profile(db, person_id)
    gender = {Gender.MALE: T.MALE, Gender.FEMALE: T.FEMALE}.get(
        getattr(profile, "gender", None), T.UNKNOWN
    )
    lines = [T.FACT_PERSON.format(
        gender=gender, age=body_service.age(getattr(profile, "birth_date", None)) or T.UNKNOWN,
        height=getattr(profile, "height_cm", None) or T.UNKNOWN,
    )]
    for line, key in ((T.FACT_REQUEST, "goal"), (T.FACT_INJURIES, "injuries")):
        if value := getattr(profile, key, None):
            lines.append(line.format(v=value))
    if known.states:
        lines.append(T.FACT_GOALS)
        lines += [T.FACT_GOAL.format(
            field=W.FIELDS[s.goal.metric], start=f"{s.goal.start_value:g}",
            target=f"{s.goal.target_value:g}", due=format_jalali(s.goal.due_on),
            latest=f"{s.latest:g}", percent=s.percent, expected=s.expected,
        ) for s in known.states]
    lines += [T.FACT_SIZES, *map(_sizes, known.rows[-MEASUREMENTS:])]
    if known.fat is not None:
        lines.append(T.FACT_FAT.format(v=known.fat))
    if known.reports:
        lines += [T.FACT_CHECK_INS, *map(_report, known.reports[-REPORTS:])]
    if any(days for _, days in known.months):
        lines.append(T.FACT_TRAINING.format(
            v="، ".join(f"{month} {days}" for month, days in known.months)
        ))
    for lift in known.lifts[:5]:
        lines.append(T.FACT_STRENGTH.format(name=lift.exercise, v=" ← ".join(
            f"{value:.0f} ({format_jalali(day)})" for day, value in lift.points[-6:]
        )))
    if known.signals:
        lines += [T.FACT_SIGNALS, *(f"- {signal.text}" for signal in known.signals)]
    return "\n".join(lines)


# --- the analyses ---


def _parts(answer: str) -> tuple[str, str]:
    """The two texts out of the answer, whatever is written around the object."""
    try:
        data = json.loads(answer[answer.index("{"): answer.rindex("}") + 1], strict=False)
        coach, student = data["coach"].strip(), data["student"].strip()
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise UnavailableError(T.ANALYSIS_BAD) from exc
    if not coach or not student:
        raise UnavailableError(T.ANALYSIS_BAD)
    return coach, student


def analyses(db: Session, person_id: int, shared_only: bool = False) -> list[ProgressAnalysis]:
    """Newest first."""
    stmt = select(ProgressAnalysis).where(ProgressAnalysis.person_id == person_id)
    if shared_only:
        stmt = stmt.where(ProgressAnalysis.shared_at.is_not(None))
    return list(db.scalars(stmt.order_by(ProgressAnalysis.id.desc())))


def get(db: Session, analysis_id: int) -> ProgressAnalysis:
    row = db.get(ProgressAnalysis, analysis_id)
    if row is None:
        raise NotFoundError(T.ANALYSIS_NOT_FOUND)
    return row


def analyse(db: Session, person_id: int) -> ProgressAnalysis:
    if not body_service.measurements(db, person_id):
        raise ValidationError(T.ANALYSIS_NO_DATA)
    coach, student = _parts(_ask(db, T.AI_SYSTEM, facts(db, person_id)))
    row = ProgressAnalysis(person_id=person_id, coach_text=coach, student_text=student)
    db.add(row)
    db.commit()
    return row


def share(db: Session, analysis_id: int, student_text: str) -> ProgressAnalysis:
    """Give the student their part, in the coach's final words."""
    row = get(db, analysis_id)
    text = student_text.strip()[:3000]
    if not text:
        raise ValidationError(T.ANALYSIS_EMPTY)
    is_news = row.shared_at is None or row.student_text != text
    row.student_text = text
    row.shared_at = row.shared_at or progress.utcnow()
    db.commit()
    if is_news:
        notifications.notify_person(
            db, row.person, T.SHARED.format(text=text) + progress.link()
        )
    return row


def delete(db: Session, analysis_id: int) -> None:
    db.delete(get(db, analysis_id))
    db.commit()
