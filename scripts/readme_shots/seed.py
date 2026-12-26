"""A full demo gym (16 students, a year of payments, programs, packages, leads) for the README screenshots.

Usage: python scripts/readme_shots/seed.py <path/to/throwaway.db>   (never point it at a real database)
All names and numbers are invented."""

import itertools
import os
import random
import sys
from datetime import timedelta

os.environ.update(
    {
        "DATABASE_URL": f"sqlite:///{sys.argv[1]}",
        "TELEGRAM_OWNER_IDS": "111",
        "TELEGRAM_BOT_TOKEN": "",
    }
)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import app.models  # noqa
from app.core import clock
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import (
    AttendanceStatus as S,
    ExpenseCategory as E,
    LeadSource,
    PaymentKind,
    Platform,
    Role,
    StudentType,
)
from app.models.crm import LeadStatus
from app.services import (
    attendance,
    auth,
    bootstrap,
    classes,
    courses,
    crm,
    finance,
    identities,
    notifications,
    packages,
    payments,
    persons,
    plans,
    schedule,
)

notifications.enabled = False
Base.metadata.create_all(bind=engine)
db = SessionLocal()
bootstrap.seed_all(db)
today = clock.today()
random.seed(7)

cls = {t: classes.create(db, title=t) for t in ["فیتنس", "تی‌آر‌ایکس", "پیلاتس", "کراس‌فیت"]}
# name, class, weekdays, time, total, tuition, paid, held, absent_allowed idx, start_days_ago
people = [
    ("نگین حسینی", "فیتنس", "0,2,4", "18:00", 12, 2_400_000, 2_400_000, 7, 3, 24),
    ("مریم کریمی", "تی‌آر‌ایکس", "1,3,5", "19:30", 12, 2_700_000, 1_500_000, 5, 2, 18),
    ("سارا احمدی", "پیلاتس", "0,2", "17:00", 8, 1_800_000, 1_800_000, 6, None, 20),
    ("نگار رضایی", "فیتنس", "1,3,5", "18:00", 12, 2_400_000, 2_400_000, 10, None, 33),
    ("زهرا محمدی", "کراس‌فیت", "0,2,4", "19:30", 12, 3_000_000, 1_500_000, 4, 2, 15),
    ("الهام صادقی", "پیلاتس", "1,3", "17:00", 8, 1_800_000, 1_800_000, 3, None, 11),
    ("علی رستمی", "کراس‌فیت", "0,2,4", "20:30", 12, 3_000_000, 3_000_000, 8, 5, 26),
    ("رضا کاظمی", "تی‌آر‌ایکس", "1,3,5", "20:00", 12, 2_700_000, 2_700_000, 11, None, 35),
    ("پریسا نوری", "فیتنس", "0,2,4", "09:00", 12, 2_400_000, 2_400_000, 12, None, 40),  # finished
    ("بهار مرادی", "پیلاتس", "0,2", "10:00", 8, 1_800_000, 1_800_000, 8, None, 36),  # finished
    ("امیر توکلی", "کراس‌فیت", "0,2,4", "19:00", 12, 3_000_000, 2_000_000, 2, None, 7),
    ("لیلا فرهادی", "تی‌آر‌ایکس", "1,3,5", "18:30", 12, 2_700_000, 2_700_000, 6, 4, 17),
]
online = ["سحر قاسمی", "ندا اکبری", "کیان ملکی", "ترانه شریفی"]
pid = {}
for i, (name, cn, wd, tm, total, tuition, paid, held, abs_i, ago) in enumerate(people):
    p = persons.create(db, name=name, phone=f"0912{100 + i:03d}{4000 + i * 13:04d}")
    pid[name] = p.id
    days = wd
    times = ",".join(f"{d}@{tm}" for d in wd.split(","))
    c = courses.create(
        db,
        client_id=p.id,
        class_type_id=cls[cn].id,
        sessions_total=total,
        tuition=tuition,
        allowed_absence=2,
        start_date=today - timedelta(days=ago),
        weekdays=wd,
        class_times=times,
    )
    slots = [
        d
        for d in schedule.iter_scheduled(c.start_date, schedule.parse_weekdays(c.weekdays))
        if d <= today
    ]
    for k, d in enumerate(itertools.islice(slots, held)):
        st = (
            S.ABSENT_ALLOWED
            if k == abs_i
            else (S.ABSENT_UNAUTHORIZED if (i == 4 and k == 1) else S.PRESENT)
        )
        attendance.record(db, c.id, d, st, notify=False)
    if paid:
        half = paid // 2 if paid == tuition and i % 3 == 0 else paid
        payments.record(
            db,
            p.id,
            half,
            PaymentKind.TUITION,
            c.start_date,
            course_id=c.id,
            notify=False,
            method="کارت‌به‌کارت",
        )
        if half != paid:
            payments.record(
                db,
                p.id,
                paid - half,
                PaymentKind.TUITION,
                c.start_date + timedelta(days=10),
                course_id=c.id,
                notify=False,
                method="نقدی",
            )
    courses.finish_if_exhausted(db, c.id)

