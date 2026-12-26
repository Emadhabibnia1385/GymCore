"""The athlete's side of the demo gym: lifted sets, talks, habits, a contract and group classes."""

from datetime import timedelta

from app.core import clock
from app.models import (
    ChallengeMetric,
    HabitKind,
    HabitLog,
    Person,
    Platform,
    Role,
    Workout,
)
from app.services import (
    challenges,
    chat,
    group_classes,
    habits,
    identities,
    onboarding,
    persons,
    training,
)


def fill(db) -> None:
    today = clock.today()
    me = persons.get(db, 1)
    coach = db.query(Person).filter(Person.role == Role.ADMIN).first()
    if coach is None:
        coach = persons.create(db, name="مربی نمونه", role=Role.ADMIN)
        identities.link_identity(db, coach.id, Platform.TELEGRAM, "111")
    workout = db.query(Workout).filter(Workout.person_id == me.id).order_by(Workout.id).first()
    for back, step in ((9, 0), (2, 1)):
        live = training.start(db, me, workout.id)
        for item, slots in training.plan(workout).items():
            line = next(i for i in workout.items if i.id == item)
            for slot in slots:
                training.log_set(db, live, item, line.exercise_id, slot.no, 10,
                                 (slot.kilos[0] or 20) + 2.5 * step)
        training.finish(db, live, effort=6 + step, note="ست آخر سخت بود." if step else None)
        live.day = today - timedelta(days=back)
        live.finished_at = live.started_at + timedelta(minutes=52 + step * 6)
        db.commit()

    chat.set_on(db, True)
    direct = chat.direct(db, me.id)
    chat.say(db, direct, me, "سلام، امروز موقع اسکات زانویم کمی درد گرفت. ادامه بدهم؟")
    chat.say(db, direct, coach, "سلام نگین جان. امروز اسکات را سبک‌تر بزن و پایت را کمی بازتر "
             "بگذار.\nیک فیلم کوتاه از پهلو هم بفرست تا فرمت را ببینم.", coach=True)
    chat.say(db, direct, me, "چشم، جلسهٔ بعد می‌فرستم.")
    group = chat.create_group(db, "گروه صبح", [1, 4, 9])
    chat.say(db, group, coach, "بچه‌ها فردا کلاس نیم ساعت زودتر شروع می‌شود.", coach=True)
    chat.say(db, chat.direct(db, 3), persons.get(db, 3), "برنامهٔ جدیدم کی آماده می‌شود؟")

    habits.set_on(db, True)
    rows = [habits.add(db, me, HabitKind.WATER), habits.add(db, me, HabitKind.STEPS),
            habits.add(db, me, HabitKind.STRETCH, by_coach=True)]
    for row in rows:
        row.started_on = today - timedelta(days=20)
        for back in range(1, 14):
            done = back not in (6, 11)
            db.add(HabitLog(habit_id=row.id, day=today - timedelta(days=back),
                            amount=row.target if done else row.target // 2))
    db.commit()
    habits.log(db, me.id, rows[0].id, 5)
    habits.log(db, me.id, rows[1].id, 8000)
    race = challenges.save(db, "یک ماه، ۱۲ روز تمرین", ChallengeMetric.TRAINING_DAYS,
                           today - timedelta(days=18), today + timedelta(days=12), goal=12)
    for person in (1, 2, 4, 7):
        challenges.join(db, race.id, persons.get(db, person))

    onboarding.answer_health(
        db, persons.get(db, 2), ["JOINT"], details="زانوی راستم موقع پله درد می‌گیرد.",
        emergency_name="همسرم", emergency_phone="09120000000")
    onboarding.ask_health(db, 5)
    onboarding.ask_health(db, 1)
    from app.copy import onboarding_texts as words

    text = onboarding.save_template(db, words.SAMPLE_TITLE, words.SAMPLE_BODY)
    onboarding.send_contract(db, text.id, 1)

    yoga = group_classes.create(db, "یوگای صبح", today + timedelta(days=1), "08:00", 60, 4,
                                place="سالن ۲", weeks=3)
    core = group_classes.create(db, "تمرین گروهی میان‌تنه", today + timedelta(days=2), "19:00",
                                45, 12)
    for person in (2, 3, 4, 6, 1):
        group_classes.book(db, yoga[0].id, persons.get(db, person))
    for person in (1, 7, 8):
        group_classes.book(db, core[0].id, persons.get(db, person))
