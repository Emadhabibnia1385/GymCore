"""The selling side of the README's demo gym: public page, gateway, SMS and templates.
Everything is invented, no code or key is real, and nothing is sent."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import secret_box
from app.core.config import get_settings
from app.models import BodyMeasurement, PageReview, PageSample, Person, Role, SampleStatus
from app.models.setting import (
    KEY_GATEWAY,
    KEY_GATEWAY_CODE,
    KEY_GATEWAY_ON,
)
from app.services import coach_page, program_templates, sequences
from app.services import settings as settings_service


def fill(db: Session) -> None:
    students = list(db.scalars(select(Person).where(Person.role == Role.CLIENT).limit(2)))
    for key, value in (
        (KEY_GATEWAY, "zarinpal"), (KEY_GATEWAY_ON, "1"),
        (KEY_GATEWAY_CODE, secret_box.seal("00000000-0000-0000-0000-000000000000", "gateway")),
    ):
        settings_service.set_value(db, key, value)
    program_templates.add_samples(db)
    get_settings().app_base_url = "https://gym.example.com"  # links in messages need one
    sequences.switch(db, "WELCOME", True)
    coach_page.save_words(
        db, "بدنسازی آنلاین برای کسی که وقت کم دارد",
        "ده سال است با آدم‌های پرمشغله کار می‌کنم. برنامه‌ات را از روی وضعیت خودت می‌نویسم و "
        "هر هفته با هم مرورش می‌کنیم.",
        ["برنامهٔ تمرین و غذا مخصوص خودت", "پاسخ به سؤال‌ها تا ۲۴ ساعت", "گزارش پیشرفت هر ماه"],
    )
    coach_page.switch(db, True)
    for person, name, text in zip(students, ("نگین", "م. ک."), (
        "برنامه دقیق بود و هر سؤالی داشتم همان روز جواب گرفتم.",
        "اولین بار بود که سه ماه پشت سر هم تمرین کردم.",
    ), strict=False):
        db.add(PageReview(person_id=person.id, name=name, text=text, shown=True))
    rows = list(db.scalars(
        select(BodyMeasurement).where(BodyMeasurement.weight.is_not(None))
        .order_by(BodyMeasurement.person_id, BodyMeasurement.measured_on)))
    of_one = [row for row in rows if row.person_id == rows[0].person_id] if rows else []
    if len(of_one) > 1:
        first, last = of_one[0], of_one[-1]
        db.add(PageSample(
            person_id=first.person_id, name="نگین", caption="سه جلسه تمرین در هفته و برنامهٔ غذایی",
            days=(last.measured_on - first.measured_on).days, weight_before=first.weight,
            weight_after=last.weight, status=SampleStatus.APPROVED,
        ))
    db.commit()
