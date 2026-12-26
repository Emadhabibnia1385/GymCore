"""The coach's products and order questions: one list for the panel and the website."""

from __future__ import annotations

import json

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.copy import site_texts as S
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models import DiscountCode, OrderQuestion, Product, ProgramPackage, QuestionKind

_CHOICES = (QuestionKind.CHOICE, QuestionKind.MULTI)
Row = type[Product] | type[OrderQuestion]


def _list(db: Session, model: Row, only_active: bool) -> list:
    query = select(model).order_by(model.sort_order, model.id)
    return list(db.scalars(query.where(model.active.is_(True)) if only_active else query))


def products(db: Session, only_active: bool = False) -> list[Product]:
    return _list(db, Product, only_active)


def questions(db: Session, only_active: bool = False) -> list[OrderQuestion]:
    return _list(db, OrderQuestion, only_active)


def options_of(row: OrderQuestion) -> list[str]:
    return json.loads(row.options)


def _get(db: Session, model: Row, row_id: int):
    row = db.get(model, row_id)
    if row is None:
        raise NotFoundError(S.ITEM_NOT_FOUND)
    return row


def _next(db: Session, model: Row) -> int:
    return (db.scalar(select(func.max(model.sort_order))) or 0) + 1


def for_sale(db: Session, product_id: int) -> Product:
    row = db.get(Product, product_id)
    if row is None or not row.active:
        raise NotFoundError(S.PRODUCT_GONE)
    return row


def get_product(db: Session, product_id: int) -> Product:
    """For sale or not."""
    return _get(db, Product, product_id)


def find_product(db: Session, title: str | None) -> Product | None:
    """The product a website names; the site shows our titles, so the title is the key."""
    if not title:
        return None
    return db.scalar(select(Product).where(Product.title == title).order_by(Product.id).limit(1))


def save_product(
    db: Session, product_id: int | None, title: str, price: int, description: str | None = None,
    package_id: int | None = None, active: bool = True, days: int | None = None,
) -> Product:
    title = title.strip()[:200]
    if not title:
        raise ValidationError(S.TITLE_REQUIRED)
    if price <= 0:
        raise ValidationError(S.PRICE_REQUIRED)
    if package_id is not None and db.get(ProgramPackage, package_id) is None:
        raise NotFoundError(S.ITEM_NOT_FOUND)
    same = find_product(db, title)
    if same is not None and same.id != product_id:
        raise ConflictError(S.TITLE_TAKEN)
    row = _get(db, Product, product_id) if product_id else Product(
        sort_order=_next(db, Product))
    row.title, row.price, row.active, row.package_id = title, price, active, package_id
    row.days = days
    row.description = (description or "").strip() or None
    db.add(row)
    db.commit()
    return row


def save_question(
    db: Session, question_id: int | None, label: str, kind: QuestionKind,
    options: list[str] | None = None, required: bool = False, active: bool = True,
) -> OrderQuestion:
    label = label.strip()[:300]
    if not label:
        raise ValidationError(S.TITLE_REQUIRED)
    clean = list(dict.fromkeys(o.strip()[:300] for o in options or [] if o.strip()))
    if kind in _CHOICES and len(clean) < 2:
        raise ValidationError(S.OPTIONS_REQUIRED)
    row = _get(db, OrderQuestion, question_id) if question_id else OrderQuestion(
        sort_order=_next(db, OrderQuestion))
    row.label, row.kind, row.required, row.active = label, kind, required, active
    row.options = json.dumps(clean if kind in _CHOICES else [], ensure_ascii=False)
    db.add(row)
    db.commit()
    return row


def delete(db: Session, model: Row, row_id: int) -> None:
    """Orders keep their own copy of the title, price and answers."""
    row = _get(db, model, row_id)
    if model is Product:  # its codes must not become codes for everything
        db.execute(
            update(DiscountCode).where(DiscountCode.product_id == row_id)
            .values(active=False, product_id=None)
        )
    db.delete(row)
    db.commit()


def move(db: Session, model: Row, row_id: int, direction: int) -> None:
    rows = _list(db, model, only_active=False)
    here = next((i for i, row in enumerate(rows) if row.id == row_id), None)
    if here is None:
        raise NotFoundError(S.ITEM_NOT_FOUND)
    there = here + direction
    if 0 <= there < len(rows):
        rows[here], rows[there] = rows[there], rows[here]
    for place, row in enumerate(rows):
        row.sort_order = place
    db.commit()


def add_missing(db: Session, new_products: list[dict], new_questions: list[dict]) -> int:
    """Copy a website's list in once. What the coach already has is never changed."""
    added = 0
    for item in new_products:
        if item["price"] > 0 and item["title"].strip() and not find_product(
            db, item["title"].strip()[:200]
        ):
            save_product(db, None, item["title"], item["price"])
            added += 1
    known = {row.label for row in questions(db)}
    for item in new_questions:
        label = item["label"].strip()[:300]
        if not label or label in known:
            continue
        kind = QuestionKind(item["kind"])
        if kind in _CHOICES and len({o.strip() for o in item["options"] if o.strip()}) < 2:
            continue
        save_question(db, None, label, kind, item["options"], item["required"])
        known.add(label)
        added += 1
    return added


def read_answers(db: Session, given: dict[int, str | list[str]]) -> list[dict]:
    """Check the student's answers against the live questions; returns label/value pairs."""
    result = []
    for row in questions(db, only_active=True):
        raw = given.get(row.id)
        values = [v.strip() for v in (raw if isinstance(raw, list) else [raw or ""]) if v.strip()]
        if row.required and not values:
            raise ValidationError(S.ANSWER_REQUIRED.format(label=row.label))
        if not values:
            continue
        if row.kind in _CHOICES and not set(values) <= set(options_of(row)):
            raise ValidationError(S.ANSWER_INVALID.format(label=row.label))
        multi = row.kind == QuestionKind.MULTI
        result.append({"label": row.label, "value": values if multi else values[0][:3000]})
    return result