# online students (programs only)
dtype = plans.create_type(db, title="تغذیه")
ttype = plans.create_type(db, title="برنامه تمرینی")
for name in online:
    persons.create(
        db,
        name=name,
        phone=f"0935{random.randrange(1000000, 9999999)}",
        student_type=StudentType.ONLINE,
    )
    pid[name] = persons.get_by_phone(db, "0935" + "").id if False else None
db.commit()

# year of income / expenses — history belongs to past (inactive) students
from app.models import Person

alumni = []
for k, n in enumerate(
    ["آیدا شمس", "نسترن فتحی", "هانیه کیانی", "مهسا پاکزاد", "یلدا سعیدی", "رها منصوری"]
):
    a = persons.create(db, name=n, phone=f"0913{200 + k:03d}{5000 + k * 7:04d}")
    persons.set_active(db, a.id, False)
    alumni.append(a.id)
# periods that ended in the last half year: most went on to a next one, a few left and said why
from app.models import ExitReason
from app.services import exits, pricing

past = [("فیتنس", 12, 2_200_000), ("پیلاتس", 8, 1_650_000), ("کراس‌فیت", 12, 2_800_000)]
for k, person_id in enumerate(alumni + alumni[:3]):
    title, total, tuition = past[k % 3]
    for period in range(4 if k < 4 else 2):
        start = today - timedelta(days=170 - k * 3 - period * 32)
        c = courses.create(db, client_id=person_id, class_type_id=cls[title].id, sessions_total=total,
                           tuition=tuition, start_date=start, weekdays="0,2,4")
        for d in itertools.islice(schedule.iter_scheduled(start, [0, 2, 4]), total):
            attendance.record(db, c.id, d, S.PRESENT, notify=False)
        payments.record(db, person_id, tuition, PaymentKind.TUITION, start, course_id=c.id, notify=False)
        courses.finish_if_exhausted(db, c.id)
for person_id, why, note in [
    (alumni[0], ExitReason.TIME, "ساعت کلاس با کارم جور نشد"),
    (alumni[1], ExitReason.PRICE, None),
    (alumni[2], ExitReason.MOVED, None),
    (alumni[4], ExitReason.TIME, "عصرها دیگر نمی‌رسم"),
    (alumni[5], ExitReason.MOTIVATION, None),
]:
    last = max(c.id for c in courses.list_courses(db, client_id=person_id))
    exits.record_by_coach(db, last, why, note)
exits.answer(db, persons.get(db, 5), courses.active_course(db, 5).id, ExitReason.TIME,
             "شیفت کاری‌ام عوض شده")
pricing.save_settings(db, 25_000_000, None)

