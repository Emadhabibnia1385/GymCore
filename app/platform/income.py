"""What the platform earns: worked out from the payments and periods each time, stored nowhere."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core import clock
from app.core.jalali import JALALI_MONTHS, gregorian_to_jalali
from app.platform import periods
from app.platform.models import Account, Payment, PaymentState, Period, PeriodKind

MONTHS = 12
SOON = 14  # days
AHEAD = 30


@dataclass(frozen=True)
class Month:
    key: str  # 1405-10
    label: str
    year: int
    income: int
    payments: int


@dataclass(frozen=True)
class Renewal:
    workspace_id: int
    name: str
    phone: str | None
    ends_on: date
    amount: int  # what they paid last


@dataclass(frozen=True)
class Overview:
    months: list[Month]  # the oldest first; the last is this month
    total: int
    monthly: int  # of the subscriptions running today, as if each were paid by the month
    paying: int
    expected: int  # when everyone whose time ends within 30 days renews what they had
    tried: int  # trials that are over, or ended early by paying
    converted: int
    before: int  # had a paid subscription 30 days ago
    lost: int  # of those, how many have none today
    renewals: list[Renewal]


def _paid_on(held: list[Period], day: date) -> Period | None:
    return next(
        (p for p in held if p.kind == PeriodKind.PAID and p.starts_on <= day <= p.ends_on), None
    )


def _months(rows: list[Payment], today: date) -> list[Month]:
    by_month: dict[tuple[int, int], list[int]] = {}
    for row in rows:
        paid_on = clock.local_date(row.decided_at)
        year, month, _ = gregorian_to_jalali(paid_on.year, paid_on.month, paid_on.day)
        by_month.setdefault((year, month), []).append(row.amount)
    year, month, _ = gregorian_to_jalali(today.year, today.month, today.day)
    wanted = []
    for back in range(MONTHS - 1, -1, -1):
        index = year * 12 + month - 1 - back
        wanted.append((index // 12, index % 12 + 1))
    return [
        Month(f"{y}-{m:02}", JALALI_MONTHS[m - 1], y, sum(by_month.get((y, m), ())),
              len(by_month.get((y, m), ())))
        for y, m in wanted
    ]


def overview(db: Session) -> Overview:
    today = clock.today()
    paid = list(db.scalars(select(Payment).where(Payment.state == PaymentState.APPROVED)))
    amounts = {row.id: row for row in paid}
    last_paid: dict[int, Payment] = {}
    for row in sorted(paid, key=lambda p: p.id):
        last_paid[row.account_id] = row
    monthly = paying = expected = tried = converted = before = lost = 0
    renewals: list[Renewal] = []
    accounts = db.scalars(select(Account).order_by(Account.id).options(
        selectinload(Account.periods), selectinload(Account.workspaces)))
    for account in accounts:
        held = account.periods
        ends_on = periods.last_day(held)
        now = _paid_on(held, today)
        # Who paid before the trial ended is a customer, though their days start later.
        is_customer = any(p.kind == PeriodKind.PAID and p.ends_on >= today for p in held)
        paying += is_customer
        priced = now or next(
            (p for p in held if p.kind == PeriodKind.PAID and p.ends_on >= today), None)
        if priced is not None and priced.payment_id in amounts:
            payment = amounts[priced.payment_id]
            monthly += round(payment.amount * 30 / payment.days)
        has_paid = account.id in last_paid
        converted += has_paid
        tried += has_paid or (ends_on is not None and ends_on < today)
        if _paid_on(held, today - timedelta(days=AHEAD)):
            before += 1
            lost += not is_customer
        if has_paid and ends_on is not None and today <= ends_on <= today + timedelta(days=AHEAD):
            amount = last_paid[account.id].amount
            expected += amount
            if ends_on <= today + timedelta(days=SOON) and account.workspaces:
                renewals.append(Renewal(
                    account.workspaces[0].id, account.name, account.phone, ends_on, amount))
    return Overview(
        months=_months(paid, today), total=sum(p.amount for p in paid), monthly=monthly,
        paying=paying, expected=expected, tried=tried, converted=converted, before=before,
        lost=lost, renewals=sorted(renewals, key=lambda r: r.ends_on),
    )
