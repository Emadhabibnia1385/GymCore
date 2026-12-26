"""Selling and keeping students, on the web: advice, who is at risk, campaigns, discount codes,
invites and the sales report. The student's side: the price with a code, and inviting friends."""

from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_crm import SOURCE_LABELS
from app.api.web_deps import current_person, require_admin
from app.copy import growth_texts as G
from app.core import clock
from app.core.exceptions import DomainError
from app.core.jalali import format_jalali
from app.db.session import get_db, session_scope
from app.models import Campaign, DiscountCode, OrderStatus, Person, WebSession
from app.models.setting import (
    KEY_CHECKIN_DAY,
    KEY_CHECKIN_ON,
    KEY_QUIET_DAYS,
    KEY_REFERRAL_FRIEND,
    KEY_REFERRAL_ON,
    KEY_REFERRAL_REWARD,
    KEY_SALES_GOAL,
)
from app.notifications import service as ledger
from app.services import campaigns, catalog, discounts, retention, sales, web_accounts
from app.services import settings as settings_service

admin = APIRouter(
    prefix="/api/admin/growth", tags=["growth"], dependencies=[Depends(require_admin)]
)
student = APIRouter(prefix="/api/me", tags=["growth"])

# A code is short enough to guess at; whoever keeps missing waits.
wrong_codes = web_accounts.Window(limit=20, seconds=60 * 60)


class Saved(BaseModel):
    ok: bool = True
    message: str


def _by(session: WebSession) -> str:
    return str(session.telegram_user_id or f"web:{session.person_id}")


# --- settings ---


class GrowthSettings(BaseModel):
    referral_on: bool
    friend_percent: int = Field(ge=1, le=discounts.MAX_PERCENT)
    reward_percent: int = Field(ge=0, le=discounts.MAX_PERCENT, description="0: no reward")
    checkin_on: bool
    checkin_day: int = Field(ge=0, le=6, description="0 is شنبه, 6 is جمعه")
    quiet_days: int = Field(ge=3, le=90)
    sales_goal: int = Field(ge=0, le=10**12, description="Toman in a month; 0: no goal")


_FLAGS = {"referral_on": KEY_REFERRAL_ON, "checkin_on": KEY_CHECKIN_ON}
_NUMBERS = {
    "friend_percent": KEY_REFERRAL_FRIEND, "reward_percent": KEY_REFERRAL_REWARD,
    "checkin_day": KEY_CHECKIN_DAY, "quiet_days": KEY_QUIET_DAYS, "sales_goal": KEY_SALES_GOAL,
}


@admin.get(
    "/settings", response_model=GrowthSettings, operation_id="growth_settings",
    summary="تنظیمات فروش، دعوت دوستان و چک‌این",
)
def read_settings(db: Session = Depends(get_db)) -> GrowthSettings:
    """Inviting friends, the weekly check-in, the quiet days before «at risk», the month's goal."""
    return GrowthSettings(
        **{name: settings_service.get_bool(db, key) for name, key in _FLAGS.items()},
        **{name: settings_service.get_int(db, key) for name, key in _NUMBERS.items()},
    )


@admin.put(
    "/settings", response_model=GrowthSettings, operation_id="growth_settings_save",
    summary="ذخیرهٔ تنظیمات فروش، دعوت دوستان و چک‌این",
)
def save_settings(body: GrowthSettings, db: Session = Depends(get_db)) -> GrowthSettings:
    """Replaces all of them. Turning on check-ins starts a weekly reminder to online students."""
    for name, key in {**_FLAGS, **_NUMBERS}.items():
        settings_service.set_value(db, key, str(int(getattr(body, name))))
    return read_settings(db)


# --- advice ---


class SuggestionView(BaseModel):
    key: str
    title: str
    body: str
    count: int
    audience: str | None
    text: str | None
    wants_code: bool
    link: str | None


class GoalView(BaseModel):
    goal: int
    income: int
    left: int
    days: int
    per_day: int


class Advice(BaseModel):
    goal: GoalView
    rows: list[SuggestionView]


