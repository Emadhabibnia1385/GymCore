"""Advertising slides over HTTP. They are adverts, so reading the active ones needs no sign-in."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.web_deps import require_admin
from app.copy import banner_texts as B
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models import Banner, BannerPlace
from app.services import banners, pictures

public = APIRouter(prefix="/api/banners", tags=["banners"])
admin = APIRouter(
    prefix="/api/admin/banners", tags=["banners"], dependencies=[Depends(require_admin)]
)


class Slide(BaseModel):
    id: int
    title: str
    text: str | None
    button: str | None
    link: str | None
    image: int  # the picture's version; 0 is none


class BannerIn(BaseModel):
    place: BannerPlace
    title: str = Field(max_length=80)
    text: str | None = Field(default=None, max_length=200)
    button: str | None = Field(default=None, max_length=30)
    link: str | None = Field(default=None, max_length=500)
    active: bool = True


class BannerRow(Slide):
    place: BannerPlace
    active: bool


class MoveIn(BaseModel):
    direction: Literal[-1, 1]


def _slide(row: Banner) -> dict:
    return {
        "id": row.id, "title": row.title, "text": row.text, "button": row.button,
        "link": row.link, "image": row.image_version,
    }


def _row(row: Banner) -> BannerRow:
    return BannerRow(**_slide(row), place=row.place, active=row.active)


def _picture(row: Banner, cache: str) -> FileResponse:
    path = banners.path_of(row.id)
    if not row.image_version or not path.is_file():
        raise NotFoundError(B.NOT_FOUND)
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": cache})


@public.get("", response_model=list[Slide], operation_id="banners_shown")
def shown(place: BannerPlace, db: Session = Depends(get_db)) -> list[Slide]:
    return [Slide(**_slide(row)) for row in banners.shown(db, place)]


@public.get("/{banner_id}/image", include_in_schema=False)
def image(banner_id: int, db: Session = Depends(get_db)) -> FileResponse:
    row = banners.get(db, banner_id)
    if not row.active:
        raise NotFoundError(B.NOT_FOUND)
    return _picture(row, "public, max-age=86400")


@admin.get("", response_model=list[BannerRow], operation_id="banners")
def rows(db: Session = Depends(get_db)) -> list[BannerRow]:
    return [_row(row) for row in banners.list_all(db)]


@admin.get("/{banner_id}/image", include_in_schema=False)
def any_image(banner_id: int, db: Session = Depends(get_db)) -> FileResponse:
    return _picture(banners.get(db, banner_id), "private, max-age=86400")


@admin.post("", response_model=BannerRow, status_code=201, operation_id="banner_add")
def add(body: BannerIn, db: Session = Depends(get_db)) -> BannerRow:
    return _row(banners.save(db, None, **body.model_dump()))


@admin.put("/{banner_id}", response_model=BannerRow, operation_id="banner_save")
def save(banner_id: int, body: BannerIn, db: Session = Depends(get_db)) -> BannerRow:
    return _row(banners.save(db, banner_id, **body.model_dump()))


@admin.post("/{banner_id}/image", response_model=BannerRow, operation_id="banner_image")
async def set_image(
    banner_id: int, file: UploadFile = File(), db: Session = Depends(get_db)
) -> BannerRow:
    return _row(banners.set_image(db, banner_id, await file.read(pictures.MAX_BYTES + 1)))


@admin.post("/{banner_id}/move", response_model=list[BannerRow], operation_id="banner_move")
def move(banner_id: int, body: MoveIn, db: Session = Depends(get_db)) -> list[BannerRow]:
    banners.move(db, banner_id, body.direction)
    return rows(db)


@admin.delete("/{banner_id}", response_model=list[BannerRow], operation_id="banner_delete")
def delete(banner_id: int, db: Session = Depends(get_db)) -> list[BannerRow]:
    banners.delete(db, banner_id)
    return rows(db)