online_people = [p for p in db.query(Person).filter(Person.student_type == StudentType.ONLINE)]
for back in range(0, 340, 2):
    day = today - timedelta(days=back)
    grow = 1.0 + (340 - back) / 340 * 0.0
    lo, hi = (2_000_000, 4_200_000) if back < 31 else (1_200_000, 3_000_000)
    payments.record(
        db,
        alumni[(back // 2) % len(alumni)],
        random.randrange(lo, hi, 100_000),
        PaymentKind.TUITION,
        day,
        notify=False,
        method="کارت‌به‌کارت",
    )
for m in range(0, 12):
    day = today - timedelta(days=m * 30 + 1)
    finance.record_expense(db, 6_000_000, E.RENT, day, note="اجاره سالن")
    finance.record_expense(db, random.randrange(900_000, 1_800_000, 100_000), E.BILLS, day)
    if m % 2 == 1:
        finance.record_expense(
            db, random.randrange(1_500_000, 4_000_000, 100_000), E.EQUIPMENT, day
        )
    if m % 3 == 0:
        finance.record_expense(db, random.randrange(800_000, 2_000_000, 100_000), E.ADS, day)
finance.record_expense(db, 3_500_000, E.SALARY, today - timedelta(days=5), note="دستیار مربی")

# programs
yaz = [persons.get(db, 1), persons.get(db, 2)]
for p in db.query(Person).filter(Person.student_type == StudentType.ONLINE):
    plans.create_assignment(
        db,
        p.id,
        ttype.id,
        title="برنامه ۸ هفتهٔ چربی‌سوزی",
        coach_note="هفته‌ای ۴ جلسه، بعد از هر جلسه عکس فرم را بفرست.",
        notify=False,
    )
for pid_ in (1, 2, 3, 5):
    plans.create_assignment(
        db,
        pid_,
        dtype.id,
        title="رژیم تعادلی ۱۸۰۰ کالری",
        coach_note="وعده‌ها را جابه‌جا نکن؛ آب کافی بنوش.",
        notify=False,
    )
plans.create_assignment(
    db, 1, ttype.id, title="برنامهٔ تمرین خانگی", coach_note="روزهای بدون کلاس.", notify=False
)
pk = packages.create(db, "پکیج کاهش وزن ۸ هفته‌ای", "رژیم، ویدیوهای تمرین و نکات هفتگی")
packages.add_item(
    db, pk.id, "text", text="هر هفته وزن‌کشی کن و عدد را برای مربی بفرست.", title="نکات هفتگی"
)
packages.add_item(
    db, pk.id, "video", file_id="demo1", platform=Platform.TELEGRAM, title="گرم‌کردن ۱۰ دقیقه‌ای"
)
packages.add_item(
    db,
    pk.id,
    "document",
    file_id="demo2",
    platform=Platform.TELEGRAM,
    original_filename="diet.pdf",
    title="جدول رژیم غذایی",
)
pk2 = packages.create(db, "پکیج عضله‌سازی", "برنامه تمرین سه‌روزه با ویدیو")
packages.add_item(
    db, pk2.id, "video", file_id="demo3", platform=Platform.TELEGRAM, title="حرکات پایه"
)
packages.add_item(
    db, pk2.id, "text", text="پروتئین را بعد از تمرین مصرف کن.", title="تغذیه بعد از تمرین"
)
packages.assign(db, pk.id, [1, 2, 3] + [p.id for p in online_people], notify=False)
packages.assign(db, pk2.id, [5, 7], notify=False)

# CRM
for n, src, st, interest in [
    ("مینا صادقی", LeadSource.INSTAGRAM, LeadStatus.NEW, "پیلاتس"),
    ("حدیث عباسی", LeadSource.REFERRAL, LeadStatus.CONTACTED, "فیتنس"),
    ("پدرام نیک‌نام", LeadSource.INSTAGRAM, LeadStatus.TRIAL, "کراس‌فیت"),
    ("شیرین عزیزی", LeadSource.OTHER, LeadStatus.NEW, "تی‌آر‌ایکس"),
]:
    lead = crm.create_lead(
        db, n, phone=f"0919{random.randrange(1000000, 9999999)}", source=src, interest=interest
    )
    if st != LeadStatus.NEW:
        crm.set_lead_status(db, lead.id, st)
    if st != LeadStatus.NEW or n == "مینا صادقی":
        crm.set_lead_follow_up(db, lead.id, today + timedelta(days=random.choice([0, 1, 3])))
crm.add_note(db, 4, "برای دورهٔ بعد ساعت صبح می‌خواهد.")
crm.add_note(db, 1, "از رژیم راضی بود؛ تمدید با تخفیف.")
crm.add_follow_up(db, today, person_id=9, note="دورهٔ تمام شده؛ تمدید؟")
crm.add_follow_up(db, today + timedelta(days=2), person_id=10, note="پیگیری تمدید")

owner = identities.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی نمونه")
auth.sync_owner_role(db, Platform.TELEGRAM, "111", owner)
identities.link_identity(db, 1, Platform.TELEGRAM, "5001")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import demo_workouts

demo_workouts.fill(db, 1, 2)

# without a photo a student is drawn as an athlete, by the gender on their file
from app.models import Gender
from app.services import body

men = {"علی رستمی", "رضا کاظمی", "امیر توکلی", "کیان ملکی"}
for p in db.query(Person).filter(Person.student_type.isnot(None), Person.phone.isnot(None)).all():
    body.set_gender(db, p.id, Gender.MALE if p.name in men else Gender.FEMALE)

# the coach's slides; without a picture they are drawn in the brand's colour
from app.models import BannerPlace
from app.services import banners

banners.save(db, None, BannerPlace.HOME, "دورهٔ زمستان را زودتر شروع کن",
             "تمرین و تغذیهٔ شخصی، با پیگیری هر هفته", "سفارش دوره", "/order")
banners.save(db, None, BannerPlace.HOME, "وزنت را هر هفته ثبت کن",
             "روند تغییرت را روی نمودار ببین", "پیشرفت من", "/progress")

# an invented card, a price for two next periods, and two receipts waiting for the coach
import io

from app.models.setting import KEY_CARD_NUMBER
from app.services import receipts, settings
from PIL import Image

settings.set_value(db, KEY_CARD_NUMBER, "6037990000000000")
blank = io.BytesIO()
Image.new("RGB", (600, 800), "white").save(blank, "PNG")
for course in receipts.ending(db)[:2]:
    courses.set_next_fees(db, course.id, course.tuition + 400_000)
shown = courses.active_course(db, 1)
courses.set_next_fees(db, shown.id, shown.tuition + 400_000)
receipts.submit(db, shown.client, shown.id, shown.tuition + 400_000, blank.getvalue(), for_next=True)
owing = [course for course, _ in payments.outstanding_courses(db)][:2]
for course in owing:
    left = payments.course_balance(db, course)["outstanding"]
    receipts.submit(db, course.client, course.id, left, blank.getvalue())

# monthly progress: goals, reports and the analysis the coach sent (all invented)
from app.models import CheckIn, ProgressAnalysis
from app.services import progress

kept = body.measurements(db, 1)
first = kept[0]
progress.save_goal(db, 1, "weight", first.weight - 8, today + timedelta(days=60),
                   first.weight, first.measured_on)
progress.save_goal(db, 1, "waist", first.waist - 10, today + timedelta(days=45),
                   first.waist, first.measured_on)
marks = [(2, 2, 3, 2, 3), (3, 2, 3, 3, 3), (3, 3, 3, 3, 2), (4, 3, 4, 4, 3), (4, 4, 3, 4, 4),
         (5, 4, 4, 5, 4)]
for row, scores in zip(kept, marks, strict=False):
    db.add(CheckIn(person_id=1, measurement_id=row.id, day=row.measured_on,
                   **dict(zip(progress.SCORES, scores, strict=True)), win="همهٔ جلسه‌ها را آمدم",
                   obstacle="هفتهٔ آخر سفر بودم", reviewed_at=progress.utcnow()))
db.commit()
db.query(CheckIn).filter(CheckIn.measurement_id == kept[-1].id).update(
    {"reviewed_at": None, "question": "برای صبحانه چه چیزی جایگزین نان کنم؟"})
db.add(ProgressAnalysis(
    person_id=1, shared_at=progress.utcnow(),
    coach_text="وزن و کمر هر دو در جهت هدف پایین آمده‌اند. پایبندی به غذا از دو به چهار رسیده "
               "و رکوردها حفظ شده‌اند.\nپیشنهاد ماه بعد: وزنهٔ حرکت‌های اصلی کمی بیشتر شود، "
               "پروتئین صبحانه بالا برود و خواب هر هفته پرسیده شود.",
    student_text="آفرین! کمرت ماه‌به‌ماه کوچک‌تر شده و جلسه‌هایت را منظم آمده‌ای. "
                 "ماه بعد فقط روی یک چیز تمرکز کن: صبحانهٔ پروتئینی، هر روز."))
db.commit()
for n, change in enumerate((-0.6, 0.9, -2.1)):
    person = persons.get(db, n + 2)
    body.save_measurement(db, person.id, today - timedelta(days=62 - n), {"weight": 78, "waist": 90})
    progress.save_goal(db, person.id, "weight", 72, today + timedelta(days=60))
    body.save_measurement(db, person.id, today - timedelta(days=20 + 6 * n),
                          {"weight": 78 + change, "waist": 89})

# two keys nobody has: one for an agent that writes, one that only reads
from app.services import api_keys

coach = db.query(Person).filter(Person.role != Role.CLIENT).first()
if coach is None:
    coach = Person(name="مربی نمونه", role=Role.COACH)
    db.add(coach)
    db.commit()
api_keys.create(db, "گزارش هفتگی", coach.id, "111", can_write=False, days=90)
api_keys.create(db, "Claude Code لپ‌تاپ", coach.id, "111", can_write=True, days=365)

# selling: a code, invites between students, orders that came of them, one campaign and a goal
from app.models import WeeklyCheckIn, LostReason
from app.models.setting import KEY_CHECKIN_ON, KEY_REFERRAL_ON, KEY_SALES_GOAL
from app.notifications import service as ledger
from app.services import campaigns, catalog, check_ins, discounts, site_registrations

ledger.sender = lambda platform, chat, text: True  # nothing leaves this machine
for key, value in ((KEY_REFERRAL_ON, "1"), (KEY_CHECKIN_ON, "1"), (KEY_SALES_GOAL, "60000000")):
    settings.set_value(db, key, value)
month = catalog.save_product(db, None, "برنامهٔ شخصی یک‌ماهه", 1_200_000, "تمرین و تغذیه", days=30)
season = catalog.save_product(db, None, "برنامهٔ شخصی سه‌ماهه", 3_000_000, "تمرین و تغذیه", days=90)
winter = discounts.save(db, None, "WINTER20", title="کمپین زمستان", percent=20,
                        expires_on=today + timedelta(days=20), max_uses=30)
discounts.save(db, None, "FIRST", title="خرید اول", amount=200_000, new_only=True)
facts = {"gender": "FEMALE", "birth_date": "1998-05-04", "height_cm": 166, "job": None}
friend = persons.create(db, name="سمیرا فراهانی", student_type=StudentType.ONLINE)
invite = discounts.invite_code(db, persons.get(db, 1))
for person, product, code, state in (
    (online_people[0], season, "WINTER20", "paid"), (friend, month, invite.code, "paid"),
    (online_people[2], season, "WINTER20", "waiting"),
    (online_people[3], month, None, "paid"),
):
    order = site_registrations.order(db, person, product.id, phone=None, coupon=code, answers={},
                                     facts=facts, sizes={"weight": 68.0})
    if state == "paid":
        site_registrations.approve(db, order.id, order.amount, None, "demo")
for n, row in enumerate(online_people):
    identities.link_identity(db, row.id, Platform.TELEGRAM, f"61{n}")
for n in (4, 9, 10):
    identities.link_identity(db, n, Platform.TELEGRAM, f"62{n}")
campaigns.send(db, "تخفیف زمستان", "all", "سلام {نام}، تا آخر ماه با این کد دوره‌ات را ارزان‌تر بگیر.",
               code_id=winter.id)
ledger.dispatch_due(db)
for lead in crm.list_leads(db):
    crm.set_lead_value(db, lead.id, 2_400_000)
gone = crm.create_lead(db, "آرزو قادری", source=LeadSource.INSTAGRAM, interest="فیتنس")
crm.set_lead_status(db, gone.id, LeadStatus.LOST, LostReason.PRICE)

# the weekly check-in: past weeks answered, this week waiting for the coach
for back in (3, 2, 1):
    db.add(WeeklyCheckIn(person_id=1, week=check_ins.week_of(today) - timedelta(weeks=back), training=5 - back % 2,
                   food=4, sleep=3, energy=6 - back, stress=back, weight=70.0 + back / 2,
                   reply="عالی پیش می‌روی، همین‌طور ادامه بده.", replied_at=ledger.utcnow()))
db.commit()
score = check_ins.submit
score(db, online_people[0], {"training": 2, "food": 2, "sleep": 1, "energy": 2, "stress": 5}, 67.4,
      "این هفته امتحان داشتم و دو جلسه را نرسیدم.")
score(db, online_people[1], {"training": 5, "food": 4, "sleep": 4, "energy": 4, "stress": 2}, 61.2,
      "وزنه‌ی اسکات را زیاد کردم.")

# a gym past its first days: the getting-started list closed, the worker and the backup alive
from datetime import UTC, datetime

from app.core.config import get_settings
from app.services import heartbeat, setup_guide

setup_guide.hide(db)
import demo_athlete
import demo_selling

demo_athlete.fill(db)
demo_selling.fill(db)
heartbeat.beat(heartbeat.WORKER)
(get_settings().upload_dir / ".last-backup").write_text(datetime.now(UTC).isoformat())
print("ok")
