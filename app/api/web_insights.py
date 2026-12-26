"""The analysis of the coach's money and the price advice, built by services/finance_insights.py
and services/pricing.py. The assistant reads the same two answers as the pages do."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import require_admin
from app.copy import insight_texts as I
from app.db.session import get_db
from app.services import finance_insights as insights
from app.services import pricing as pricing_service

router = APIRouter(
    prefix="/api/admin/finance", tags=["finance"], dependencies=[Depends(require_admin)]
)


class RateView(BaseModel):
    renewed: int
    lost: int
    rate: float | None  # 0 to 1; None: too few courses have ended


class MonthView(BaseModel):
    label: str
    billed: int
    received: int
    expenses: int
    renewed: int
    lost: int
    pending: int


class AgeView(BaseModel):
    key: str
    label: str
    count: int
    amount: int


class ForecastView(BaseModel):
    courses: int
    full: int
    expected: int | None
    owed: int


class BaseView(BaseModel):
    """Monthly averages over the last full months."""

    months: int
    income: int
    expenses: int
    net: int
    payers: float
    per_student: int | None
    break_even: int | None


class ClassRate(RateView):
    title: str


class ActionView(BaseModel):
    key: str
    tone: str
    title: str
    body: str


class Insights(BaseModel):
    renewal: RateView
    renewal_days: int
    base: BaseView | None
    student_value: int | None
    top_share: float | None
    forecast: ForecastView
    months: list[MonthView]
    debts: list[AgeView]
    classes: list[ClassRate]
    actions: list[ActionView]


def _rate(row: insights.Rate) -> RateView:
    return RateView(renewed=row.renewed, lost=row.lost, rate=row.rate)


def _base(row: insights.Base | None) -> BaseView | None:
    if row is None:
        return None
    return BaseView(
        months=row.months, income=row.income, expenses=row.expenses, net=row.net,
        payers=round(row.payers, 1), per_student=row.per_student, break_even=row.break_even,
    )


@router.get(
    "/insights", response_model=Insights, operation_id="finance_insights",
    summary="تحلیل مالی: نرخ تمدید، ارزش هر ورزشکار، سن بدهی‌ها، پیش‌بینی ۳۰ روز و کارهای پیشنهادی",
)
def finance_insights(db: Session = Depends(get_db)) -> Insights:
    """Renewal rate, monthly averages, debts by age, the next 30 days and what to do next.
    A figure is null when there is too little data for it."""
    found = insights.book(db)
    recent = insights.recent_ended(found)
    overall = insights.rate(recent)
    averages = insights.base(db, found)
    ages = insights.debt_ages(db, found.today)
    raises = [a.title for a in pricing_service.advise(db, found, averages)
              if a.verdict == "RAISE"]
    titles = {row.course.class_type_id: row.course.class_type.title for row in recent}
    classes = [
        ClassRate(title=title, **_rate(insights.rate(
            row for row in recent if row.course.class_type_id == class_id
        )).model_dump())
        for class_id, title in titles.items()
    ]
    ahead = insights.forecast(db, found, overall)
    return Insights(
        renewal=_rate(overall), renewal_days=insights.RENEWAL_DAYS, base=_base(averages),
        student_value=insights.student_value(db),
        top_share=insights.top_share(db, found.today),
        forecast=ForecastView(
            courses=ahead.courses, full=ahead.full, expected=ahead.expected, owed=ahead.owed,
        ),
        months=[MonthView(
            label=m.label, billed=m.billed, received=m.received, expenses=m.expenses,
            renewed=m.ended.renewed, lost=m.ended.lost, pending=m.pending,
        ) for m in insights.months(db, found)],
        debts=[AgeView(key=a.key, label=I.DEBT_AGES[a.key], count=a.count, amount=a.amount)
               for a in ages],
        classes=sorted((c for c in classes if c.renewed + c.lost),
                       key=lambda c: -(c.renewed + c.lost)),
        actions=[ActionView(key=a.key, tone=a.tone, title=a.title, body=a.body)
                 for a in insights.actions(db, found, averages, overall, ages, raises)],
    )


# --- prices ---


class CheapView(BaseModel):
    course_id: int
    student: str
    price: int
    # For the form that sets this course's next price.
    tuition: int
    gym_fee: int


class AdviceView(BaseModel):
    class_type_id: int
    title: str
    term: bool
    size: int
    price: int
    active: int
    verdict: str
    verdict_label: str
    suggested: int | None
    percent: int
    renewal: RateView
    why: list[str]
    cheap: list[CheapView]


class GoalView(BaseModel):
    amount: int
    gap: int
    price_percent: int | None
    students: int | None


class Pricing(BaseModel):
    base: BaseView | None
    goal: int
    inflation: int
    plan: GoalView | None
    classes: list[AdviceView]


class PricingSettingsIn(BaseModel):
    goal: int | None = Field(default=None, ge=0, le=10**12)
    inflation: int | None = Field(default=None, ge=0, le=300)


class ApplyIn(BaseModel):
    class_type_id: int
    price: int = Field(gt=0, le=10**12, description="for the class's usual length, in Toman")


class Saved(BaseModel):
    ok: bool = True
    message: str


@router.get(
    "/pricing", response_model=Pricing, operation_id="finance_pricing",
    summary="پیشنهاد قیمت هر کلاس با دلیل‌هایش، و برنامهٔ رسیدن به درآمد هدف",
)
def pricing(db: Session = Depends(get_db)) -> Pricing:
    """For each class: today's usual price, whether to raise it, by how much and why.
    Rules over the coach's own data; it changes nothing."""
    found = insights.book(db)
    averages = insights.base(db, found)
    plan = pricing_service.goal(db, averages)
    return Pricing(
        base=_base(averages), goal=pricing_service.goal_of(db),
        inflation=pricing_service.inflation_of(db),
        plan=GoalView(amount=plan.amount, gap=plan.gap, price_percent=plan.price_percent,
                      students=plan.students) if plan else None,
        classes=[AdviceView(
            class_type_id=a.class_type_id, title=a.title, term=a.term, size=a.size,
            price=a.price, active=a.active, verdict=a.verdict,
            verdict_label=I.VERDICTS[a.verdict], suggested=a.suggested, percent=a.percent,
            renewal=_rate(a.ended), why=a.why,
            cheap=[CheapView(
                course_id=c.course.id, student=c.course.client.name, price=c.price,
                tuition=c.course.tuition or 0, gym_fee=c.course.gym_fee or 0,
            ) for c in a.cheap],
        ) for a in pricing_service.advise(db, found, averages)],
    )


@router.put(
    "/pricing/settings", response_model=Saved, operation_id="finance_pricing_settings",
    summary="ذخیرهٔ درآمد خالص هدف در ماه و درصد تورم سالانه",
)
def pricing_settings(body: PricingSettingsIn, db: Session = Depends(get_db)) -> Saved:
    """The monthly net goal in Toman and the yearly inflation in percent; 0 clears one."""
    pricing_service.save_settings(db, body.goal, body.inflation)
    return Saved(message=I.SAVED)


@router.post(
    "/pricing/apply", response_model=Saved, operation_id="finance_pricing_apply",
    summary="ثبت یک قیمت برای دورهٔ بعدِ همهٔ دوره‌های در جریان یک کلاس",
)
def pricing_apply(body: ApplyIn, db: Session = Depends(get_db)) -> Saved:
    """Sets the next period's price of the class's running courses that have none agreed yet.
    Running courses keep their own fees; students are not messaged now."""
    changed = pricing_service.apply(db, body.class_type_id, body.price)
    return Saved(message=I.APPLIED.format(n=changed) if changed else I.APPLIED_NONE)
