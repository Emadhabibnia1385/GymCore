"""The platform in the web panel: the owner's console, a coach's own subscription, bots and
address, and the page behind a coach's invitation. See docs/platform.md."""

from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.web import Me, _open_session
from app.api.web_deps import coach_panel, require_admin, require_owner
from app.copy import platform_texts as T
from app.core import clock, tenancy
from app.core.config import base_settings
from app.core.exceptions import AuthError
from app.core.jalali import (
    JALALI_MONTHS,
    format_jalali,
    gregorian_to_jalali,
    jalali_to_gregorian,
)
from app.db.session import get_db
from app.models import Person, Platform, WebSession
from app.platform import (
    billing,
    channels,
    coaches,
    income,
    leads,
    online,
    periods,
    provision,
    registry,
    signup,
)
from app.platform import owner as platform_owner
from app.platform.db import platform_scope
from app.platform.models import (
    Event,
    Lead,
    OnlineState,
    Payment,
    PaymentState,
    PeriodKind,
    Plan,
    WorkspaceRow,
    WorkspaceState,
)
from app.services import capacity, web_accounts, web_link

owner = APIRouter(
    prefix="/api/platform", tags=["platform"], dependencies=[Depends(require_owner)]
)
coach = APIRouter(
    prefix="/api/admin", tags=["subscription"],
    dependencies=[Depends(require_admin), Depends(coach_panel)],
)
public = APIRouter(prefix="/api", tags=["platform"])

_MAX_RECEIPT = 15 * 1024 * 1024
invite_tries = web_accounts.Window(limit=20, seconds=60 * 60)
signup_tries = web_accounts.Window(limit=20, seconds=60 * 60)


class Done(BaseModel):
    ok: bool = True


class PlanView(BaseModel):
    id: int
    title: str
    description: str | None
    price: int
    days: int
    athletes: int | None
    active: bool


