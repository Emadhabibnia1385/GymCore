"""A coach paying for a plan at the bank, to the platform owner's own gateway.

Coming back from the bank proves nothing: the gateway is asked, and only its yes moves the row
STARTED → PAID, in the same transaction that writes the `Payment` and adds the days. So asking
twice, a closed browser or a crash never gives the days twice and never loses them: the worker asks
again (`follow_up`), and a gateway says yes to the same payment every time.

The bank returns everybody to the installation's own address, the one the gateway was given.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.copy import gateway_texts as G
from app.copy import platform_texts as T
from app.core import tenancy
from app.core.config import base_settings
from app.core.exceptions import ConflictError, NotFoundError, UnavailableError, ValidationError
from app.core.secret_box import open_sealed, seal
from app.platform import billing, registry
from app.platform.db import platform_scope
from app.platform.models import (
    Account,
    OnlinePayment,
    OnlineState,
    Payment,
    PaymentState,
    PlatformSetting,
    utcnow,
)
from app.services import gateways, notifications

logger = logging.getLogger(__name__)

# Not in periods.DEFAULTS: the code is never part of the settings anybody reads.
_PROVIDER, _CODE, _ON = "gateway", "gateway_code", "gateway_on"
_PURPOSE = "platform-gateway"
_ASK_AFTER = timedelta(minutes=3)  # the coach may still be typing at the bank
_GIVE_UP = timedelta(minutes=45)  # a bank page lives far shorter
_UNCLEAR = timedelta(days=1)
_OPEN = (OnlineState.STARTED, OnlineState.FAILED, OnlineState.UNKNOWN)


# --- the owner's gateway ---


def _get(db: Session, key: str) -> str:
    row = db.get(PlatformSetting, key)
    return row.value if row is not None else ""


def _set(db: Session, key: str, value: str) -> None:
    db.merge(PlatformSetting(key=key, value=value))


def _code(db: Session) -> str:
    return open_sealed(_get(db, _CODE), _PURPOSE, base_settings().secret_key)


def config(db: Session) -> gateways.Config | None:
    provider, code = _get(db, _PROVIDER), _code(db)
    return gateways.Config(provider, code) if provider in gateways.PROVIDERS and code else None


def has_address() -> bool:
    return base_settings().app_base_url.startswith("https://")


def is_on(db: Session) -> bool:
    return _get(db, _ON) == "1" and has_address() and config(db) is not None


def view(db: Session) -> dict:
    """What the owner sees; of the code only its last letters."""
    return {
        "provider": _get(db, _PROVIDER), "code_end": _code(db)[-4:], "on": _get(db, _ON) == "1",
        "has_address": has_address(),
    }


def _return_url(token: str) -> str:
    return f"{base_settings().app_base_url.rstrip('/')}/api/subscription-pay/{token}/return"


def connect(provider: str, code: str) -> None:
    """Kept once the gateway itself has accepted it: a payment is opened and left there, so no
    money moves. A different gateway starts switched off."""
    if not has_address():
        raise ConflictError(G.NEEDS_ADDRESS)
    with platform_scope() as db:
        before = _get(db, _PROVIDER)
        if not code.strip() and before == provider:
            code = _code(db)
    code = gateways.check_merchant(provider, code)
    gateways.start(gateways.Config(provider, code), 10_000, _return_url("check"), "GymCore")
    with platform_scope() as db:
        if before != provider:
            _set(db, _ON, "0")
        _set(db, _PROVIDER, provider)
        _set(db, _CODE, seal(code, _PURPOSE, base_settings().secret_key))


def switch(on: bool) -> None:
    with platform_scope() as db:
        if on and config(db) is None:
            raise ConflictError(G.NEEDS_CODE)
        if on and not has_address():
            raise ConflictError(G.NEEDS_ADDRESS)
        _set(db, _ON, "1" if on else "0")


def disconnect() -> None:
    """Payments on their way are asked about once more first; after this nobody can ask."""
    follow_up(utcnow() + _ASK_AFTER)
    with platform_scope() as db:
        for key in (_PROVIDER, _CODE):
            _set(db, key, "")
        _set(db, _ON, "0")


# --- paying ---


def begin(plan_id: int) -> str:
    """The bank's address to send the coach of the current panel to."""
    with platform_scope() as db:
        account, _ = billing.buying(db, plan_id)
        if not is_on(db):
            raise ConflictError(T.ONLINE_OFF)
        earlier = list(db.scalars(select(OnlinePayment.id).where(
            OnlinePayment.account_id == account.id, OnlinePayment.state == OnlineState.STARTED
        )))
    # They may have paid a minute ago and lost the way back: ask before taking it twice.
    if any([settle(row_id) == OnlineState.PAID for row_id in earlier]):
        raise ConflictError(T.ONLINE_JUST_PAID)
    with platform_scope() as db:
        account, plan = billing.buying(db, plan_id)
        found = config(db)
        if found is None:
            raise ConflictError(T.ONLINE_OFF)
        row = OnlinePayment(
            account_id=account.id, workspace_id=tenancy.current().id, plan_id=plan.id,
            title=plan.title, amount=plan.price, days=plan.days, athletes=plan.athletes,
            gateway=found.provider,
        )
        db.add(row)
        db.flush()
        phone = account.phone
    try:
        started = gateways.start(
            found, row.amount, _return_url(row.token), T.ONLINE_ABOUT.format(title=row.title), phone
        )
    except (UnavailableError, ValidationError):
        _move(row.id, OnlineState.FAILED)
        raise
    with platform_scope() as db:
        db.get(OnlinePayment, row.id).authority = started.authority
    return started.url