@admin.get(
    "/suggestions", response_model=Advice, operation_id="growth_suggestions",
    summary="پیشنهادهای فروش و بازاریابی امروز",
)
def suggestions(db: Session = Depends(get_db)) -> Advice:
    """What to do for sales and retention today, nearest money first. `audience` and `text` are
    ready for a campaign; `link` is the panel page where the rest is done."""
    return Advice(
        goal=GoalView(**sales.goal(db)),
        rows=[SuggestionView(**vars(row)) for row in sales.suggestions(db)],
    )


class RiskRow(BaseModel):
    person_id: int
    student: str
    phone: str | None
    course_id: int
    class_title: str
    high: bool
    score: int
    reasons: list[str]
    contacted: bool


@admin.get(
    "/at-risk", response_model=list[RiskRow], operation_id="growth_at_risk",
    summary="ورزشکاران در خطر رفتن با دلیل",
)
def at_risk(db: Session = Depends(get_db)) -> list[RiskRow]:
    """Students with a running course who have gone quiet, and why; the coach's recent contacts
    (a note or a follow-up in the last week) come last."""
    return [
        RiskRow(
            person_id=r.person.id, student=r.person.name, phone=r.person.phone,
            course_id=r.course.id, class_title=r.course.class_type.title, high=r.high,
            score=r.score, reasons=r.reasons, contacted=r.contacted,
        )
        for r in retention.at_risk(db)
    ]


# --- campaigns ---

AudienceKey = Literal[
    "all", "in_person", "online", "at_risk", "ending", "ended_recent", "ended_long",
    "never_bought", "unpaid_order", "debtors", "loyal", "birthday",
]


class AudienceView(BaseModel):
    key: str
    label: str
    count: int


class RecipientRow(BaseModel):
    person_id: int
    name: str
    phone: str | None
    status: str  # send | recent (wrote to them this week) | no_bot | stopped (wants none)


