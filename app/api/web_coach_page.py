"""The coach's public page over HTTP: strangers read it, the coach fills it, and each athlete
decides about their own review and pictures."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import current_person, require_admin
from app.copy import page_texts as T
from app.core import clock
from app.core.exceptions import NotFoundError
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.models import PageReview, PageSample, Person, SampleStatus
from app.services import catalog, coach_page, pictures

public = APIRouter(prefix="/api/coach-page", tags=["coach-page"])
admin = APIRouter(
    prefix="/api/admin/coach-page", tags=["coach-page"], dependencies=[Depends(require_admin)]
)
student = APIRouter(prefix="/api/me/coach-page", tags=["coach-page"])

Side = Literal["before", "after"]
# Taken back means gone at once, so no copy is kept on the way.
_NO_COPY = {"Cache-Control": "private, no-store"}


class ProductView(BaseModel):
    id: int
    title: str
    price: int
    description: str | None


class ReviewView(BaseModel):
    name: str
    text: str


class SampleView(BaseModel):
    id: int
    name: str
    caption: str
    days: int
    weight_before: float | None
    weight_after: float | None
    photos: bool


class PageView(BaseModel):
    headline: str
    about: str
    points: list[str]
    picture: int
    products: list[ProductView]
    reviews: list[ReviewView]
    samples: list[SampleView]


class ReviewRow(ReviewView):
    id: int
    person_id: int
    person: str
    date: str
    shown: bool


class SampleRow(SampleView):
    person_id: int
    person: str
    approved: bool


class AdminView(BaseModel):
    on: bool
    link: str | None
    headline: str
    about: str
    points: list[str]
    picture: int
    products: int
    reviews: list[ReviewRow]
    samples: list[SampleRow]


class WordsIn(BaseModel):
    headline: str = Field(max_length=120)
    about: str = Field(max_length=2000)
    points: list[str] = Field(default_factory=list, max_length=8)


class SwitchIn(BaseModel):
    on: bool


class AskIn(BaseModel):
    before_id: int
    after_id: int
    caption: str = Field(max_length=300)
    slot: int | None = Field(default=None, description="which photo of both days; null: none")
    weights: bool = True


class AgreeIn(BaseModel):
    name: str = Field(max_length=80, description="how they want to be called in public")
    agree: bool


class ReviewIn(AgreeIn):
    text: str = Field(max_length=1000)


class MyPage(BaseModel):
    link: str | None  # while the page is on
    can_review: bool
    review: ReviewView | None
    review_shown: bool
    samples: list[SampleRow]


def _sample(row: PageSample) -> dict:
    return {
        "id": row.id, "name": row.name or T.ANONYMOUS, "caption": row.caption, "days": row.days,
        "weight_before": row.weight_before, "weight_after": row.weight_after,
        "photos": row.before_file is not None,
    }


def _sample_row(row: PageSample) -> SampleRow:
    return SampleRow(**_sample(row), person_id=row.person_id, person=row.person.name,
                     approved=row.status == SampleStatus.APPROVED)


def _review(row: PageReview) -> dict:
    return {"name": row.name, "text": row.text}


def _file(path) -> FileResponse:
    return FileResponse(path, media_type="image/webp", headers=_NO_COPY)


def _open(db: Session = Depends(get_db)) -> Session:
    if not coach_page.is_on(db):
        raise NotFoundError(T.CLOSED)
    return db


# --- strangers ---


@public.get(
    "", response_model=PageView, operation_id="coach_page", summary="صفحهٔ عمومی مربی"
)
def page(db: Session = Depends(_open)) -> PageView:
    """What anybody can read without signing in; 404 while the coach keeps it closed."""
    words = coach_page.words(db)
    return PageView(
        headline=words.headline, about=words.about, points=list(words.points),
        picture=words.picture,
        products=[
            ProductView(id=p.id, title=p.title, price=p.price, description=p.description)
            for p in catalog.products(db, only_active=True)
        ],
        reviews=[ReviewView(**_review(r)) for r in coach_page.reviews(db, only_shown=True)],
        samples=[SampleView(**_sample(s)) for s in coach_page.samples(db, only_approved=True)],
    )


@public.get("/picture", include_in_schema=False)
def picture(db: Session = Depends(_open)) -> FileResponse:
    return _coach_picture(db)


def _coach_picture(db: Session) -> FileResponse:
    path = coach_page.picture_path()
    if not coach_page.words(db).picture or not path.is_file():
        raise NotFoundError(T.NOT_FOUND)
    return _file(path)


@public.get("/samples/{sample_id}/{side}", include_in_schema=False)
def sample_picture(sample_id: int, side: Side, db: Session = Depends(_open)) -> FileResponse:
    return _file(coach_page.sample_picture(db, sample_id, side, public=True))


# --- the coach ---


@admin.get(
    "", response_model=AdminView, operation_id="coach_page_get", summary="تنظیم صفحهٔ عمومی"
)
def read(db: Session = Depends(get_db)) -> AdminView:
    """The page's words, and every review and before-and-after with whether it may be seen."""
    words = coach_page.words(db)
    return AdminView(
        on=coach_page.is_on(db), link=coach_page.link(), headline=words.headline,
        about=words.about, points=list(words.points), picture=words.picture,
        products=len(catalog.products(db, only_active=True)),
        reviews=[ReviewRow(
            **_review(r), id=r.id, person_id=r.person_id, person=r.person.name, shown=r.shown,
            date=format_jalali(clock.local_date(r.created_at)),
        ) for r in coach_page.reviews(db)],
        samples=[_sample_row(s) for s in coach_page.samples(db)],
    )


