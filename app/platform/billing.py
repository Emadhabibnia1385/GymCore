"""Plans, and the money coaches pay for them.

A payment is decided once and gives one period, whatever is pressed or answered twice: the row
is claimed with a conditional update, and `periods.payment_id` is unique underneath it.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.copy import platform_texts as T
from app.core import tenancy
from app.core.config import base_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.jalali import format_jalali
from app.platform import coaches, periods, registry
from app.platform.db import platform_scope
from app.platform.models import (
    Account,
    Payment,
    PaymentState,
    PeriodKind,
    Plan,
    PlatformSetting,
    WorkspaceRow,
    utcnow,
)
from app.services import notifications, pictures

logger = logging.getLogger(__name__)

MAX_PRICE = 10_000_000_000
_NUMBERS = {"trial_days": (1, 365), "grace_days": (0, 60), "close_days": (0, 365),
            "signup_daily": (1, 500)}


# --- plans ---


def plans(db: Session, only_active: bool = False) -> list[Plan]:
    stmt = select(Plan).order_by(Plan.price, Plan.id)
    return list(db.scalars(stmt.where(Plan.active) if only_active else stmt))


def save_plan(
    db: Session, plan_id: int | None, title: str, description: str | None, price: int,
    days: int, athletes: int | None, active: bool,
) -> Plan:
    """What was bought before keeps its own title, days and price."""
    title = " ".join((title or "").split())[:80]
    if not title:
        raise ValidationError(T.PLAN_TITLE)
    if not 0 <= price <= MAX_PRICE:
        raise ValidationError(T.PLAN_PRICE)
    if not 1 <= days <= 730:
        raise ValidationError(T.BAD_DAYS)
    if athletes is not None and athletes < 1:
        raise ValidationError(T.PLAN_ATHLETES)
    row = db.get(Plan, plan_id) if plan_id else Plan()
    if row is None:
        raise NotFoundError(T.PLAN_NOT_FOUND)
    row.title, row.price, row.days, row.athletes = title, price, days, athletes
    row.description, row.active = (description or "").strip()[:300] or None, active
    db.add(row)
    db.flush()
    return row


# --- settings ---


def settings(db: Session) -> dict[str, str]:
    return {key: periods.setting(db, key) for key in periods.DEFAULTS}


def save_settings(db: Session, values: dict[str, str]) -> None:
    for key, raw in values.items():
        if key not in periods.DEFAULTS:
            continue
        value = str(raw).strip()[:300]
        if key in _NUMBERS:
            low, high = _NUMBERS[key]
            if not value.isascii() or not value.isdigit() or not low <= int(value) <= high:
                raise ValidationError(T.BAD_SETTING.format(name=T.SETTING_NAMES[key]))
        if key == "card_number":
            value = "".join(c for c in value if not c.isspace() and c != "-")
            if value and not (value.isascii() and value.isdigit() and len(value) == 16):
                raise ValidationError(T.BAD_SETTING.format(name=T.SETTING_NAMES[key]))
        if key in ("sales_open", "signup_open"):
            value = "1" if value in ("1", "true", "True") else "0"
        row = db.get(PlatformSetting, key)
        if row is None:
            db.add(PlatformSetting(key=key, value=value))
        else:
            row.value = value


# --- payments ---


def _folder() -> Path:
    """Beside the first coach's files, and in no coach's folder."""
    return base_settings().upload_dir / "platform"


def _account_of(db: Session, workspace_id: int) -> Account:
    return coaches.get(db, workspace_id).account


def _new(account: Account, plan: Plan, amount: int, method: str, **more) -> Payment:
    return Payment(
        account_id=account.id, plan_id=plan.id, title=plan.title, amount=amount, days=plan.days,
        athletes=plan.athletes, method=method, **more,
    )


def buying(db: Session, plan_id: int) -> tuple[Account, Plan]:
    """The coach of the current panel and the plan they picked, or why they cannot buy it now."""
    # Locked where the database can, so two presses cannot both find nothing waiting.
    account = db.scalar(
        select(Account).join(WorkspaceRow)
        .where(WorkspaceRow.id == tenancy.current().id).with_for_update(of=Account)
    )
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise NotFoundError(T.PLAN_NOT_FOUND)
    if not plan.active:
        raise ConflictError(T.PLAN_CLOSED)
    if periods.setting(db, "sales_open") != "1":
        raise ConflictError(T.SALES_CLOSED)
    if db.scalar(select(Payment.id).where(
        Payment.account_id == account.id, Payment.state == PaymentState.WAITING
    ).limit(1)):
        raise ConflictError(T.ALREADY_WAITING)
    return account, plan


def send_receipt(plan_id: int, content: bytes) -> int:
    """The coach of the current panel paid by card and sends the picture."""
    with platform_scope() as db:
        account, plan = buying(db, plan_id)
        name = f"{uuid.uuid4().hex}.webp"
        pictures.save(content, _folder() / name, 1600)
        row = _new(account, plan, plan.price, "card", receipt=name)
        db.add(row)
        db.flush()
        coaches.log(db, account.id, account.name, T.E_SENT.format(title=plan.title))
        told = T.OWNER_NEW_PAYMENT.format(
            name=account.name, title=plan.title, amount=plan.price
        )
        payment_id = row.id
    with tenancy.use(tenancy.main()):
        notifications.notify_owner(told)
    return payment_id


def receipt_path(db: Session, payment_id: int) -> Path:
    row = db.get(Payment, payment_id)
    path = _folder() / row.receipt if row is not None and row.receipt else None
    if path is None or not path.is_file():
        raise NotFoundError(T.FILE_MISSING)
    return path


def _claim(db: Session, payment_id: int, state: PaymentState, reason: str | None = None) -> Payment:
    row = db.get(Payment, payment_id)
    if row is None:
        raise NotFoundError(T.PAYMENT_NOT_FOUND)
    moved = db.execute(
        update(Payment).where(Payment.id == row.id, Payment.state == PaymentState.WAITING)
        .values(state=state, reason=reason, decided_at=utcnow())
        .execution_options(synchronize_session=False)
    ).rowcount
    if moved != 1:
        raise ConflictError(T.ALREADY_DECIDED)
    db.refresh(row)
    return row


def open_days(db: Session, row: Payment, actor: str) -> str:
    """The days that were paid for, added once; their last day, in words."""
    account = db.scalar(select(Account).where(Account.id == row.account_id).with_for_update())
    period = coaches._give(
        db, account, PeriodKind.PAID, row.title, row.days, row.athletes, row.id
    )
    until = format_jalali(period.ends_on)
    coaches.log(db, account.id, actor, T.E_APPROVED.format(title=row.title, until=until))
    return until


def approve(payment_id: int, actor: str) -> None:
    with platform_scope() as db:
        row = _claim(db, payment_id, PaymentState.APPROVED)
        until = open_days(db, row, actor)
        told, account_id = T.COACH_APPROVED.format(title=row.title, until=until), row.account_id
    registry.forget()
    tell(account_id, told)


def reject(payment_id: int, reason: str, actor: str) -> None:
    reason = coaches._reason(reason)
    with platform_scope() as db:
        row = _claim(db, payment_id, PaymentState.REJECTED, reason)
        coaches.log(
            db, row.account_id, actor, T.E_REJECTED.format(title=row.title, reason=reason)
        )
        told, account_id = T.COACH_REJECTED.format(title=row.title, reason=reason), row.account_id
    tell(account_id, told)


def record(
    workspace_id: int, plan_id: int, amount: int, reference: str | None, actor: str,
    method: str = "manual",
) -> None:
    """Money that has already arrived: noted by the owner, or with a reference; the same one
    never counts twice."""
    if not 0 <= amount <= MAX_PRICE:
        raise ValidationError(T.BAD_AMOUNT)
    reference = (reference or "").strip()[:120] or None
    with platform_scope() as db:
        account, plan = _account_of(db, workspace_id), db.get(Plan, plan_id)
        if plan is None:
            raise NotFoundError(T.PLAN_NOT_FOUND)
        if reference and db.scalar(select(Payment.id).where(Payment.reference == reference)):
            raise ConflictError(T.REFERENCE_USED)
        row = _new(
            account, plan, amount, method, reference=reference,
            state=PaymentState.APPROVED, decided_at=utcnow(),
        )
        db.add(row)
        db.flush()
        until = open_days(db, row, actor)
        told, account_id = T.COACH_APPROVED.format(title=row.title, until=until), account.id
    registry.forget()
    tell(account_id, told)


def tell(account_id: int, text: str) -> None:
    """Through the coach's own bot. The money is settled already, so a failure is only logged."""
    try:
        with platform_scope() as db:
            ids = [row.id for row in db.get(Account, account_id).workspaces]
        for workspace in filter(None, map(registry.get, ids)):
            with tenancy.use(workspace):
                notifications.notify_owner(text)
    except Exception:
        logger.exception("telling account %s failed", account_id)
