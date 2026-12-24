"""The panel's identity over HTTP: a public read (the login page needs it before anyone is
signed in) and an admin write (the coach sets the name, colour, words, contacts and logos)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.web_deps import require_admin
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.services import branding, pdf_sheet

public = APIRouter(prefix="/api/brand", tags=["brand"])
admin = APIRouter(
    prefix="/api/admin/brand", tags=["brand"], dependencies=[Depends(require_admin)]
)

# A logo URL carries the brand version, so a changed logo is a new URL; a day is plenty.
_CACHE = {"Cache-Control": "public, max-age=86400"}


class ContactView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    kind: str
    title: str
    label: str
    url: str


class ContactIn(BaseModel):
    kind: str = Field(max_length=20)
    title: str = Field(default="", max_length=30)
    value: str = Field(default="", max_length=300)


class BackView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    kind: str = Field(max_length=10)
    text: str = Field(default="", max_length=60)
    strength: int = 2


class BrandView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str
    title: str
    wide: bool
    icon: bool
    version: int
    accent: str
    login_title: str
    login_text: str
    hidden: list[str]
    contacts: list[ContactView]
    slogan: str
    back: BackView
    back_image: bool


class BrandIn(BaseModel):
    """What is left out stays as it is."""

    name: str | None = Field(default=None, max_length=200)
    title: str = Field(default="", max_length=200)
    accent: str | None = Field(default=None, max_length=7)
    login_title: str | None = Field(default=None, max_length=120)
    login_text: str = Field(default="", max_length=300)
    hidden: list[str] | None = Field(default=None, max_length=20)
    contacts: list[ContactIn] | None = Field(default=None, max_length=20)
    slogan: str | None = Field(default=None, max_length=80)
    back: BackView | None = None


def _view(db: Session) -> BrandView:
    return BrandView.model_validate(branding.get(db))


@public.get("", response_model=BrandView, operation_id="brand_get")
def get_brand(db: Session = Depends(get_db)) -> BrandView:
    return _view(db)


@public.get("/manifest.webmanifest", include_in_schema=False)
def manifest(db: Session = Depends(get_db)) -> JSONResponse:
    return JSONResponse(
        branding.manifest(db), media_type="application/manifest+json",
        headers={"Cache-Control": "no-cache"},
    )


@public.get("/logo/{kind}", include_in_schema=False)
def logo(kind: str) -> FileResponse:
    path = branding.logo_path(kind)
    if path is None:
        raise NotFoundError("لوگو تنظیم نشده")
    return FileResponse(path, media_type="image/png", headers=_CACHE)


@public.get("/icon/{size}", include_in_schema=False)
def icon(size: str) -> FileResponse:
    path = branding.logo_path("icon", size)
    if path is None:
        raise NotFoundError("آیکن تنظیم نشده")
    return FileResponse(path, media_type="image/png", headers=_CACHE)


@admin.put("", response_model=BrandView, operation_id="brand_save")
def save(body: BrandIn, db: Session = Depends(get_db)) -> BrandView:
    if body.name is not None:
        branding.set_texts(db, body.name, body.title)
    if body.accent is not None:
        branding.set_accent(db, body.accent)
    if body.login_title is not None:
        branding.set_login_words(db, body.login_title, body.login_text)
    if body.hidden is not None:
        branding.set_hidden(db, body.hidden)
    if body.contacts is not None:
        branding.set_contacts(db, [row.model_dump() for row in body.contacts])
    if body.slogan is not None:
        branding.set_slogan(db, body.slogan)
    if body.back is not None:
        branding.set_back(db, body.back.kind, body.back.text, body.back.strength)
    return _view(db)


@admin.get("/sample.pdf", include_in_schema=False)
def sample(db: Session = Depends(get_db)) -> Response:
    """An empty sheet as the PDFs are drawn now, to look at before sending a real one."""
    return Response(
        pdf_sheet.sample(branding.look(db)), media_type="application/pdf",
        headers={"Content-Disposition": "inline; filename=sample.pdf"},
    )


@admin.post("/logo/{kind}", response_model=BrandView, operation_id="brand_upload_logo")
async def upload_logo(
    kind: str, file: UploadFile = File(), db: Session = Depends(get_db)
) -> BrandView:
    # Read one byte past the limit so an oversize file is refused without being held whole.
    content = await file.read(branding.MAX_BYTES + 1)
    branding.save_logo(db, kind, content)
    return _view(db)


@admin.delete("/logo/{kind}", response_model=BrandView, operation_id="brand_remove_logo")
def remove_logo(kind: str, db: Session = Depends(get_db)) -> BrandView:
    branding.remove_logo(db, kind)
    return _view(db)
