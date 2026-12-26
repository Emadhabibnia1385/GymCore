"""The health questionnaire and contracts on the web."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, pdf_response, require_admin
from app.copy import onboarding_texts as T
from app.core import clock
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import Contract, ContractStatus, HealthForm, Person
from app.services import branding, contract_pdf
from app.services import onboarding as service

admin = APIRouter(prefix="/api/admin", tags=["onboarding"], dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me", tags=["onboarding"])

_Long = Field(default=None, max_length=2000)


class Question(BaseModel):
    code: str
    text: str


class HealthView(BaseModel):
    id: int
    date: str | None  # NULL: asked for, not answered yet
    old: bool
    yes: list[Question]
    details: str | None
    injuries: str | None
    medicines: str | None
    emergency_name: str | None
    emergency_phone: str | None
    review: str | None


class MyHealth(BaseModel):
    questions: list[Question]
    waiting: bool
    latest: HealthView | None


class HealthIn(BaseModel):
    yes: list[str] = Field(max_length=20)
    details: str | None = _Long
    injuries: str | None = _Long
    medicines: str | None = _Long
    emergency_name: str | None = Field(default=None, max_length=80)
    emergency_phone: str | None = Field(default=None, max_length=30)


class ReviewIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class Waiting(BaseModel):
    person_id: int
    student: str
    title: str


class Board(BaseModel):
    to_review: list[Waiting]
    unanswered: list[Waiting]


class TemplateIn(BaseModel):
    title: str = Field(max_length=200)
    body: str = Field(max_length=service.MAX_BODY)


class TemplateView(TemplateIn):
    id: int


class Templates(BaseModel):
    rows: list[TemplateView]
    sample: TemplateIn
    marks: str


class ContractRow(BaseModel):
    id: int
    title: str
    status: ContractStatus
    date: str
    signed: str | None


class ContractView(ContractRow):
    body: str
    seal: str | None


class SendIn(BaseModel):
    template_id: int


class SignIn(BaseModel):
    name: str = Field(max_length=150)
    agree: bool


class Done(BaseModel):
    ok: bool = True
    message: str


_QUESTIONS = [Question(code=code, text=text) for code, text in T.QUESTIONS.items()]


def _day(moment: datetime) -> str:
    return format_jalali(clock.local_date(moment))


def _health(row: HealthForm) -> HealthView:
    said = set(row.yes.split())
    return HealthView(
        id=row.id, date=_day(row.answered_at) if row.answered_at else None,
        old=service.is_old(row), yes=[q for q in _QUESTIONS if q.code in said],
        **{key: getattr(row, key) for key in (
            "details", "injuries", "medicines", "emergency_name", "emergency_phone", "review")},
    )


def _contract(row: Contract) -> dict:
    return {
        "id": row.id, "title": row.title, "status": row.status,
        "date": _day(row.created_at),
        "signed": contract_pdf.signed_line(row) if row.signed_at else None,
    }


def _whole(row: Contract) -> ContractView:
    return ContractView(**_contract(row), body=row.body, seal=row.seal)


def _pdf(db: Session, row: Contract) -> Response:
    return pdf_response(contract_pdf.render(row, branding.look(db)), f"{row.title}.pdf")


# --- the athlete ---


@student.get("/health", response_model=MyHealth, operation_id="me_health")
def my_health(person: Person = Depends(current_person), db: Session = Depends(get_db)) -> MyHealth:
    forms = service.forms_of(db, person.id)
    latest = next((f for f in forms if f.answered_at), None)
    return MyHealth(
        questions=_QUESTIONS, waiting=any(f.answered_at is None for f in forms),
        latest=_health(latest) if latest else None,
    )


@student.post("/health", response_model=MyHealth, operation_id="me_health_answer")
def answer(
    body: HealthIn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> MyHealth:
    service.answer_health(db, person, **body.model_dump())
    return my_health(person, db)


@student.get("/contracts", response_model=list[ContractRow], operation_id="me_contracts")
def my_contracts(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> list[ContractRow]:
    return [ContractRow(**_contract(c)) for c in service.contracts_of(db, person.id)
            if c.status != ContractStatus.CANCELLED]


@student.get("/contracts/{contract_id}", response_model=ContractView, operation_id="me_contract")
def my_contract(
    contract_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> ContractView:
    return _whole(service.contract(db, contract_id, person.id))


@student.get("/contracts/{contract_id}/pdf", operation_id="me_contract_pdf")
def my_contract_file(
    contract_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Response:
    return _pdf(db, service.contract(db, contract_id, person.id))


@student.post(
    "/contracts/{contract_id}/sign", response_model=ContractView, operation_id="me_contract_sign"
)
def sign(
    contract_id: int, body: SignIn, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> ContractView:
    return _whole(service.sign(db, contract_id, person, body.name, body.agree))


# --- the coach ---


@admin.get("/health", response_model=Board, operation_id="health_board")
def board(db: Session = Depends(get_db)) -> Board:
    def row(form: HealthForm, title: str) -> Waiting:
        return Waiting(person_id=form.person_id, student=form.person.name, title=title)

    return Board(
        to_review=[row(f, "، ".join(q.text for q in _health(f).yes))
                   for f in service.to_review(db)],
        unanswered=[row(f, _day(f.created_at)) for f in service.still_waiting(db)],
    )


@admin.get(
    "/health/students/{person_id}", response_model=list[HealthView], operation_id="student_health"
)
def of_student(person_id: int, db: Session = Depends(get_db)) -> list[HealthView]:
    return [_health(f) for f in service.forms_of(db, person_id)]


@admin.post("/health/students/{person_id}", response_model=Done, operation_id="health_ask")
def ask(person_id: int, db: Session = Depends(get_db)) -> Done:
    service.ask_health(db, person_id)
    return Done(message=T.REQUESTED)


@admin.post("/health/{form_id}/review", response_model=Done, operation_id="health_review")
def review(form_id: int, body: ReviewIn, db: Session = Depends(get_db)) -> Done:
    service.review(db, form_id, body.text)
    return Done(message=T.SAVED_REVIEW)


@admin.get("/contract-templates", response_model=Templates, operation_id="contract_templates",
           summary="متن‌های قرارداد")
def templates(db: Session = Depends(get_db)) -> Templates:
    """The coach's contract texts, and a sample to start from that he must read and change."""
    return Templates(
        rows=[TemplateView(id=t.id, title=t.title, body=t.body) for t in service.templates(db)],
        sample=TemplateIn(title=T.SAMPLE_TITLE, body=T.SAMPLE_BODY), marks=T.MARKS,
    )


