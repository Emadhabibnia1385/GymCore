"""Forms from the coach's website: an account, an order, and a one-time link to the bots.

The phone on a public form proves nothing. So a new person is made without it, an existing
student is only *suggested* to the coach, and a chat is joined through a link that the
website shows once to whoever filled the form. The password is returned once and only its
hash is kept.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.copy import site_texts as S
from app.core import clock
from app.core.config import get_settings
from app.core.exceptions import ConflictError, DomainError, NotFoundError, ValidationError
from app.core.phone import is_valid_phone, normalize_phone
from app.models import (
    BodyProfile,
    Course,
    CourseStatus,
    Gender,
    LeadSource,
    OrderStatus,
    PaymentKind,
    Person,
    Platform,
    Product,
    Role,
    SiteIntent,
    SiteRegistration,
    StudentType,
    WebCredential,
)
from app.services import body as body_service
from app.services import (
    catalog,
    discounts,
    notifications,
    person_merge,
    pictures,
    web_accounts,
    web_link,
)
from app.services import classes as classes_service
from app.services import courses as courses_service
from app.services import crm as crm_service
from app.services import packages as packages_service
from app.services import payments as payments_service
from app.services import persons as persons_service

LINK_TTL = timedelta(days=7)
START_PREFIX = "rg_"
CREATED, EXISTING, RECEIVED = "created", "existing", "received"
# A request that died half way may be resumed; one still running must not be.
_RESUME_AFTER = timedelta(minutes=2)
_LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"  # nothing that reads like something else
_OPEN = (OrderStatus.PENDING, OrderStatus.RECEIPT_SENT, OrderStatus.REJECTED)
_BY = "site"


@dataclass
class Outcome:
    status: str
    username: str | None = None
    password: str | None = None
    token: str | None = None


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


# --- receiving a form ---


def submit(db: Session, source_key: str, data: dict) -> Outcome:
    """Take one form. The same `source_key` again changes nothing and tells nothing."""
    row = db.scalar(select(SiteRegistration).where(SiteRegistration.source_key == source_key))
    if row is not None:
        if row.person_id or row.lead_id or row.mode == "import":
            _lost_answer(db, row, data["mode"])
            return Outcome(RECEIVED)
        if _aware(row.created_at) > _now() - _RESUME_AFTER:
            return Outcome(RECEIVED)
    else:
        row = _new_row(db, source_key, data)
        db.add(row)
        try:
            db.commit()
        except IntegrityError:  # the same form, arriving twice at once
            db.rollback()
            return Outcome(RECEIVED)
    return _process(db, row, data)


def _new_row(db: Session, source_key: str, data: dict) -> SiteRegistration:
    person, order = data["person"], data.get("order")
    typed = (person.get("phone") or "").strip()
    phone = normalize_phone(typed)
    if typed and not is_valid_phone(phone):  # the coach may still make it out, so it is not lost
        data = {**data, "answers": [
            {"label": S.INVALID_PHONE, "value": typed}, *(data.get("answers") or [])
        ]}
    amount = order["amount"] if order else None
    product = catalog.find_product(db, (order or {}).get("product"))
    return SiteRegistration(
        source_key=source_key, product_id=product.id if product else None,
        intent=SiteIntent(data["intent"]), mode=data["mode"],
        form_title=(data.get("form_title") or "")[:200] or None,
        submitted_at=datetime.fromisoformat(sent) if (sent := data.get("submitted_at")) else None,
        name=(person.get("name") or "").strip()[:150] or S.NO_NAME,
        claimed_phone=phone if is_valid_phone(phone) else None,
        payload=json.dumps(data, ensure_ascii=False, default=str),
        product=((order or {}).get("product") or "")[:200] or None, amount=amount,
        order_status=None if order is None
        else OrderStatus.PENDING if amount else OrderStatus.FREE,
    )


def _process(db: Session, row: SiteRegistration, data: dict) -> Outcome:
    form = row.form_title or "—"
    existing = _known(db, row)
    if row.intent == SiteIntent.LEAD:
        lead = crm_service.create_lead(
            db, row.name, row.claimed_phone, LeadSource.WEBSITE, form[:200], _BY
        )
        row.lead_id = lead.id
        db.commit()
        if row.mode != "import":  # an old request is history, not something to do today
            crm_service.add_follow_up(
                db, clock.today(), lead_id=lead.id, created_by=_BY,
                note=" · ".join(x for x in (S.FOLLOW_LEAD.format(form=form), _odd_phone(row)) if x),
            )
            _tell_coach(row, S.ARRIVED_LEAD, S.IN_LEADS)
        return Outcome(RECEIVED)
    if existing is not None:
        row.person_id = existing.id
        db.commit()
        if row.mode != "import":
            _follow(db, existing.id, S.FOLLOW_MATCH.format(form=form))
            _tell_coach(row, S.ARRIVED_MATCH)
        return Outcome(RECEIVED if row.mode == "import" else EXISTING)
    if row.mode == "import":
        return Outcome(RECEIVED)

    person = persons_service.create(db, row.name, student_type=StudentType.ONLINE)
    row.person_id, row.confirmed, row.made_person = person.id, True, True
    db.commit()
    _apply_body(db, row)
    _tell_coach(row, S.ARRIVED_NEW)
    if row.mode != "live":
        _follow(db, person.id, S.FOLLOW_UNSEEN)
        return Outcome(RECEIVED)
    username, password = _open_account(db, person.id)
    token = secrets.token_urlsafe(18)
    row.link_hash, row.link_expires_at = _hash(token), _now() + LINK_TTL
    db.commit()
    _follow(db, person.id, S.FOLLOW_NEW.format(form=form))
    return Outcome(CREATED, username, password, token)


def _known(db: Session, row: SiteRegistration) -> Person | None:
    """The student this phone belongs to: in their file, or typed on an earlier form that is
    already theirs. Without the second, a visitor who orders twice would get two accounts."""
    if not row.claimed_phone:
        return None
    person = persons_service.get_by_phone(db, row.claimed_phone) or db.scalar(
        select(Person).join(SiteRegistration, SiteRegistration.person_id == Person.id)
        .where(SiteRegistration.claimed_phone == row.claimed_phone,
               SiteRegistration.confirmed.is_(True), SiteRegistration.id != row.id)
        .order_by(SiteRegistration.id.desc()).limit(1)
    )
    return person if person is not None and person.role == Role.CLIENT else None


def _odd_phone(row: SiteRegistration) -> str | None:
    """What was typed as a phone and is not one. A lead's screen has no answers to read it from."""
    typed = (json.loads(row.payload)["person"].get("phone") or "").strip()
    return f"{S.INVALID_PHONE}: {typed}" if typed and not row.claimed_phone else None