class PlanBody(BaseModel):
    title: str = Field(max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    price: int
    days: int
    athletes: int | None = None
    active: bool = True


class PaymentView(BaseModel):
    id: int
    workspace_id: int
    coach: str
    title: str
    amount: int
    method: str
    reference: str | None
    state: str
    reason: str | None
    date: str
    has_receipt: bool


class Standing(BaseModel):
    """Where a subscription stands today."""

    access: str  # open | read_only | closed | suspended
    late: bool  # past its last day, though still open
    kind: str | None  # TRIAL | PAID | GIFT
    title: str | None
    ends: str | None
    days_left: int | None  # negative once it has ended
    limit: int | None


class CoachRow(BaseModel):
    id: int
    name: str
    phone: str | None
    host: str
    state: str  # BUILDING | READY | SUSPENDED
    problem: str | None
    standing: Standing


class EventView(BaseModel):
    date: str
    actor: str
    text: str


class BotView(BaseModel):
    platform: str
    username: str
    linked: bool  # the coach's own account is known, so messages about the panel arrive


class DomainView(BaseModel):
    host: str
    verified: bool


class CoachView(CoachRow):
    slug: str
    note: str | None
    since: str
    athletes: int | None  # with a running course; None when it cannot be read
    url: str
    bots: list[BotView]
    domain: DomainView | None
    payments: list[PaymentView]
    events: list[EventView]


class Overview(BaseModel):
    coaches: int
    paying: int
    trial: int
    ending: int  # within a week
    stopped: int  # read only, closed or suspended
    income: int  # of this Jalali month
    month: str
    waiting: list[PaymentView]
    rows: list[CoachRow]
    domain: str
    ready_to_sell: bool  # there is a plan, and a card or a gateway to pay to


class CoachBody(BaseModel):
    name: str = Field(max_length=200)
    slug: str = Field(max_length=60)
    phone: str | None = Field(default=None, max_length=30)
    note: str | None = Field(default=None, max_length=2000)


class NewCoach(CoachBody):
    trial_days: int | None = None
    lead_id: int | None = None  # who ordered it


class Reason(BaseModel):
    reason: str = Field(max_length=1000)


class Gift(Reason):
    days: int


class ManualPayment(BaseModel):
    plan_id: int
    amount: int
    reference: str | None = Field(default=None, max_length=120)


class Made(BaseModel):
    id: int
    invite: str | None  # shown once; None when the panel could not be built


class Link(BaseModel):
    url: str


class Settings(BaseModel):
    trial_days: str
    grace_days: str
    close_days: str
    card_number: str
    card_name: str
    support: str
    sales_open: str
    signup_open: str
    signup_daily: str


# --- shapes ---


def _standing(row: WorkspaceRow, rules: periods.Rules, today: date) -> Standing:
    held = row.account.periods
    now, ends = periods.current(held, today), periods.last_day(held)
    # Someone who bought before the trial ended is a customer already.
    shown = next((p for p in held if p.kind == PeriodKind.PAID and p.ends_on >= today), now)
    access = (
        tenancy.SUSPENDED if row.state == WorkspaceState.SUSPENDED
        else periods.access(ends, today, rules)
    )
    return Standing(
        access=access, late=ends is not None and ends < today,
        kind=shown.kind.value if shown else None, title=shown.title if shown else None,
        ends=format_jalali(ends) if ends else None,
        days_left=(ends - today).days if ends else None,
        limit=now.athletes if now else None,
    )


def _host(row: WorkspaceRow) -> str:
    return next((d.host for d in row.domains if d.verified_at), registry.host_of(row.slug))


def _row(row: WorkspaceRow, rules: periods.Rules, today: date) -> CoachRow:
    return CoachRow(
        id=row.id, name=row.account.name, phone=row.account.phone, host=_host(row),
        state=row.state.value, problem=row.problem, standing=_standing(row, rules, today),
    )


def _payment(row: Payment) -> PaymentView:
    return PaymentView(
        id=row.id, workspace_id=row.account.workspaces[0].id, coach=row.account.name,
        title=row.title, amount=row.amount, method=row.method, reference=row.reference,
        state=row.state.value, reason=row.reason, has_receipt=row.receipt is not None,
        date=format_jalali(clock.local_date(row.created_at)),
    )


def _plan(row: Plan) -> PlanView:
    return PlanView.model_validate(row, from_attributes=True)


def _bots(row: WorkspaceRow) -> list[BotView]:
    return [
        BotView(platform=b.platform, username=b.username, linked=bool(b.owner_ids))
        for b in sorted(row.bots, key=lambda b: b.platform, reverse=True)
    ]


def _domain(row: WorkspaceRow) -> DomainView | None:
    return next((DomainView(host=d.host, verified=d.verified_at is not None)
                 for d in row.domains), None)


def _name(session: WebSession = Depends(require_owner), db: Session = Depends(get_db)) -> str:
    """Who did it, for the history."""
    return db.get(Person, session.person_id).name


# --- the owner ---


@owner.get("/overview", response_model=Overview, operation_id="platform_overview")
def overview() -> Overview:
    today = clock.today()
    jy, jm, _ = gregorian_to_jalali(today.year, today.month, today.day)
    first = jalali_to_gregorian(jy, jm, 1)
    with platform_scope() as db:
        rules = periods.rules(db)
        rows = [_row(r, rules, today) for r in db.scalars(
            select(WorkspaceRow).order_by(WorkspaceRow.id.desc()))]
        paid = sum(
            p.amount for p in db.scalars(
                select(Payment).where(Payment.state == PaymentState.APPROVED))
            if clock.local_date(p.decided_at) >= first
        )
        waiting = db.scalars(
            select(Payment).where(Payment.state == PaymentState.WAITING).order_by(Payment.id))
        live = [r.standing for r in rows if r.standing.access == tenancy.OPEN]
        return Overview(
            coaches=len(rows),
            paying=sum(s.kind == PeriodKind.PAID and not s.late for s in live),
            trial=sum(s.kind == PeriodKind.TRIAL and not s.late for s in live),
            ending=sum(s.days_left is not None and s.days_left <= 7 for s in live),
            stopped=len(rows) - len(live), income=paid, month=JALALI_MONTHS[jm - 1],
            waiting=[_payment(p) for p in waiting], rows=rows,
            domain=base_settings().platform_domain,
            ready_to_sell=bool(billing.plans(db, only_active=True))
            and (bool(periods.setting(db, "card_number")) or online.is_on(db)),
        )


@owner.post("/coaches", response_model=Made, status_code=201, operation_id="platform_coach_add")
def add_coach(body: NewCoach, by: str = Depends(_name)) -> Made:
    made = coaches.add(
        body.name, body.slug, body.phone, body.note, body.trial_days, by, lead_id=body.lead_id
    )
    with platform_scope() as db:
        ready = coaches.get(db, made).state == WorkspaceState.READY
    return Made(id=made, invite=coaches.invite(made, by) if ready else None)


@owner.get("/coaches/{coach_id}", response_model=CoachView, operation_id="platform_coach")
def one_coach(coach_id: int) -> CoachView:
    """The account and its subscription. Of the coach's athletes only how many there are."""
    with platform_scope() as db:
        row = coaches.get(db, coach_id)
        payments = db.scalars(
            select(Payment).where(Payment.account_id == row.account_id)
            .order_by(Payment.id.desc()).limit(30))
        events = db.scalars(
            select(Event).where(Event.account_id == row.account_id)
            .order_by(Event.id.desc()).limit(50))
        view = CoachView(
            **_row(row, periods.rules(db), clock.today()).model_dump(),
            slug=row.slug, note=row.account.note, url=f"https://{_host(row)}",
            since=format_jalali(clock.local_date(row.created_at)), athletes=None,
            bots=_bots(row), domain=_domain(row), payments=[_payment(p) for p in payments],
            events=[
                EventView(date=format_jalali(clock.local_date(e.created_at)), actor=e.actor,
                          text=e.text)
                for e in events
            ],
        )
    if view.state != WorkspaceState.BUILDING:
        view.athletes = coaches.usage(coach_id)
    return view


@owner.put("/coaches/{coach_id}", response_model=Done, operation_id="platform_coach_edit")
def edit_coach(coach_id: int, body: CoachBody, by: str = Depends(_name)) -> Done:
    coaches.edit(coach_id, body.name, body.slug, body.phone, body.note, by)
    return Done()


@owner.post(
    "/coaches/{coach_id}/build", response_model=Done, operation_id="platform_coach_build"
)
def build_coach(coach_id: int) -> Done:
    with platform_scope() as db:
        coaches.get(db, coach_id)
    try:
        provision.build(coach_id)
    except Exception:  # logged there, with what went wrong
        raise HTTPException(status_code=503, detail=T.BUILD_FAILED) from None
    return Done()


@owner.post(
    "/coaches/{coach_id}/invite", response_model=Link, operation_id="platform_coach_invite"
)
def invite_coach(coach_id: int, by: str = Depends(_name)) -> Link:
    return Link(url=coaches.invite(coach_id, by))


@owner.post(
    "/coaches/{coach_id}/suspend", response_model=Done, operation_id="platform_coach_suspend"
)
def suspend_coach(coach_id: int, body: Reason, by: str = Depends(_name)) -> Done:
    coaches.suspend(coach_id, body.reason, by)
    return Done()


@owner.post(
    "/coaches/{coach_id}/resume", response_model=Done, operation_id="platform_coach_resume"
)
def resume_coach(coach_id: int, by: str = Depends(_name)) -> Done:
    coaches.resume(coach_id, by)
    return Done()


@owner.post("/coaches/{coach_id}/gift", response_model=Done, operation_id="platform_coach_gift")
def gift(coach_id: int, body: Gift, by: str = Depends(_name)) -> Done:
    coaches.give(coach_id, body.days, body.reason, by)
    return Done()


@owner.post(
    "/coaches/{coach_id}/payments", response_model=Done, operation_id="platform_payment_record"
)
def record_payment(coach_id: int, body: ManualPayment, by: str = Depends(_name)) -> Done:
    billing.record(coach_id, body.plan_id, body.amount, body.reference, by)
    return Done()


@owner.post(
    "/coaches/{coach_id}/domain", response_model=Done, operation_id="platform_domain_confirm"
)
def confirm_domain(coach_id: int, by: str = Depends(_name)) -> Done:
    channels.confirm_domain(coach_id, by)
    return Done()


@owner.delete(
    "/coaches/{coach_id}/domain", response_model=Done, operation_id="platform_domain_remove"
)
def drop_domain(coach_id: int, by: str = Depends(_name)) -> Done:
    channels.remove_domain(coach_id, by)
    return Done()


@owner.get("/plans", response_model=list[PlanView], operation_id="platform_plans")
def list_plans() -> list[PlanView]:
    with platform_scope() as db:
        return [_plan(p) for p in billing.plans(db)]


def _save_plan(plan_id: int | None, body: PlanBody) -> PlanView:
    with platform_scope() as db:
        return _plan(billing.save_plan(db, plan_id, **body.model_dump()))


@owner.post("/plans", response_model=PlanView, status_code=201, operation_id="platform_plan_add")
def add_plan(body: PlanBody) -> PlanView:
    return _save_plan(None, body)


@owner.put("/plans/{plan_id}", response_model=PlanView, operation_id="platform_plan_edit")
def edit_plan(plan_id: int, body: PlanBody) -> PlanView:
    return _save_plan(plan_id, body)


@owner.post(
    "/payments/{payment_id}/approve", response_model=Done, operation_id="platform_payment_approve"
)
def approve(payment_id: int, by: str = Depends(_name)) -> Done:
    billing.approve(payment_id, by)
    return Done()


@owner.post(
    "/payments/{payment_id}/reject", response_model=Done, operation_id="platform_payment_reject"
)
def reject(payment_id: int, body: Reason, by: str = Depends(_name)) -> Done:
    billing.reject(payment_id, body.reason, by)
    return Done()


@owner.get("/payments/{payment_id}/receipt", operation_id="platform_payment_receipt")
def receipt(payment_id: int) -> Response:
    with platform_scope() as db:
        path = billing.receipt_path(db, payment_id)
    return FileResponse(
        path, media_type="image/webp", headers={"Cache-Control": "private, no-store"}
    )


@owner.get("/settings", response_model=Settings, operation_id="platform_settings")
def read_settings() -> Settings:
    with platform_scope() as db:
        return Settings(**billing.settings(db))


@owner.put("/settings", response_model=Settings, operation_id="platform_settings_save")
def save_settings(body: Settings) -> Settings:
    with platform_scope() as db:
        billing.save_settings(db, body.model_dump())
        db.flush()
        saved = Settings(**billing.settings(db))
    registry.forget()
    return saved


class GatewayView(BaseModel):
    provider: str
    code_end: str  # the last letters of the saved code; the code itself never comes back
    on: bool
    has_address: bool


class GatewayBody(BaseModel):
    provider: Literal["zarinpal", "zibal"]
    code: str = Field(default="", max_length=100)  # empty keeps the saved one


class Switch(BaseModel):
    on: bool


@owner.get("/gateway", response_model=GatewayView, operation_id="platform_gateway")
def read_gateway() -> GatewayView:
    with platform_scope() as db:
        return GatewayView(**online.view(db))


@owner.put("/gateway", response_model=GatewayView, operation_id="platform_gateway_connect")
def connect_gateway(body: GatewayBody) -> GatewayView:
    online.connect(body.provider, body.code)
    return read_gateway()


@owner.put("/gateway/on", response_model=GatewayView, operation_id="platform_gateway_switch")
def switch_gateway(body: Switch) -> GatewayView:
    online.switch(body.on)
    return read_gateway()


@owner.delete("/gateway", response_model=GatewayView, operation_id="platform_gateway_disconnect")
def disconnect_gateway() -> GatewayView:
    online.disconnect()
    return read_gateway()


# --- the owner: who it is sold to, and what it earns ---


class Choice(BaseModel):
    id: str
    label: str


class LeadNoteView(BaseModel):
    date: str
    actor: str
    text: str


class LeadView(BaseModel):
    id: int
    coach_id: int | None  # their panel
    name: str
    phone: str | None
    business: str | None
    city: str | None
    kind: str | None
    size: str | None
    source: str
    wants: str | None
    stage: str  # NEW | TALKING | LOST, or with a panel TRIAL | CUSTOMER | ENDED
    lost_reason: str | None
    follow_up_on: date | None
    follow_up: str | None  # the same day, to be read
    is_due: bool
    date: str
    paid: int
    notes: list[LeadNoteView]


class Leads(BaseModel):
    rows: list[LeadView]
    kinds: list[Choice]
    sizes: list[Choice]
    sources: list[Choice]


class AboutBody(BaseModel):
    business: str = Field(default="", max_length=300)
    city: str = Field(default="", max_length=200)
    kind: str | None = Field(default=None, max_length=20)
    size: str | None = Field(default=None, max_length=20)
    source: str = Field(default="OTHER", max_length=20)
    wants: str = Field(default="", max_length=4000)

    def about(self) -> leads.About:
        return leads.About(self.business, self.city, self.kind, self.size, self.source, self.wants)


class LeadBody(AboutBody):
    name: str = Field(max_length=200)
    phone: str | None = Field(default=None, max_length=30)
    stage: str = Field(default="NEW", max_length=20)
    lost_reason: str | None = Field(default=None, max_length=1000)
    follow_up_on: date | None = None


class LeadMade(BaseModel):
    id: int


class NoteBody(BaseModel):
    text: str = Field(max_length=4000)


class IncomeMonth(BaseModel):
    key: str
    label: str
    year: int
    income: int
    payments: int


class RenewalView(BaseModel):
    coach_id: int
    name: str
    phone: str | None
    ends: str
    days_left: int
    amount: int


class Income(BaseModel):
    months: list[IncomeMonth]
    total: int
    monthly: int
    paying: int
    expected: int
    tried: int
    converted: int
    before: int
    lost: int
    renewals: list[RenewalView]


class Waiting(BaseModel):
    """The numbers on the menu."""

    leads: int
    payments: int


def _choices(of: dict[str, str]) -> list[Choice]:
    return [Choice(id=key, label=label) for key, label in of.items()]


def _lead(row: Lead, today: date, paid: dict[int, int]) -> LeadView:
    who = row.account or row
    return LeadView(
        id=row.id, name=who.name, phone=who.phone, business=row.business, city=row.city,
        coach_id=row.account.workspaces[0].id if row.account else None,
        kind=row.kind, size=row.size, source=row.source, wants=row.wants,
        stage=leads.stage(row, today), lost_reason=row.lost_reason,
        follow_up_on=row.follow_up_on,
        follow_up=format_jalali(row.follow_up_on) if row.follow_up_on else None,
        is_due=row.follow_up_on is not None and row.follow_up_on <= today,
        date=format_jalali(clock.local_date(row.created_at)),
        paid=paid.get(row.account_id or 0, 0),
        notes=[
            LeadNoteView(date=format_jalali(clock.local_date(n.created_at)), actor=n.actor,
                         text=n.text)
            for n in row.notes
        ],
    )


@owner.get("/leads", response_model=Leads, operation_id="platform_leads")
def list_leads() -> Leads:
    with platform_scope() as db:
        paid: dict[int, int] = dict(db.execute(
            select(Payment.account_id, func.sum(Payment.amount))
            .where(Payment.state == PaymentState.APPROVED).group_by(Payment.account_id)
        ).all())
        rows = [_lead(row, clock.today(), paid) for row in leads.everyone(db)]
    return Leads(
        rows=rows, kinds=_choices(T.LEAD_KINDS), sizes=_choices(T.LEAD_SIZES),
        sources=_choices(T.LEAD_SOURCES),
    )


def _save_lead(lead_id: int | None, body: LeadBody) -> LeadMade:
    with platform_scope() as db:
        return LeadMade(id=leads.save(
            db, lead_id, body.name, body.phone, body.about(), body.stage, body.lost_reason,
            body.follow_up_on,
        ).id)


@owner.post("/leads", response_model=LeadMade, status_code=201, operation_id="platform_lead_add")
def add_lead(body: LeadBody) -> LeadMade:
    return _save_lead(None, body)


@owner.put("/leads/{lead_id}", response_model=LeadMade, operation_id="platform_lead_edit")
def edit_lead(lead_id: int, body: LeadBody) -> LeadMade:
    return _save_lead(lead_id, body)


@owner.post(
    "/leads/{lead_id}/notes", response_model=Done, status_code=201,
    operation_id="platform_lead_note",
)
def note_lead(lead_id: int, body: NoteBody, by: str = Depends(_name)) -> Done:
    with platform_scope() as db:
        leads.note(db, lead_id, body.text, by)
    return Done()


@owner.delete("/leads/{lead_id}", response_model=Done, operation_id="platform_lead_remove")
def remove_lead(lead_id: int) -> Done:
    with platform_scope() as db:
        leads.remove(db, lead_id)
    return Done()


@owner.get("/income", response_model=Income, operation_id="platform_income")
def read_income() -> Income:
    today = clock.today()
    with platform_scope() as db:
        seen = income.overview(db)
    return Income(
        months=[IncomeMonth.model_validate(m, from_attributes=True) for m in seen.months],
        total=seen.total, monthly=seen.monthly, paying=seen.paying, expected=seen.expected,
        tried=seen.tried, converted=seen.converted, before=seen.before, lost=seen.lost,
        renewals=[
            RenewalView(coach_id=r.workspace_id, name=r.name, phone=r.phone, amount=r.amount,
                        ends=format_jalali(r.ends_on), days_left=(r.ends_on - today).days)
            for r in seen.renewals
        ],
    )


@owner.get("/waiting", response_model=Waiting, operation_id="platform_waiting")
def read_waiting() -> Waiting:
    with platform_scope() as db:
        return Waiting(
            leads=leads.waiting(db, clock.today()),
            payments=db.scalar(select(func.count(Payment.id)).where(
                Payment.state == PaymentState.WAITING)),
        )


# --- a coach about their own panel ---


class MyPayment(BaseModel):
    id: int
    title: str
    amount: int
    state: str
    reason: str | None
    date: str


class Subscription(BaseModel):
    standing: Standing
    athletes: int
    read_only_on: str | None  # when nothing more can be changed, if it is not renewed
    plans: list[PlanView]
    sales_open: bool
    card_number: str
    card_name: str
    online: bool  # can be paid at the bank
    support: str
    payments: list[MyPayment]
    waiting: bool


@coach.get("/subscription", response_model=Subscription, operation_id="subscription")
def subscription(db: Session = Depends(get_db)) -> Subscription:
    today, athletes = clock.today(), capacity.used(db)
    with platform_scope() as books:
        row = coaches.get(books, tenancy.current().id)
        rules, ends = periods.rules(books), periods.last_day(row.account.periods)
        paid = list(books.scalars(
            select(Payment).where(Payment.account_id == row.account_id)
            .order_by(Payment.id.desc()).limit(30)))
        said, by_bank = billing.settings(books), online.is_on(books)
        return Subscription(
            standing=_standing(row, rules, today), athletes=athletes,
            read_only_on=format_jalali(periods.read_only_from(ends, rules)) if ends else None,
            plans=[_plan(p) for p in billing.plans(books, only_active=True)],
            sales_open=said["sales_open"] == "1" and (by_bank or bool(said["card_number"])),
            online=by_bank,
            card_number=said["card_number"], card_name=said["card_name"], support=said["support"],
            payments=[
                MyPayment(id=p.id, title=p.title, amount=p.amount, state=p.state.value,
                          reason=p.reason, date=format_jalali(clock.local_date(p.created_at)))
                for p in paid
            ],
            waiting=any(p.state == PaymentState.WAITING for p in paid),
        )


@coach.post(
    "/subscription/payments", response_model=Done, status_code=201, operation_id="subscription_pay"
)
def pay(plan_id: int = Form(), file: UploadFile = File()) -> Done:
    billing.send_receipt(plan_id, file.file.read(_MAX_RECEIPT + 1))
    return Done()


class OnlineBody(BaseModel):
    plan_id: int


@coach.post(
    "/subscription/online", response_model=Link, operation_id="subscription_pay_online"
)
def pay_online(body: OnlineBody) -> Link:
    return Link(url=online.begin(body.plan_id))


class Channels(BaseModel):
    bots: list[BotView]
    telegram_linked: bool  # this person's web account and their Telegram are one
    own_host: str  # the address every panel has
    domain: DomainView | None
    point_to: str  # what the coach's domain must lead to


@coach.get("/channels", response_model=Channels, operation_id="channels")
def read_channels(
    session: WebSession = Depends(require_admin), db: Session = Depends(get_db)
) -> Channels:
    with platform_scope() as books:
        row = coaches.get(books, tenancy.current().id)
        return Channels(
            bots=_bots(row), telegram_linked=web_link.has_telegram(db, session.person_id),
            own_host=registry.host_of(row.slug), domain=_domain(row),
            point_to=base_settings().platform_domain,
        )


class BotBody(BaseModel):
    token: str = Field(max_length=200)


class BotSet(BaseModel):
    username: str


@coach.put("/channels/bots/{platform}", response_model=BotSet, operation_id="channel_bot_set")
def set_bot(platform: Platform, body: BotBody, db: Session = Depends(get_db)) -> BotSet:
    return BotSet(username=channels.set_bot(platform, body.token, db))


@coach.delete("/channels/bots/{platform}", response_model=Done, operation_id="channel_bot_remove")
def remove_bot(platform: Platform) -> Done:
    channels.remove_bot(platform)
    return Done()


class DomainBody(BaseModel):
    host: str = Field(max_length=300)


class Checked(BaseModel):
    verified: bool


@coach.put("/channels/domain", response_model=Checked, operation_id="channel_domain_set")
def set_domain(body: DomainBody) -> Checked:
    """Kept, and looked up at once: it may lead here already."""
    channels.set_domain(body.host)
    return Checked(verified=channels.check_domain())


@coach.post("/channels/domain/check", response_model=Checked, operation_id="channel_domain_check")
def check_domain() -> Checked:
    return Checked(verified=channels.check_domain())


@coach.delete("/channels/domain", response_model=Done, operation_id="channel_domain_remove")
def remove_domain() -> Done:
    channels.remove_domain(tenancy.current().id)
    return Done()


# --- for everyone ---


class InviteCheck(BaseModel):
    token: str = Field(max_length=200)


class Invited(BaseModel):
    name: str


class Accept(InviteCheck):
    username: str = Field(max_length=64)
    password: str = Field(max_length=200)


def _limit(request: Request, tries: web_accounts.Window) -> None:
    client = request.client.host if request.client else "unknown"
    if tries.blocked(client):
        raise HTTPException(status_code=429, detail=web_accounts.THROTTLED)
    tries.hit(client)


def _slowly(request: Request) -> None:
    _limit(request, invite_tries)


def _own_address() -> None:
    """Only at the installation's own address, never in a coach's panel."""
    if not tenancy.is_multi() or not tenancy.current().is_main:
        raise HTTPException(status_code=404, detail=T.NOT_HERE)


def _invited_here() -> None:
    """A coach's panel, or the platform's own where that has no gym in it."""
    if not (tenancy.is_multi() and base_settings().platform_only):
        coach_panel()


@public.post(
    "/welcome/check", response_model=Invited, operation_id="welcome_check",
    dependencies=[Depends(_slowly), Depends(_invited_here)],
)
def check_invite(body: InviteCheck, db: Session = Depends(get_db)) -> Invited:
    if tenancy.current().is_main:
        return Invited(name=platform_owner.invited_name(db, body.token))
    return Invited(name=coaches.invited_name(body.token))


@public.post(
    "/welcome", response_model=Me, operation_id="welcome_accept",
    dependencies=[Depends(_slowly), Depends(_invited_here)],
)
def accept_invite(
    body: Accept, request: Request, response: Response, db: Session = Depends(get_db)
) -> Me:
    """The username and password of a coach or, in the platform's own panel, its owner; and the
    first session with them."""
    way = platform_owner if tenancy.current().is_main else coaches
    try:
        person = way.accept(db, body.token, body.username, body.password)
    except AuthError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return _open_session(db, person, None, request, response)


@public.api_route(
    "/subscription-pay/{token}/return", methods=["GET", "POST"], include_in_schema=False,
    dependencies=[Depends(_own_address)],
)
def back_from_bank(token: str) -> RedirectResponse:
    """What the address says is not believed: the gateway is asked. Then on to the coach's own
    panel, which shows where the subscription stands."""
    row = online.by_token(token)
    state = online.settle(row.id, back=True)
    said = {OnlineState.PAID: "paid", OnlineState.FAILED: "failed"}.get(state, "waiting")
    panel = registry.get(row.workspace_id)
    base = panel.settings.app_base_url if panel else base_settings().app_base_url
    return RedirectResponse(
        f"{base}/subscription?payment={said}", status_code=303,
        headers={"Referrer-Policy": "no-referrer"},
    )


class Offer(BaseModel):
    """What a coach reads before making a panel."""

    open: bool
    trial_days: int
    domain: str
    needs_code: bool
    support: str
    plans: list[PlanView]
    kinds: list[Choice]
    sizes: list[Choice]
    sources: list[Choice]


class CodeBody(BaseModel):
    phone: str = Field(max_length=30)


class Order(CodeBody, AboutBody):
    name: str = Field(max_length=200)


class SignUp(Order):
    slug: str = Field(max_length=60)
    code: str = Field(default="", max_length=20)


class SignedUp(BaseModel):
    url: str | None  # where they pick a username; None when the panel needs the owner's hand


@public.get(
    "/start", response_model=Offer, operation_id="start_offer",
    dependencies=[Depends(_own_address)],
)
def offer() -> Offer:
    is_open = signup.is_open()
    with platform_scope() as db:
        said = billing.settings(db)
        plans = [_plan(p) for p in billing.plans(db, only_active=True)]
    return Offer(
        open=is_open, trial_days=int(said["trial_days"]), support=said["support"], plans=plans,
        domain=base_settings().platform_domain, needs_code=is_open and signup.needs_code(),
        kinds=_choices(T.LEAD_KINDS), sizes=_choices(T.LEAD_SIZES),
        sources=[c for c in _choices(T.LEAD_SOURCES) if c.id != "OWNER"],
    )


@public.post(
    "/start/code", response_model=Done, operation_id="start_code",
    dependencies=[Depends(_own_address)],
)
def send_code(body: CodeBody, request: Request) -> Done:
    _limit(request, signup_tries)
    signup.send_code(body.phone)
    return Done()


@public.post(
    "/start", response_model=SignedUp, status_code=201, operation_id="start",
    dependencies=[Depends(_own_address)],
)
def sign_up(body: SignUp, request: Request) -> SignedUp:
    _limit(request, signup_tries)
    return SignedUp(
        url=signup.register(body.name, body.slug, body.phone, body.code, body.about())
    )


@public.post(
    "/start/order", response_model=Done, status_code=201, operation_id="start_order",
    dependencies=[Depends(_own_address)],
)
def order_panel(body: Order, request: Request) -> Done:
    """Not a panel yet: a request the owner answers, also while signing up is closed."""
    _limit(request, signup_tries)
    signup.order(body.name, body.phone, body.about())
    return Done()


@public.get("/edge/host", operation_id="edge_host", include_in_schema=False)
def known_host(domain: str) -> Response:
    """Asked by the web server before it gets a certificate for a name (deploy/caddy)."""
    known = tenancy.is_multi() and registry.by_host(domain) is not None
    return Response(status_code=204 if known else 404)