@admin.post("/contract-templates", response_model=Templates,
            operation_id="contract_template_create", summary="ساخت متن قرارداد")
def create_template(body: TemplateIn, db: Session = Depends(get_db)) -> Templates:
    """{نام}, {تاریخ} and {مربی} in the text are filled in when it is sent."""
    service.save_template(db, body.title, body.body)
    return templates(db)


@admin.put("/contract-templates/{template_id}", response_model=Templates,
           operation_id="contract_template_edit", summary="ویرایش متن قرارداد")
def edit_template(template_id: int, body: TemplateIn, db: Session = Depends(get_db)) -> Templates:
    """Contracts already sent keep the words they were sent with."""
    service.save_template(db, body.title, body.body, template_id)
    return templates(db)


@admin.delete("/contract-templates/{template_id}", response_model=Done,
              operation_id="contract_template_delete", summary="برداشتن متن قرارداد")
def delete_template(template_id: int, db: Session = Depends(get_db)) -> Done:
    """Contracts already sent stay."""
    service.remove_template(db, template_id)
    return Done(message=T.TEMPLATE_DELETED)


@admin.get("/contracts", response_model=list[Waiting], operation_id="contracts_unsigned",
           summary="قراردادهای منتظر امضا")
def unsigned(db: Session = Depends(get_db)) -> list[Waiting]:
    """Contracts sent and not signed yet, the oldest first."""
    return [Waiting(person_id=c.person_id, student=c.person.name, title=c.title)
            for c in service.unsigned(db)]


@admin.get("/students/{person_id}/contracts", response_model=list[ContractRow],
           operation_id="student_contracts", summary="قراردادهای یک ورزشکار")
def contracts_of(person_id: int, db: Session = Depends(get_db)) -> list[ContractRow]:
    """Newest first, with who signed and when."""
    return [ContractRow(**_contract(c)) for c in service.contracts_of(db, person_id)]


@admin.post("/students/{person_id}/contracts", response_model=ContractView,
            operation_id="contract_send", summary="فرستادن قرارداد برای امضا")
def send(person_id: int, body: SendIn, db: Session = Depends(get_db)) -> ContractView:
    """Fill a text in for one athlete and tell them to read and sign it in the panel."""
    return _whole(service.send_contract(db, body.template_id, person_id))


@admin.get("/contracts/{contract_id}/pdf", operation_id="contract_pdf")
def contract_file(contract_id: int, db: Session = Depends(get_db)) -> Response:
    return _pdf(db, service.contract(db, contract_id))


@admin.post("/contracts/{contract_id}/cancel", response_model=Done, operation_id="contract_cancel",
            summary="لغو قرارداد امضانشده")
def cancel(contract_id: int, db: Session = Depends(get_db)) -> Done:
    """Take back a contract that is not signed yet; a signed one stays."""
    service.cancel_contract(db, contract_id)
    return Done(message=T.CANCELLED)