def _tell_coach(row: SiteRegistration, what: str, where: str = S.IN_LIST) -> None:
    detail = " · ".join(x for x in (
        row.product or row.form_title, row.claimed_phone or _odd_phone(row)) if x)
    notifications.notify_owner(
        S.ARRIVED.format(what=what, name=row.name, detail=detail or "—", where=where)
    )


def _follow(db: Session, person_id: int, note: str) -> None:
    crm_service.add_follow_up(db, clock.today(), person_id=person_id, note=note, created_by=_BY)


def _lost_answer(db: Session, row: SiteRegistration, mode: str) -> None:
    """The website asks again after a live answer it never got: nobody saw the password."""
    if mode == "retry" and row.mode == "live":
        row.mode = "retry"
        db.commit()
        if row.confirmed and row.person_id:
            _follow(db, row.person_id, S.FOLLOW_UNSEEN)


def _open_account(db: Session, person_id: int) -> tuple[str, str]:
    password = "".join(secrets.choice(_LETTERS) for _ in range(12))
    for _ in range(20):
        username = f"user{secrets.randbelow(900_000) + 100_000}"
        try:
            web_accounts.set_credentials(db, person_id, username, password)
        except ConflictError:
            continue
        return username, password
    raise ConflictError(web_accounts.TAKEN)


