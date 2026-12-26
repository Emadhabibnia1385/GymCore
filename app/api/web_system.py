"""The coach's look at the system itself: is it running, what is left to set up, a copy of it."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import __version__
from app.api.web_deps import require_admin
from app.core import clock
from app.core.jalali import format_jalali
from app.db.session import get_db
from app.services import export as export_service
from app.services import setup_guide
from app.services import system as system_service

router = APIRouter(prefix="/api/admin", tags=["system"], dependencies=[Depends(require_admin)])
_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class PartView(BaseModel):
    key: str
    title: str
    state: str  # ok | off | bad
    detail: str
    minutes_ago: int | None


class FailedView(BaseModel):
    id: int
    student: str | None
    date: str
    text: str


class SystemView(BaseModel):
    version: str
    problems: int
    parts: list[PartView]
    failed: list[FailedView]
    failed_total: int


class StepView(BaseModel):
    key: str
    title: str
    hint: str
    to: str
    done: bool


class SetupView(BaseModel):
    shown: bool
    steps: list[StepView]


class Done(BaseModel):
    ok: bool = True


def _minutes(at: datetime | None) -> int | None:
    return max(0, int((datetime.now(UTC) - at).total_seconds() // 60)) if at else None


@router.get(
    "/system", response_model=SystemView, operation_id="admin_system", summary="وضعیت سیستم"
)
def system(db: Session = Depends(get_db)) -> SystemView:
    """Whether the bots, the reminders and the backups work, and the messages that never arrived."""
    return SystemView(
        version=__version__,
        problems=system_service.count_problems(db),
        parts=[
            PartView(
                key=p.key, title=p.title, state=p.state, detail=p.detail, minutes_ago=_minutes(p.at)
            )
            for p in system_service.parts(db)
        ],
        failed=[
            FailedView(
                id=row.id, student=name, date=format_jalali(row.failed_at.date()), text=row.body
            )
            for row, name in system_service.failed(db)
        ],
        failed_total=system_service.count_failed(db),
    )


@router.get(
    "/setup", response_model=SetupView, operation_id="admin_setup", summary="قدم‌های راه‌اندازی"
)
def setup(db: Session = Depends(get_db)) -> SetupView:
    """What a new gym still has to do before its first student can use the panel."""
    steps = setup_guide.steps(db)
    return SetupView(
        shown=setup_guide.is_shown(db, steps), steps=[StepView(**vars(s)) for s in steps]
    )


@router.post(
    "/setup/hide", response_model=Done, operation_id="admin_setup_hide",
    summary="بستن راهنمای راه‌اندازی",
)
def hide_setup(db: Session = Depends(get_db)) -> Done:
    """Close the getting-started list for good."""
    setup_guide.hide(db)
    return Done()


@router.get("/export", operation_id="admin_export", summary="خروجی اکسل از همهٔ داده‌ها")
def export(db: Session = Depends(get_db)) -> Response:
    """Students, courses, attendance, payments, expenses, measurements and leads in one file."""
    name = f"gymcore-{format_jalali(clock.today()).replace('/', '-')}.xlsx"
    return Response(
        export_service.workbook(db), media_type=_XLSX,
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Cache-Control": "private, no-store",
        },
    )
