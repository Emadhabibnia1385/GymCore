"""Before the first session: is it safe to train, and what was agreed.

Health answers are for the athlete and the coach only; the bots never carry them, and no agent or
API key may read them (`web_deps.people_only`). Nothing here gives medical advice: a «yes» only
tells the coach to look before training starts.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.copy import onboarding_texts as T
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.jalali import format_jalali
from app.core.phone import is_valid_phone, normalize_phone
from app.models import Contract, ContractStatus, ContractTemplate, HealthForm, Person, Role
from app.models.setting import KEY_COACH_NAME
from app.services import notifications
from app.services import settings as settings_service

FRESH = timedelta(days=365)  # a body changes; after a year it is asked again
MAX_BODY = 20_000


def _now() -> datetime:
    return datetime.now(UTC)


def aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _student(db: Session, person_id: int) -> Person:
    person = db.get(Person, person_id)
    if person is None or person.role != Role.CLIENT:
        raise NotFoundError(T.STUDENT_NOT_FOUND)
    return person


def _link(page: str) -> str:
    base = get_settings().app_base_url.rstrip("/")
    return T.OPEN.format(url=f"{base}{page}") if base else ""


# --- the health questionnaire ---


def forms_of(db: Session, person_id: int) -> list[HealthForm]:
    """Newest first."""
    return list(db.scalars(
        select(HealthForm).where(HealthForm.person_id == person_id).order_by(HealthForm.id.desc())
    ))


def waiting_form(db: Session, person_id: int) -> HealthForm | None:
    return next((f for f in forms_of(db, person_id) if f.answered_at is None), None)


def is_old(form: HealthForm) -> bool:
    return form.answered_at is not None and _now() - aware(form.answered_at) > FRESH


def ask_health(db: Session, person_id: int) -> HealthForm:
    person = _student(db, person_id)
    if waiting_form(db, person_id) is not None:
        raise ConflictError(T.ALREADY_ASKED)
    row = HealthForm(person_id=person.id)
    db.add(row)
    db.commit()
    notifications.notify_person(db, person, T.ASKED + _link("/health"))
    return row


def _long(raw: str | None) -> str | None:
    return (raw or "").strip()[:2000] or None


def answer_health(
    db: Session, person: Person, yes: list[str], details: str | None = None,
    injuries: str | None = None, medicines: str | None = None,
    emergency_name: str | None = None, emergency_phone: str | None = None,
) -> HealthForm:
    _student(db, person.id)
    if set(yes) - T.QUESTIONS.keys():
        raise ValidationError(T.UNKNOWN)
    if yes and not _long(details):
        raise ValidationError(T.DETAILS)
    phone = normalize_phone(emergency_phone) if (emergency_phone or "").strip() else None
    if phone is not None and not is_valid_phone(phone):
        raise ValidationError(T.PHONE)
    row = waiting_form(db, person.id)
    if row is None:
        row = HealthForm(person_id=person.id)
        db.add(row)
    row.yes = " ".join(code for code in T.QUESTIONS if code in yes)
    row.details, row.injuries, row.medicines = _long(details), _long(injuries), _long(medicines)
    row.emergency_name = " ".join((emergency_name or "").split())[:80] or None
    row.emergency_phone, row.answered_at = phone, _now()
    db.commit()
    words = T.FLAGGED if yes else T.ANSWERED
    notifications.notify_owner(
        words.format(name=person.name, n=len(set(yes))) + _link(f"/students/{person.id}")
    )
    return row


def review(db: Session, form_id: int, text: str) -> HealthForm:
    row = db.get(HealthForm, form_id)
    if row is None:
        raise NotFoundError(T.NOT_FOUND)
    if row.answered_at is None:
        raise ConflictError(T.NOT_ANSWERED)
    text = (text or "").strip()[:500]
    if not text:
        raise ValidationError(T.REVIEW)
    row.review, row.reviewed_at = text, _now()
    db.commit()
    return row


def to_review(db: Session) -> list[HealthForm]:
    """Each athlete's newest answers, where a «yes» has not been looked at yet."""
    newest: dict[int, HealthForm] = {}
    for row in db.scalars(
        select(HealthForm).options(selectinload(HealthForm.person))
        .where(HealthForm.answered_at.is_not(None)).order_by(HealthForm.id)
    ):
        newest[row.person_id] = row
    return [row for row in newest.values() if row.yes and row.reviewed_at is None]


def still_waiting(db: Session) -> list[HealthForm]:
    return list(db.scalars(
        select(HealthForm).options(selectinload(HealthForm.person))
        .where(HealthForm.answered_at.is_(None)).order_by(HealthForm.id)
    ))