class CampaignIn(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    audience: AudienceKey
    text: str = Field(min_length=1, max_length=3500, description="{نام}، {کد} و {لینک} پر می‌شوند")
    code_id: int | None = None
    include_recent: bool = False


class CampaignView(BaseModel):
    id: int
    title: str
    audience_label: str
    text: str
    code: str | None
    date: str
    recipients: int
    delivered: int
    failed: int
    returned: int
    revenue: int


def _campaign(db: Session, row: Campaign) -> CampaignView:
    result = campaigns.result(db, row)
    return CampaignView(
        id=row.id, title=row.title, audience_label=G.AUDIENCES.get(row.audience, row.audience),
        text=row.text, code=row.code.code if row.code else None,
        date=format_jalali(clock.local_date(row.created_at)), recipients=row.recipients,
        **vars(result),
    )


@admin.get(
    "/audiences", response_model=list[AudienceView], operation_id="campaign_audiences",
    summary="گروه‌های ورزشکاران برای کمپین",
)
def audiences(db: Session = Depends(get_db)) -> list[AudienceView]:
    """Every group a campaign can be sent to, with how many active students are in it now."""
    return [AudienceView(key=key, label=label, count=len(campaigns.audience(db, key)))
            for key, label in G.AUDIENCES.items()]


@admin.get(
    "/audiences/{key}", response_model=list[RecipientRow], operation_id="campaign_recipients",
    summary="اعضای یک گروه و این‌که پیام به چه کسی می‌رسد",
)
def recipients(
    key: AudienceKey, include_recent: bool = False, db: Session = Depends(get_db)
) -> list[RecipientRow]:
    """`send`: gets it. `recent`: got a campaign in the last week, so is left out unless
    `include_recent`. `no_bot`: has no Telegram or Bale chat; call them instead.
    `stopped`: asked for no campaigns, and is never written to."""
    return [
        RecipientRow(person_id=r.person.id, name=r.person.name, phone=r.person.phone,
                     status=r.status)
        for r in campaigns.recipients(db, key, include_recent)
    ]


@admin.get(
    "/campaigns", response_model=list[CampaignView], operation_id="campaigns_list",
    summary="کمپین‌ها و نتیجهٔ هر کدام",
)
def list_campaigns(db: Session = Depends(get_db)) -> list[CampaignView]:
    """Newest first. `returned` paid within 30 days after it, `revenue` is what they paid."""
    return [_campaign(db, row) for row in campaigns.list_campaigns(db)]


def _deliver() -> None:
    with session_scope() as db:
        ledger.dispatch_due(db)


@admin.post(
    "/campaigns", response_model=Saved, status_code=201, operation_id="campaign_send",
    summary="ارسال کمپین به یک گروه از ورزشکاران",
)
def send_campaign(
    body: CampaignIn, after: BackgroundTasks, session: WebSession = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Saved:
    """Sends a real message to every student of the group and cannot be taken back. Look at
    `campaign_recipients` first and have the coach agree to the words."""
    row = campaigns.send(
        db, body.title, body.audience, body.text, body.code_id, body.include_recent, _by(session)
    )
    after.add_task(_deliver)
    return Saved(message=G.CAMPAIGN_SENT.format(n=row.recipients))


# --- discount codes ---


class CodeIn(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    title: str | None = Field(default=None, max_length=150)
    percent: int | None = Field(default=None, description="1 to 90; this or `amount`")
    amount: int | None = Field(default=None, le=10**12, description="Toman; this or `percent`")
    product_id: int | None = None
    expires_on: date | None = Field(default=None, description="its last day")
    max_uses: int | None = None
    new_only: bool = Field(default=False, description="only a first purchase")
    active: bool = True


class CodeView(CodeIn):
    id: int
    product: str | None
    expires: str | None
    expired: bool
    uses: int
    paid: int
    revenue: int
    discount: int
    link: str | None


def _code(row: DiscountCode, usage: discounts.Usage | None) -> CodeView:
    used = usage or discounts.Usage(0, 0, 0, 0)
    return CodeView(
        id=row.id, code=row.code, title=row.title, percent=row.percent, amount=row.amount,
        product_id=row.product_id, product=row.product.title if row.product else None,
        expires_on=row.expires_on, expires=format_jalali(row.expires_on) if row.expires_on
        else None, expired=bool(row.expires_on and row.expires_on < clock.today()),
        max_uses=row.max_uses, new_only=row.new_only, active=row.active, uses=used.uses,
        paid=used.paid, revenue=used.revenue, discount=used.discount,
        link=discounts.order_link(row.code),
    )


@admin.get(
    "/codes", response_model=list[CodeView], operation_id="codes_list",
    summary="کدهای تخفیف و فروش هر کدام",
)
def list_codes(db: Session = Depends(get_db)) -> list[CodeView]:
    """The coach's codes; invite and reward codes are made by themselves and not listed."""
    usage = discounts.usage(db)
    return [_code(row, usage.get(row.id)) for row in discounts.codes(db)]


@admin.post(
    "/codes", response_model=CodeView, status_code=201, operation_id="code_add",
    summary="ساخت کد تخفیف",
)
def add_code(
    body: CodeIn, session: WebSession = Depends(require_admin), db: Session = Depends(get_db)
) -> CodeView:
    """A percent or an amount off an order in the panel."""
    return _code(discounts.save(db, None, **body.model_dump(), by=_by(session)), None)


@admin.put(
    "/codes/{code_id}", response_model=CodeView, operation_id="code_save",
    summary="ویرایش کد تخفیف",
)
def save_code(code_id: int, body: CodeIn, db: Session = Depends(get_db)) -> CodeView:
    """Orders made with it before keep their price."""
    row = discounts.save(db, code_id, **body.model_dump())
    return _code(row, discounts.usage(db).get(row.id))


@admin.delete(
    "/codes/{code_id}", response_model=Saved, operation_id="code_delete",
    summary="حذف کد تخفیفی که استفاده نشده",
)
def delete_code(code_id: int, db: Session = Depends(get_db)) -> Saved:
    """Refused once an order or a campaign used it; switch it off instead."""
    discounts.delete(db, code_id)
    return Saved(message="کد حذف شد.")


# --- the sales report ---


class SourceRow(BaseModel):
    source: str
    label: str
    leads: int
    won: int
    revenue: int


class LostRow(BaseModel):
    reason: str
    label: str
    count: int


class ProductRow(BaseModel):
    title: str
    orders: int
    paid: int
    revenue: int


class ReferrerRow(BaseModel):
    person_id: int
    name: str
    friends: int


class SalesReport(BaseModel):
    days: int
    leads: int
    won: int
    open_leads: int
    pipeline: int
    sources: list[SourceRow]
    lost: list[LostRow]
    orders: int
    waiting_receipt: int
    waiting_review: int
    cancelled: int
    paid: int
    revenue: int
    average: int
    discount: int
    products: list[ProductRow]
    referrers: list[ReferrerRow]


@admin.get(
    "/report", response_model=SalesReport, operation_id="sales_report",
    summary="گزارش فروش: سرنخ‌ها، سفارش‌ها و معرف‌ها",
)
def report(
    days: int = Query(default=90, ge=7, le=730), db: Session = Depends(get_db)
) -> SalesReport:
    """The last `days`: leads by source with what they paid, why leads were lost, what orders
    turned into, sales by product. `pipeline` is the worth the coach wrote on open leads."""
    data = sales.report(db, days)
    for row in data["sources"]:
        row["label"] = SOURCE_LABELS[row["source"]]
    for row in data["lost"]:
        row["label"] = G.LOST_REASONS[row["reason"]]
    return SalesReport(**data)


# --- the student ---


class QuoteIn(BaseModel):
    product_id: int
    code: str = Field(min_length=1, max_length=100)


class QuoteView(BaseModel):
    code: str
    price: int
    discount: int
    total: int


@student.post(
    "/orders/quote", response_model=QuoteView, operation_id="me_order_quote",
    summary="قیمت دوره با کد تخفیف",
)
def quote(
    body: QuoteIn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> QuoteView:
    """The price of a product with a discount code, before ordering. Orders nothing."""
    key = str(person.id)
    if wrong_codes.blocked(key):
        raise HTTPException(status_code=429, detail=G.CODE_THROTTLED)
    try:
        deal = discounts.quote(db, person, catalog.for_sale(db, body.product_id), body.code)
    except DomainError:
        wrong_codes.hit(key)
        raise
    return QuoteView(
        code=deal.code.code, price=deal.price, discount=deal.discount, total=deal.total
    )


class CampaignChoice(BaseModel):
    on: bool = Field(description="whether campaigns reach this student")


@student.get(
    "/campaigns", response_model=CampaignChoice, operation_id="me_campaigns",
    summary="پیام تبلیغاتی می‌گیرم یا نه",
)
def campaign_choice(person: Person = Depends(current_person)) -> CampaignChoice:
    """Messages about the student's own courses are not campaigns and always come."""
    return CampaignChoice(on=not person.no_campaigns)


@student.put(
    "/campaigns", response_model=CampaignChoice, operation_id="me_campaigns_save",
    summary="روشن یا خاموش کردن پیام‌های تبلیغاتی",
)
def save_campaign_choice(
    body: CampaignChoice, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> CampaignChoice:
    """Off: no campaign reaches this student, whatever the coach picks."""
    person.no_campaigns = not body.on
    db.commit()
    return body


class RewardView(BaseModel):
    code: str
    percent: int
    until: str | None
    usable: bool


class ReferralView(BaseModel):
    on: bool
    code: str | None = None
    link: str | None = None
    friend_percent: int = 0
    reward_percent: int = 0
    invited: int = 0
    joined: int = 0
    rewards: list[RewardView] = []


@student.get(
    "/referral", response_model=ReferralView, operation_id="me_referral",
    summary="کد دعوت من، دوستانی که آمده‌اند و جایزه‌ها",
)
def referral(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> ReferralView:
    """The student's own invite code and link, and the reward codes they have earned."""
    earned = [
        RewardView(code=row.code, percent=row.percent or 0, usable=usable,
                   until=format_jalali(row.expires_on) if row.expires_on else None)
        for row, usable in discounts.rewards(db, person.id)
    ]
    if not discounts.referral_on(db):
        return ReferralView(on=False, rewards=earned)
    row = discounts.invite_code(db, person)
    friends = discounts.invited(db, person.id)
    return ReferralView(
        on=True, code=row.code, link=discounts.order_link(row.code),
        friend_percent=discounts.percent_of(db, row) or 0,
        reward_percent=settings_service.get_int(db, KEY_REFERRAL_REWARD), invited=len(friends),
        joined=sum(order.order_status == OrderStatus.APPROVED for order in friends),
        rewards=earned,
    )