def _apply_body(db: Session, row: SiteRegistration) -> None:
    """Copy the body answers over; a value out of range is left in the form, not fatal."""
    data = json.loads(row.payload)
    person = data["person"]
    today = clock.today()
    born = date.fromisoformat(person["birth_date"]) if person.get("birth_date") else None
    sent = clock.local_date(row.submitted_at) if row.submitted_at else today

    now = body_service.profile(db, row.person_id)
    fresh = {
        "gender": Gender(person["gender"]) if person.get("gender") else None,
        "birth_date": born if born and born < today else None, "height_cm": person.get("height_cm"),
        "job": person.get("job"), "goal": person.get("goal"),
    }
    known = {key: getattr(now, key, None) for key in fresh}
    # An old form must not overwrite what the coach has learned since.
    first, second = (known, fresh) if row.mode == "import" else (fresh, known)
    merged = {key: first[key] or second[key] for key in fresh}
    for key in ("injuries", "description"):
        merged[key] = getattr(now, key, None)
    try:
        body_service.save_profile(db, row.person_id, **merged)
    except ValidationError:
        db.rollback()
        merged["height_cm"] = getattr(now, "height_cm", None)
        body_service.save_profile(db, row.person_id, **merged)

    limits = {key: body_service.range_of(key) for key in body_service.SIZES}
    sizes = {
        key: value for key, value in (data.get("measurement") or {}).items()
        if key in limits and value is not None and limits[key][0] <= value <= limits[key][1]
    }
    if sizes:
        saved = body_service.save_measurement(db, row.person_id, min(sent, today), sizes)
        row.measurement_id = saved.id
        db.commit()


# --- the coach's side ---


def get(db: Session, registration_id: int) -> SiteRegistration:
    row = db.get(SiteRegistration, registration_id)
    if row is None:
        raise NotFoundError(S.NOT_FOUND)
    return row


def list_rows(db: Session, waiting: bool = False, limit: int = 200) -> list[SiteRegistration]:
    """Newest first; `waiting` keeps those the coach still has something to do about."""
    query = select(SiteRegistration).where(SiteRegistration.intent != SiteIntent.LEAD)
    if waiting:
        query = query.where(
            (SiteRegistration.order_status == OrderStatus.RECEIPT_SENT)
            | (SiteRegistration.confirmed.is_(False) & (SiteRegistration.mode != "import"))
        )
    return list(db.scalars(query.order_by(SiteRegistration.id.desc()).limit(limit)))


def match(db: Session, row: SiteRegistration) -> Person | None:
    """The student it is joined to, or the one whose phone was typed in the form."""
    if row.person_id is not None:
        return db.get(Person, row.person_id)
    return _known(db, row)


def _student(db: Session, person_id: int) -> Person:
    person = persons_service.get(db, person_id)
    if person.role != Role.CLIENT:
        raise ConflictError(S.JOIN_STUDENT)
    return person


def accept(
    db: Session, registration_id: int, person_id: int | None = None
) -> SiteRegistration:
    """The coach vouches for it: it joins the student he picks, the suggested one, or becomes
    a new one."""
    row = get(db, registration_id)
    if row.confirmed:
        raise ConflictError(S.ALREADY_CONFIRMED)
    if row.intent == SiteIntent.LEAD:
        raise ConflictError(S.LEAD_ONLY)
    person = _student(db, person_id) if person_id else match(db, row)
    if person is None:
        person = persons_service.create(
            db, row.name, row.claimed_phone, student_type=StudentType.ONLINE
        )
        row.made_person = True
    row.person_id = person.id
    row.confirmed = True
    db.commit()
    _apply_body(db, row)
    if row.order_status == OrderStatus.PENDING and row.mode != "import":
        notifications.notify_person(
            db, person, S.ACCEPTED.format(product=row.product or "—", amount=row.amount),
            by_sms=True,
        )
    return row


