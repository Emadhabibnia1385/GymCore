"""Products and order questions: the coach edits them, a student orders from them, and the
coach's website reads the same list."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.api.web_site import Orders, my_orders, require_site
from app.db.session import get_db
from app.models import Gender, OrderQuestion, Person, Product, QuestionKind
from app.models.setting import KEY_ORDER_TEXT, KEY_ORDER_TITLE
from app.services import body as body_service
from app.services import catalog, pictures
from app.services import settings as settings_service
from app.services import site_registrations as site_service
from app.services.courses import MAX_TERM_DAYS

admin = APIRouter(prefix="/api/admin", tags=["catalog"], dependencies=[Depends(require_admin)])
student = APIRouter(prefix="/api/me", tags=["catalog"])
site = APIRouter(prefix="/api/site", tags=["site"], dependencies=[Depends(require_site)])

Option = Annotated[str, StringConstraints(max_length=300)]
Answer = Annotated[str, StringConstraints(max_length=3000)]
_MODELS = {"products": Product, "questions": OrderQuestion}


class ProductIn(BaseModel):
    title: str = Field(max_length=200)
    description: str | None = Field(default=None, max_length=3000)
    price: int = Field(gt=0, le=10_000_000_000)
    package_id: int | None = None
    days: int | None = Field(default=None, ge=1, le=MAX_TERM_DAYS)
    active: bool = True


class ProductView(ProductIn):
    id: int


class QuestionIn(BaseModel):
    label: str = Field(max_length=300)
    kind: QuestionKind
    options: list[Option] = Field(default=[], max_length=50)
    required: bool = False
    active: bool = True


class QuestionView(QuestionIn):
    id: int


class CatalogView(BaseModel):
    products: list[ProductView]
    questions: list[QuestionView]


class MoveIn(BaseModel):
    direction: Literal[-1, 1]


def _product(row: Product) -> ProductView:
    return ProductView(
        id=row.id, title=row.title, description=row.description, price=row.price,
        package_id=row.package_id, days=row.days, active=row.active,
    )


def _question(row: OrderQuestion) -> QuestionView:
    return QuestionView(
        id=row.id, label=row.label, kind=row.kind, options=catalog.options_of(row),
        required=row.required, active=row.active,
    )


# --- the coach ---


@admin.get("/catalog", response_model=CatalogView, operation_id="catalog")
def read(db: Session = Depends(get_db)) -> CatalogView:
    return CatalogView(
        products=[_product(row) for row in catalog.products(db)],
        questions=[_question(row) for row in catalog.questions(db)],
    )


@admin.post("/catalog/products", response_model=CatalogView, operation_id="product_add")
def add_product(body: ProductIn, db: Session = Depends(get_db)) -> CatalogView:
    catalog.save_product(db, None, **body.model_dump())
    return read(db)


@admin.put("/catalog/products/{row_id}", response_model=CatalogView, operation_id="product_save")
def save_product(row_id: int, body: ProductIn, db: Session = Depends(get_db)) -> CatalogView:
    catalog.save_product(db, row_id, **body.model_dump())
    return read(db)


@admin.post("/catalog/questions", response_model=CatalogView, operation_id="question_add")
def add_question(body: QuestionIn, db: Session = Depends(get_db)) -> CatalogView:
    catalog.save_question(db, None, **body.model_dump())
    return read(db)


@admin.put("/catalog/questions/{row_id}", response_model=CatalogView, operation_id="question_save")
def save_question(row_id: int, body: QuestionIn, db: Session = Depends(get_db)) -> CatalogView:
    catalog.save_question(db, row_id, **body.model_dump())
    return read(db)


@admin.delete("/catalog/{kind}/{row_id}", response_model=CatalogView, operation_id="catalog_delete")
def delete(
    kind: Literal["products", "questions"], row_id: int, db: Session = Depends(get_db)
) -> CatalogView:
    catalog.delete(db, _MODELS[kind], row_id)
    return read(db)


@admin.post(
    "/catalog/{kind}/{row_id}/move", response_model=CatalogView, operation_id="catalog_move"
)
def move(
    kind: Literal["products", "questions"], row_id: int, body: MoveIn,
    db: Session = Depends(get_db),
) -> CatalogView:
    catalog.move(db, _MODELS[kind], row_id, body.direction)
    return read(db)


# --- the student ---


class OfferView(BaseModel):
    id: int
    title: str
    description: str | None
    price: int


class AskView(BaseModel):
    id: int
    label: str
    kind: QuestionKind
    options: list[str]
    required: bool


class Known(BaseModel):
    gender: Gender | None = None
    birth_date: date | None = None
    height_cm: float | None = None
    job: str | None = None
    weight: float | None = None


class OrderForm(BaseModel):
    title: str  # the coach's fixed words beside the pictures
    text: str
    products: list[OfferView]
    questions: list[AskView]
    known: Known
    ask_phone: bool


class OrderIn(BaseModel):
    product_id: int
    phone: str | None = Field(default=None, max_length=40)
    gender: Gender
    birth_date: date
    height_cm: float = Field(ge=50, le=260)
    job: str | None = Field(default=None, max_length=150)
    weight: float = Field(ge=20, le=400)
    sizes: dict[
        Literal["chest", "waist", "abdomen", "hip", "thigh", "calf", "biceps", "wrist"],
        Annotated[float, Field(ge=5, le=300)] | None,
    ] = {}
    answers: dict[int, Answer | list[Option]] = {}
    coupon: str | None = Field(default=None, max_length=100)


class Ordered(BaseModel):
    id: int


@student.get("/order-form", response_model=OrderForm, operation_id="me_order_form")
def order_form(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> OrderForm:
    now = body_service.profile(db, person.id)
    weights = [m.weight for m in body_service.measurements(db, person.id) if m.weight]
    known = Known(weight=weights[-1] if weights else None)
    if now is not None:
        for key in ("gender", "birth_date", "height_cm", "job"):
            setattr(known, key, getattr(now, key))
    title, text = (
        settings_service.get_value(db, key).strip() or settings_service.default_value(key)
        for key in (KEY_ORDER_TITLE, KEY_ORDER_TEXT)
    )
    return OrderForm(
        title=title, text=text,
        products=[OfferView(id=p.id, title=p.title, description=p.description, price=p.price)
                  for p in catalog.products(db, only_active=True)],
        questions=[AskView(id=q.id, label=q.label, kind=q.kind, required=q.required,
                           options=catalog.options_of(q))
                   for q in catalog.questions(db, only_active=True)],
        known=known, ask_phone=person.phone is None,
    )


@student.post("/orders", response_model=Ordered, status_code=201, operation_id="me_order")
def order(
    body: OrderIn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Ordered:
    data = body.model_dump(mode="json")
    row = site_service.order(
        db, person, body.product_id, phone=body.phone, coupon=body.coupon, answers=body.answers,
        facts={k: data[k] for k in ("gender", "birth_date", "height_cm", "job")},
        sizes={**data["sizes"], "weight": body.weight},
    )
    return Ordered(id=row.id)


@student.post("/orders/{order_id}/cancel", response_model=Orders, operation_id="me_order_cancel")
def cancel(
    order_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> Orders:
    site_service.cancel(db, order_id, person.id)
    return my_orders(person, db)


@student.post("/orders/{order_id}/photos/{slot}", operation_id="me_order_photo", status_code=204)
def photo(
    order_id: int, slot: int, file: UploadFile = File(),
    person: Person = Depends(current_person), db: Session = Depends(get_db),
) -> None:
    content = file.file.read(pictures.MAX_BYTES + 1)
    site_service.add_photo(db, order_id, person.id, slot, content)


# --- the website: the same list ---


class SiteProduct(BaseModel):
    title: str = Field(max_length=300)
    price: int = Field(ge=0, le=10_000_000_000)


class SiteQuestion(BaseModel):
    label: str = Field(max_length=300)
    kind: QuestionKind
    options: list[Option] = Field(default=[], max_length=50)
    required: bool = False


class SiteCatalog(BaseModel):
    products: list[SiteProduct] = Field(default=[], max_length=100)
    questions: list[SiteQuestion] = Field(default=[], max_length=100)


class Added(BaseModel):
    added: int


@site.get("/catalog", response_model=list[OfferView], operation_id="site_catalog")
def site_catalog(db: Session = Depends(get_db)) -> list[OfferView]:
    return [OfferView(id=p.id, title=p.title, description=p.description, price=p.price)
            for p in catalog.products(db, only_active=True)]


@site.post("/catalog", response_model=Added, operation_id="site_catalog_import")
def site_catalog_import(body: SiteCatalog, db: Session = Depends(get_db)) -> Added:
    data = body.model_dump()
    return Added(added=catalog.add_missing(db, data["products"], data["questions"]))