def _move(row_id: int, state: OnlineState) -> bool:
    """Out of STARTED, once."""
    with platform_scope() as db:
        return db.execute(
            update(OnlinePayment)
            .where(OnlinePayment.id == row_id, OnlinePayment.state == OnlineState.STARTED)
            .values(state=state).execution_options(synchronize_session=False)
        ).rowcount == 1


def by_token(token: str) -> OnlinePayment:
    with platform_scope() as db:
        row = db.scalar(select(OnlinePayment).where(OnlinePayment.token == token))
    if row is None:
        raise NotFoundError(T.ONLINE_NOT_FOUND)
    return row


def settle(row_id: int, back: bool = False) -> OnlineState:
    """Ask the gateway and add the days if it says paid. Never raises for a gateway that does not
    answer or a booking that fails: the row stays as it is and is asked about again.

    `back`: the coach has left the bank, so a clear «not paid» is final now.
    """
    with platform_scope() as db:
        row, found = db.get(OnlinePayment, row_id), config(db)
    if row.state not in _OPEN or not row.authority or not found or found.provider != row.gateway:
        return row.state
    try:
        answer = gateways.verify(found, row.authority, row.amount)
    except UnavailableError:
        return row.state
    if answer.paid:
        try:
            _book(row, answer.reference or row.authority)
        except Exception:  # the money is in the bank; the worker asks and books again
            logger.exception("online payment %s of a coach is paid but not booked yet", row.id)
            return row.state
        return OnlineState.PAID
    if back or row.created_at < utcnow() - _GIVE_UP:
        _move(row.id, OnlineState.FAILED)
        return OnlineState.FAILED
    return row.state


def _book(row: OnlinePayment, ref: str) -> None:
    with platform_scope() as db:
        moved = db.execute(
            update(OnlinePayment)
            .where(OnlinePayment.id == row.id, OnlinePayment.state.in_(_OPEN))
            .values(state=OnlineState.PAID).execution_options(synchronize_session=False)
        ).rowcount
        if moved != 1:
            return  # booked a moment ago by somebody else
        payment = Payment(
            account_id=row.account_id, plan_id=row.plan_id, title=row.title, amount=row.amount,
            days=row.days, athletes=row.athletes, method=row.gateway,
            reference=f"{row.gateway}:{row.authority}", state=PaymentState.APPROVED,
            decided_at=utcnow(),
        )
        db.add(payment)
        db.flush()
        db.execute(
            update(OnlinePayment).where(OnlinePayment.id == row.id).values(payment_id=payment.id)
            .execution_options(synchronize_session=False)
        )
        actor = T.ONLINE_ACTOR.format(gateway=G.NAMES[row.gateway], ref=ref)
        until = billing.open_days(db, payment, actor)
        name = db.get(Account, row.account_id).name
    registry.forget()
    billing.tell(row.account_id, T.COACH_APPROVED.format(title=row.title, until=until))
    tell_owner(T.OWNER_ONLINE.format(name=name, title=row.title, amount=row.amount, ref=ref))


def tell_owner(text: str) -> None:
    """What it is about has happened already, so a failure is only logged."""
    try:
        with tenancy.use(tenancy.main()):
            notifications.notify_owner(text)
    except Exception:
        logger.exception("telling the platform's owner failed")


def follow_up(now: datetime | None = None) -> None:
    """For the worker, every minute: payments whose coach never came back."""
    now = now or utcnow()
    with platform_scope() as db:
        rows = list(db.scalars(
            select(OnlinePayment).where(OnlinePayment.state == OnlineState.STARTED)
            .order_by(OnlinePayment.id).limit(50)
        ))
    for row in rows:
        age = now - row.created_at
        if age < _ASK_AFTER or settle(row.id) != OnlineState.STARTED or age < _UNCLEAR:
            continue
        if not row.authority:
            _move(row.id, OnlineState.FAILED)
        elif _move(row.id, OnlineState.UNKNOWN):
            with platform_scope() as db:
                name = db.get(Account, row.account_id).name
            tell_owner(T.OWNER_ONLINE_UNKNOWN.format(
                name=name, title=row.title, amount=row.amount, gateway=G.NAMES[row.gateway],
                authority=row.authority,
            ))