def join(db: Session, registration_id: int, person_id: int) -> SiteRegistration:
    """The account this form made belongs to a student the coach already has: one file remains.

    The student's own sign-in and body facts win; what they lack comes from the form."""
    row = get(db, registration_id)
    if not row.made_person or not row.confirmed or row.person_id is None:
        raise ConflictError(S.CANNOT_JOIN)
    keep, extra = _student(db, person_id), _student(db, row.person_id)
    if keep.id == extra.id:
        raise ConflictError(S.ALREADY_CONFIRMED)
    # Flushed only: `merge` stores all of it, or takes all of it back.
    facts, more = db.get(BodyProfile, keep.id), db.get(BodyProfile, extra.id)
    if facts is not None and more is not None:
        for column in BodyProfile.__table__.columns:
            if getattr(facts, column.name) is None:
                setattr(facts, column.name, getattr(more, column.name))
        db.delete(more)
    own = select(WebCredential.person_id).where(WebCredential.person_id == keep.id)
    if db.scalar(own) is not None:
        db.execute(delete(WebCredential).where(WebCredential.person_id == extra.id))
    row.made_person = False
    db.flush()
    person_merge.merge(db, keep.id, extra.id, apply=True)
    return get(db, registration_id)


def suggested_days(db: Session, row: SiteRegistration) -> int | None:
    product = db.get(Product, row.product_id) if row.product_id else None
    return product.days if product is not None else None


def _keep_phone(db: Session, row: SiteRegistration) -> None:
    """Paid and approved: the coach has dealt with this person, so the typed phone is theirs.
    With it on file the bots find the same person instead of making another."""
    person = db.get(Person, row.person_id)
    if person.phone or not row.claimed_phone:
        return
    if persons_service.get_by_phone(db, row.claimed_phone) is None:
        person.phone = row.claimed_phone
        db.commit()


def _open_term(db: Session, row: SiteRegistration, amount: int, days: int) -> int:
    """The online course the order bought; after the running one, when there is one."""
    last = db.scalar(
        select(func.max(Course.end_date))
        .where(Course.client_id == row.person_id, Course.status == CourseStatus.ACTIVE)
    )
    start = max(clock.today(), last + timedelta(days=1)) if last else clock.today()
    return courses_service.create_term(
        db, row.person_id, start, start + timedelta(days=days), amount, row.product, commit=False
    ).id


def suggested_package(db: Session, row: SiteRegistration) -> int | None:
    """The product's own package, or what the coach opened last time for the same title."""
    product = db.get(Product, row.product_id) if row.product_id else None
    if product is not None and product.package_id:
        return product.package_id
    if not row.product:
        return None
    return db.scalar(
        select(SiteRegistration.package_id)
        .where(SiteRegistration.product == row.product, SiteRegistration.package_id.is_not(None))
        .order_by(SiteRegistration.reviewed_at.desc()).limit(1)
    )


def sendable_package(db: Session, row: SiteRegistration) -> int | None:
    """The suggested package, if a student would find something in it."""
    package_id = suggested_package(db, row)
    try:
        return packages_service.check_sendable(db, package_id).id if package_id else None
    except DomainError:
        return None


def approve(
    db: Session, registration_id: int, amount: int, package_id: int | None, by: str,
    days: int | None = None, method: str = S.METHOD,
) -> SiteRegistration:
    """The money arrived: record it once, open the online course and the package."""
    row = get(db, registration_id)
    if not row.confirmed or row.person_id is None:
        raise ConflictError(S.NEEDS_PERSON)
    if amount <= 0:
        raise ValidationError(S.AMOUNT_REQUIRED)
    if package_id is not None:  # refuse a package that can't be sent before taking the money
        packages_service.check_sendable(db, package_id)
    if days:
        classes_service.remote_type(db)  # made on first use, which commits
    # The status moves and the payment is written in one transaction, so two presses pay once.
    moved = db.execute(
        update(SiteRegistration)
        .where(SiteRegistration.id == row.id, SiteRegistration.order_status.in_(_OPEN))
        .values(order_status=OrderStatus.APPROVED, reviewed_by=by, reviewed_at=_now(),
                reject_reason=None, package_id=package_id)
        .execution_options(synchronize_session=False)
    )
    if moved.rowcount != 1:
        db.rollback()
        raise ConflictError(S.NOT_REVIEWABLE)
    course_id = _open_term(db, row, amount, days) if days else None
    payment = payments_service.record(
        db, row.person_id, amount, PaymentKind.TUITION if course_id else PaymentKind.OTHER,
        clock.today(), course_id=course_id, method=method, note=row.product, created_by=by,
    )
    db.refresh(row)
    row.payment_id = payment.id
    db.commit()
    _keep_phone(db, row)
    discounts.reward_referrer(db, row)
    if package_id is not None:
        packages_service.assign(db, package_id, [row.person_id], created_by=by)
    else:
        _follow(db, row.person_id, S.FOLLOW_WRITE.format(product=row.product or "—"))
    return row


