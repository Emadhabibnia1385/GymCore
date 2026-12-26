"""What is selling, what is not, and what to do about it today.

Everything is read from leads, orders and payments the moment it is asked for. The advice is
plain rules, not a model: the coach can always see which people a line is about.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.copy import growth_texts as G
from app.core import clock
from app.models import (
    OPEN_LEAD_STATUSES,
    DiscountCode,
    Lead,
    LeadStatus,
    OrderStatus,
    Payment,
    Person,
    SiteRegistration,
)
from app.models.setting import KEY_SALES_GOAL
from app.services import campaigns, catalog, discounts, receipts
from app.services import check_ins as check_ins_service
from app.services import finance as finance_service
from app.services import settings as settings_service
from app.services import site_registrations as site_service

_DISCOUNTED = {"ended_long", "never_bought"}  # where a code usually earns its cost


@dataclass(frozen=True)
class Suggestion:
    key: str
    title: str
    body: str
    count: int
    audience: str | None  # a campaign opens on this group ...
    text: str | None  # ... with these words
    wants_code: bool
    link: str | None  # or the page where it is done


def suggestions(db: Session) -> list[Suggestion]:
    """Nearest money first: paid, about to pay, about to leave, gone, never came."""
    found: list[Suggestion] = []

    def add(key: str, count: int = 0, audience: str | None = None, link: str | None = None):
        title, body, text = G.SUGGESTIONS[key]
        found.append(Suggestion(
            key, title.replace("{n}", str(count)), body, count, audience, text,
            key in _DISCOUNTED, link,
        ))

    def group(key: str) -> None:
        if count := len(campaigns.audience(db, key)):
            add(key, count, audience=key)

    waiting = len(receipts.waiting(db)) + sum(
        row.order_status == OrderStatus.RECEIPT_SENT for row in site_service.list_rows(db, True))
    if waiting:
        add("receipts", waiting, link="/finance")
    group("unpaid_order")
    yesterday = clock.today() - timedelta(days=1)
    leads = sum(
        clock.local_date(lead.created_at) <= yesterday and lead.next_follow_up is None
        for lead in db.scalars(select(Lead).where(Lead.status == LeadStatus.NEW)))
    if leads:
        add("leads", leads, link="/followups")
    prices = sum(course.next_tuition is None for course in receipts.ending(db))
    if prices:
        add("prices", prices, link="/followups")
    if answers := check_ins_service.count_waiting(db):
        add("check_ins", answers, link="/check-ins")
    for key in ("at_risk", "ended_recent", "ended_long", "never_bought", "birthday"):
        group(key)
    if discounts.referral_on(db):
        group("loyal")
    else:
        add("referral", link="settings")
    if not catalog.products(db, only_active=True):
        add("no_products", link="/catalog")
    if not check_ins_service.is_on(db):
        add("check_in_off", link="settings")
    if not settings_service.get_int(db, KEY_SALES_GOAL):
        add("goal", link="settings")
    return found


def goal(db: Session) -> dict:
    """This Jalali month against the coach's goal."""
    today = clock.today()
    first, last = finance_service.jalali_month_bounds(*finance_service.month_of(today))
    income = finance_service.report_between(db, first, last).income
    target = settings_service.get_int(db, KEY_SALES_GOAL)
    days = (last - today).days + 1  # today still counts
    left = max(target - income, 0)
    return {"goal": target, "income": income, "left": left, "days": days,
            "per_day": -(-left // days)}


def _money_of(db: Session, people: set[int]) -> dict[int, int]:
    if not people:
        return {}
    return {person_id: int(total) for person_id, total in db.execute(
        select(Payment.person_id, func.sum(Payment.amount))
        .where(Payment.person_id.in_(people)).group_by(Payment.person_id))}


def report(db: Session, days: int = 90) -> dict:
    """The last `days`: where leads come from and end up, and what orders turn into."""
    since = clock.today() - timedelta(days=days - 1)
    leads = [lead for lead in db.scalars(select(Lead))]
    fresh = [lead for lead in leads if clock.local_date(lead.created_at) >= since]
    money = _money_of(db, {lead.person_id for lead in fresh if lead.person_id})
    sources: dict[str, dict] = {}
    reasons: dict[str, int] = defaultdict(int)
    seen: set[int] = set()
    for lead in sorted(fresh, key=lambda row: row.id):
        row = sources.setdefault(
            lead.source.value, {"source": lead.source.value, "leads": 0, "won": 0, "revenue": 0})
        row["leads"] += 1
        if lead.status == LeadStatus.WON:
            row["won"] += 1
            if lead.person_id and lead.person_id not in seen:  # asked twice, paid once
                seen.add(lead.person_id)
                row["revenue"] += money.get(lead.person_id, 0)
        elif lead.status == LeadStatus.LOST:
            reasons[lead.lost_reason.value if lead.lost_reason else "OTHER"] += 1

    orders = [
        row for row in db.scalars(select(SiteRegistration).where(
            SiteRegistration.order_status.is_not(None), SiteRegistration.mode != "import",
            SiteRegistration.order_status != OrderStatus.FREE))
        if clock.local_date(row.created_at) >= since
    ]
    paid = [row for row in orders if row.order_status == OrderStatus.APPROVED]
    received = dict(db.execute(
        select(Payment.id, Payment.amount)
        .where(Payment.id.in_([row.payment_id for row in paid if row.payment_id]))).all())
    products: dict[str, dict] = {}
    for row in orders:
        line = products.setdefault(
            row.product or "—", {"title": row.product or "—", "orders": 0, "paid": 0, "revenue": 0})
        line["orders"] += 1
        if row.order_status == OrderStatus.APPROVED:
            line["paid"] += 1
            line["revenue"] += received.get(row.payment_id, 0)
    revenue = sum(received.values())
    return {
        "days": days,
        "leads": len(fresh), "won": sum(lead.status == LeadStatus.WON for lead in fresh),
        "open_leads": sum(lead.status in OPEN_LEAD_STATUSES for lead in leads),
        "pipeline": sum(lead.value or 0 for lead in leads if lead.status in OPEN_LEAD_STATUSES),
        "sources": sorted(sources.values(), key=lambda r: (-r["revenue"], -r["leads"])),
        "lost": sorted(({"reason": key, "count": n} for key, n in reasons.items()),
                       key=lambda r: -r["count"]),
        "orders": len(orders),
        "waiting_receipt": sum(
            r.order_status in (OrderStatus.PENDING, OrderStatus.REJECTED) for r in orders),
        "waiting_review": sum(r.order_status == OrderStatus.RECEIPT_SENT for r in orders),
        "cancelled": sum(r.order_status == OrderStatus.CANCELLED for r in orders),
        "paid": len(paid), "revenue": revenue,
        "average": round(revenue / len(paid)) if paid else 0,
        "discount": sum(row.discount for row in paid),
        "products": sorted(products.values(), key=lambda r: (-r["revenue"], -r["orders"])),
        "referrers": _referrers(db),
    }


def _referrers(db: Session) -> list[dict]:
    """Students by the friends they brought who paid; since the beginning."""
    rows = db.execute(
        select(Person.id, Person.name, func.count())
        .join(DiscountCode, DiscountCode.referrer_id == Person.id)
        .join(SiteRegistration, SiteRegistration.code_id == DiscountCode.id)
        .where(SiteRegistration.order_status == OrderStatus.APPROVED)
        .group_by(Person.id, Person.name).order_by(func.count().desc()).limit(10)
    )
    return [{"person_id": pid, "name": name, "friends": count} for pid, name, count in rows]