@admin.put(
    "", response_model=AdminView, operation_id="coach_page_save", summary="نوشتن صفحهٔ عمومی"
)
def save(body: WordsIn, db: Session = Depends(get_db)) -> AdminView:
    """Write only what the coach told you about themselves; strangers read it and pay for it."""
    coach_page.save_words(db, body.headline, body.about, body.points)
    return read(db)


@admin.put(
    "/on", response_model=AdminView, operation_id="coach_page_switch",
    summary="باز یا بسته کردن صفحهٔ عمومی",
)
def switch(body: SwitchIn, db: Session = Depends(get_db)) -> AdminView:
    """On: anybody on the internet can read the page. Ask the coach first."""
    coach_page.switch(db, body.on)
    return read(db)


@admin.get("/picture", include_in_schema=False)
def own_picture(db: Session = Depends(get_db)) -> FileResponse:
    return _coach_picture(db)


@admin.post("/picture", response_model=AdminView, include_in_schema=False)
async def set_picture(file: UploadFile = File(...), db: Session = Depends(get_db)) -> AdminView:
    coach_page.set_picture(db, await file.read(pictures.MAX_BYTES + 1))
    return read(db)


@admin.delete("/picture", response_model=AdminView, include_in_schema=False)
def remove_picture(db: Session = Depends(get_db)) -> AdminView:
    coach_page.set_picture(db, None)
    return read(db)


@admin.put(
    "/reviews/{review_id}", response_model=AdminView, operation_id="page_review_show",
    summary="نمایش یا پنهان کردن نظر",
)
def show_review(review_id: int, body: SwitchIn, db: Session = Depends(get_db)) -> AdminView:
    """A review is the athlete's own words: it can be shown or hidden, never edited."""
    coach_page.show_review(db, review_id, body.on)
    return read(db)


@admin.post(
    "/samples", response_model=AdminView, status_code=201, operation_id="page_sample_ask",
    summary="درخواست نمایش نتیجهٔ ورزشکار",
)
def ask(body: AskIn, db: Session = Depends(get_db)) -> AdminView:
    """Prepares a before-and-after from two measurements and asks the athlete, who alone can
    make it public. Refused under 18 or without a birth date."""
    coach_page.ask(db, body.before_id, body.after_id, body.caption, body.slot, body.weights)
    return read(db)


@admin.get("/samples/{sample_id}/{side}", include_in_schema=False)
def asked_picture(sample_id: int, side: Side, db: Session = Depends(get_db)) -> FileResponse:
    return _file(coach_page.sample_picture(db, sample_id, side))


@admin.delete(
    "/samples/{sample_id}", response_model=AdminView, operation_id="page_sample_delete",
    summary="حذف نتیجه از صفحهٔ عمومی",
)
def delete_sample(sample_id: int, db: Session = Depends(get_db)) -> AdminView:
    """Gone from the page with its copies of the photos; the athlete's own record stays."""
    coach_page.delete_sample(db, sample_id)
    return read(db)


# --- the athlete, about themselves only ---


@student.get("", response_model=MyPage, operation_id="me_coach_page", summary="من در صفحهٔ عمومی")
def mine(person: Person = Depends(current_person), db: Session = Depends(get_db)) -> MyPage:
    """The student's own review, and what the coach asks to show of them."""
    review = person.page_review
    return MyPage(
        link=coach_page.link() if coach_page.is_on(db) else None,
        can_review=coach_page.is_on(db) and coach_page.can_review(db, person),
        review=ReviewView(**_review(review)) if review else None,
        review_shown=bool(review and review.shown),
        samples=[_sample_row(row) for row in person.page_samples],
    )


@student.put(
    "/review", response_model=MyPage, operation_id="me_review_save", summary="نوشتن نظر"
)
def write_review(
    body: ReviewIn, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> MyPage:
    """The student's own words, for everybody to read once the coach shows them."""
    coach_page.write_review(db, person, body.name, body.text, body.agree)
    return mine(person, db)


@student.delete(
    "/review", response_model=MyPage, operation_id="me_review_delete", summary="حذف نظر"
)
def delete_review(
    person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> MyPage:
    """Gone from the page at once."""
    coach_page.delete_review(db, person)
    return mine(person, db)


@student.put(
    "/samples/{sample_id}", response_model=MyPage, operation_id="me_sample_approve",
    summary="اجازهٔ نمایش نتیجه",
)
def approve(
    sample_id: int, body: AgreeIn, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> MyPage:
    """Only the person themselves can agree to this."""
    coach_page.approve(db, person, sample_id, body.name, body.agree)
    return mine(person, db)


@student.delete(
    "/samples/{sample_id}", response_model=MyPage, operation_id="me_sample_withdraw",
    summary="رد یا پس گرفتن نتیجه",
)
def withdraw(
    sample_id: int, person: Person = Depends(current_person), db: Session = Depends(get_db)
) -> MyPage:
    """Says no, or takes an earlier yes back; the copies of the photos are deleted."""
    coach_page.delete_sample(db, sample_id, person.id)
    db.expire_all()
    return mine(person, db)


@student.get("/samples/{sample_id}/{side}", operation_id="me_sample_picture",
             summary="عکس نتیجهٔ من")
def my_picture(
    sample_id: int, side: Side, person: Person = Depends(current_person),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Exactly the picture strangers would see."""
    return _file(coach_page.sample_picture(db, sample_id, side, person_id=person.id))