def reject(db: Session, registration_id: int, reason: str, by: str) -> SiteRegistration:
    row = get(db, registration_id)
    reason = (reason or "").strip()[:300]
    if not reason:
        raise ValidationError(S.REASON_REQUIRED)
    if row.order_status != OrderStatus.RECEIPT_SENT:
        raise ConflictError(S.NOT_REVIEWABLE)
    row.order_status, row.reject_reason = OrderStatus.REJECTED, reason
    row.reviewed_by, row.reviewed_at = by, _now()
    db.commit()
    notifications.notify_person(
        db, db.get(Person, row.person_id),
        S.REJECTED.format(product=row.product or "—", reason=reason),
        by_sms=True,
    )
    return row


# --- the student's side ---


def order(
    db: Session, person: Person, product_id: int, *, phone: str | None, coupon: str | None,
    answers: dict[int, str | list[str]], facts: dict, sizes: dict[str, float | None],
) -> SiteRegistration:
    """An order made in the panel: the same row a website form makes, already theirs."""
    product = catalog.for_sale(db, product_id)
    read = catalog.read_answers(db, answers)
    mine = db.scalars(select(SiteRegistration).where(
        SiteRegistration.person_id == person.id, SiteRegistration.confirmed.is_(True),
        SiteRegistration.mode != "import",
    )).all()
    if any(row.product == product.title and row.order_status in _OPEN for row in mine):
        raise ConflictError(S.ORDER_OPEN)
    deal = None
    if (coupon or "").strip():
        deal = discounts.quote(db, person, product, coupon, lock=True)
    before = any(row.order_status == OrderStatus.APPROVED for row in mine)
    row = _new_row(db, f"panel-{uuid.uuid4().hex}", {
        "mode": "panel", "intent": (SiteIntent.RENEWAL if before else SiteIntent.SIGNUP).value,
        "form_title": S.PANEL_FORM,
        "person": {**facts, "name": person.name, "phone": person.phone or phone},
        "measurement": sizes, "answers": read, "files": [],
        "order": {"product": product.title, "amount": deal.total if deal else product.price,
                  "coupon": deal.code.code if deal else None},
    })
    if deal:
        row.code, row.discount = deal.code, deal.discount
    row.person_id, row.confirmed = person.id, True
    db.add(row)
    db.commit()
    _apply_body(db, row)
    _follow(db, person.id, S.FOLLOW_ORDER.format(product=product.title))
    _tell_coach(row, S.ARRIVED_ORDER)
    return row


def _own(db: Session, registration_id: int, person_id: int) -> SiteRegistration:
    row = db.get(SiteRegistration, registration_id)
    if row is None or row.person_id != person_id or not row.confirmed:
        raise NotFoundError(S.NOT_FOUND)
    return row


def cancel(db: Session, registration_id: int, person_id: int) -> None:
    """Before anything was sent to look at; the coach still sees that it was cancelled."""
    row = _own(db, registration_id, person_id)
    done = db.execute(
        update(SiteRegistration).where(
            SiteRegistration.id == row.id,
            SiteRegistration.order_status.in_((OrderStatus.PENDING, OrderStatus.REJECTED)),
        ).values(order_status=OrderStatus.CANCELLED)
    )
    db.commit()
    if done.rowcount != 1:
        raise ConflictError(S.CANNOT_CANCEL)