# --- the coach's texts ---


def templates(db: Session) -> list[ContractTemplate]:
    return list(db.scalars(
        select(ContractTemplate).where(ContractTemplate.active.is_(True))
        .order_by(ContractTemplate.id)
    ))


def _template(db: Session, template_id: int) -> ContractTemplate:
    row = db.get(ContractTemplate, template_id)
    if row is None or not row.active:
        raise NotFoundError(T.TEMPLATE_NOT_FOUND)
    return row


def save_template(
    db: Session, title: str, body: str, template_id: int | None = None
) -> ContractTemplate:
    title, body = " ".join((title or "").split())[:120], (body or "").strip()
    if not title:
        raise ValidationError(T.TITLE)
    if not body:
        raise ValidationError(T.BODY)
    if len(body) > MAX_BODY:
        raise ValidationError(T.LONG.format(n=MAX_BODY))
    row = _template(db, template_id) if template_id else ContractTemplate()
    row.title, row.body = title, body
    db.add(row)
    db.commit()
    return row


def remove_template(db: Session, template_id: int) -> None:
    _template(db, template_id).active = False
    db.commit()


# --- one athlete's contract ---


def contracts_of(db: Session, person_id: int) -> list[Contract]:
    """Newest first."""
    return list(db.scalars(
        select(Contract).where(Contract.person_id == person_id).order_by(Contract.id.desc())
    ))


def contract(db: Session, contract_id: int, person_id: int | None = None) -> Contract:
    row = db.get(Contract, contract_id)
    if row is None or (person_id is not None and (
        row.person_id != person_id or row.status == ContractStatus.CANCELLED
    )):
        raise NotFoundError(T.CONTRACT_NOT_FOUND)
    return row


def send_contract(db: Session, template_id: int, person_id: int) -> Contract:
    template, person = _template(db, template_id), _student(db, person_id)
    body = template.body
    for mark, value in (
        ("{نام}", person.name), ("{تاریخ}", format_jalali(clock.today())),
        ("{مربی}", settings_service.get_value(db, KEY_COACH_NAME)),
    ):
        body = body.replace(mark, value)
    row = Contract(
        person_id=person.id, title=template.title, body=body, status=ContractStatus.WAITING
    )
    db.add(row)
    db.commit()
    notifications.notify_person(
        db, person, T.SENT.format(title=row.title) + _link(f"/contracts/{row.id}")
    )
    return row


def seal(row: Contract) -> str:
    """The same words, name and moment always give the same seal; anything else does not."""
    moment = aware(row.signed_at).astimezone(UTC).replace(microsecond=0).isoformat()
    text = "\n".join((row.title, row.body, row.signed_name, moment))
    return hashlib.sha256(text.encode()).hexdigest()


def sign(db: Session, contract_id: int, person: Person, name: str, agree: bool) -> Contract:
    row = contract(db, contract_id, person.id)
    name = " ".join((name or "").split())[:150]
    if len(name.split()) < 2:
        raise ValidationError(T.NAME)
    if not agree:
        raise ValidationError(T.AGREE)
    row.signed_name, row.signed_at = name, _now().replace(microsecond=0)
    stamp = seal(row)
    values = {"status": ContractStatus.SIGNED, "signed_name": name,
              "signed_at": row.signed_at, "seal": stamp}
    db.expire(row)
    taken = db.execute(
        update(Contract).where(Contract.id == contract_id,
                               Contract.status == ContractStatus.WAITING)
        .values(**values).execution_options(synchronize_session=False)
    )
    db.commit()
    if taken.rowcount != 1:  # signed already, or taken back by the coach meanwhile
        raise ConflictError(T.DONE)
    db.refresh(row)
    notifications.notify_owner(T.SIGNED.format(name=person.name, title=row.title))
    return row


def cancel_contract(db: Session, contract_id: int) -> Contract:
    taken = db.execute(
        update(Contract).where(Contract.id == contract(db, contract_id).id,
                               Contract.status == ContractStatus.WAITING)
        .values(status=ContractStatus.CANCELLED).execution_options(synchronize_session=False)
    )
    db.commit()
    if taken.rowcount != 1:
        raise ConflictError(T.STAYS)
    row = contract(db, contract_id)
    db.refresh(row)
    return row


def unsigned(db: Session) -> list[Contract]:
    return list(db.scalars(
        select(Contract).options(selectinload(Contract.person))
        .where(Contract.status == ContractStatus.WAITING).order_by(Contract.id)
    ))