def add_photo(
    db: Session, registration_id: int, person_id: int, slot: int, content: bytes
) -> None:
    row = _own(db, registration_id, person_id)
    if row.measurement_id is None or row.order_status not in _OPEN:
        raise ConflictError(S.NO_PHOTOS_NOW)
    body_service.set_photo(db, row.measurement_id, slot, content)


def orders_of(db: Session, person_id: int) -> list[SiteRegistration]:
    """The student's own orders; one the coach has not confirmed is not theirs yet."""
    return list(db.scalars(
        select(SiteRegistration).where(
            SiteRegistration.person_id == person_id, SiteRegistration.confirmed.is_(True),
            SiteRegistration.order_status.is_not(None),
            SiteRegistration.order_status.not_in((OrderStatus.FREE, OrderStatus.CANCELLED)),
            SiteRegistration.mode != "import",
        ).order_by(SiteRegistration.id.desc())
    ))


def _receipts() -> Path:
    return get_settings().upload_dir / "receipts"


def receipt_path(row: SiteRegistration) -> Path:
    path = _receipts() / row.receipt_file if row.receipt_file else None
    if path is None or not path.is_file():
        raise NotFoundError(S.RECEIPT_MISSING)
    return path


def receipt_files(db: Session, person_id: int) -> list[Path]:
    """For when the student is deleted."""
    return [_receipts() / name for name in db.scalars(
        select(SiteRegistration.receipt_file).where(
            SiteRegistration.person_id == person_id, SiteRegistration.receipt_file.is_not(None)
        )
    )]


def send_receipt(
    db: Session, registration_id: int, person_id: int, content: bytes
) -> SiteRegistration:
    row = _own(db, registration_id, person_id)
    if row.order_status not in _OPEN:
        raise ConflictError(S.NO_RECEIPT_NOW)
    old = row.receipt_file
    name = f"{uuid.uuid4().hex}.webp"
    pictures.save(content, _receipts() / name, 1600)
    row.receipt_file, row.order_status, row.reject_reason = name, OrderStatus.RECEIPT_SENT, None
    db.commit()
    if old:
        (_receipts() / old).unlink(missing_ok=True)
    notifications.notify_owner(S.RECEIPT_ARRIVED.format(
        name=row.name, product=row.product or "—", amount=row.amount or 0
    ))
    return row


# --- the one-time bot link ---


def _answered(platform: Platform) -> str:
    return "bale_answered" if platform == Platform.BALE else "telegram_answered"


def pending_link(db: Session, token: str, platform: Platform) -> SiteRegistration | None:
    row = db.scalar(select(SiteRegistration).where(SiteRegistration.link_hash == _hash(token)))
    if (
        row is None or row.person_id is None or getattr(row, _answered(platform))
        or row.link_expires_at is None or _aware(row.link_expires_at) < _now()
    ):
        return None
    return row


def username_of(db: Session, row: SiteRegistration) -> str:
    return db.scalar(
        select(WebCredential.username).where(WebCredential.person_id == row.person_id)
    ) or "—"


def answer_link(
    db: Session, token: str, platform: Platform, user_id: str, person: Person, accepted: bool
) -> str | None:
    """Use the link up on this platform; returns a web_link outcome, or None when it is dead
    or refused."""
    row = pending_link(db, token, platform)
    if row is None:
        return None
    column = getattr(SiteRegistration, _answered(platform))
    taken = db.execute(
        update(SiteRegistration).where(SiteRegistration.id == row.id, column.is_(False))
        .values({column: True})
    )
    db.commit()
    if taken.rowcount != 1 or not accepted:
        return None
    outcome = web_link.link(db, row.person_id, person, user_id, platform)
    if outcome in (web_link.REFUSED_BOTH, web_link.REFUSED_HAS_WEB):
        _follow(db, row.person_id, S.FOLLOW_LINK)
    return outcome

