"""Key-value application settings, editable from the in-bot admin panel.

The seeded defaults below are the *initial* content; once a coach edits a value
in the admin panel it is persisted and overrides the default. Message copy that
the coach may want to reword lives here (not scattered in handlers).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.core.jalali import season
from app.models import Platform, Setting
from app.models.setting import (
    KEY_BRAND_VERSION,
    KEY_CARD_NUMBER,
    KEY_CHAT_ON,
    KEY_CHECKIN_DAY,
    KEY_CHECKIN_DAYS,
    KEY_CHECKIN_ON,
    KEY_CHECKIN_REMIND,
    KEY_COACH_NAME,
    KEY_COACH_PAGE_ON,
    KEY_CONTACT_INTRO,
    KEY_COURSE_END_MESSAGE,
    KEY_DEFAULT_ALLOWED_ABSENCE,
    KEY_FOLLOW_FOODS,
    KEY_GATEWAY_ON,
    KEY_GYM_NAME,
    KEY_HABITS_ON,
    KEY_LOW_SESSION_THRESHOLD,
    KEY_MAIN_INTRO,
    KEY_NOTIFY_ON_ATTENDANCE,
    KEY_ORDER_TEXT,
    KEY_ORDER_TITLE,
    KEY_PLAN_ORDER_TEXT,
    KEY_QUIET_DAYS,
    KEY_REFERRAL_FRIEND,
    KEY_REFERRAL_ON,
    KEY_REFERRAL_REWARD,
    KEY_REGISTER_CONTACT_TEXT,
    KEY_SALES_GOAL,
    KEY_SIGNUP_URL,
    KEY_SITE_TITLE,
    KEY_SMS_DAILY,
    KEY_SMS_ON,
    KEY_WEB_REGISTRATION,
)


def _defaults() -> dict[str, str]:
    cfg = get_settings()
    return {
        KEY_GYM_NAME: "GymCore",
        KEY_SITE_TITLE: "GymCore",
        KEY_BRAND_VERSION: "0",
        KEY_COACH_NAME: "مربی",
        KEY_CARD_NUMBER: "",
        KEY_MAIN_INTRO: (
            "به GymCore خوش آمدی 🟢🏋️\n"
            "همراهِ تو در مسیر تمرین و تناسب‌اندام. از منوی زیر شروع کن."
        ),
        # «ثبت‌نام در کلاس‌ها»
        KEY_REGISTER_CONTACT_TEXT: (
            "🏋️‍♂️ ثبت‌نام در کلاس‌ها\n\n"
            "برای هماهنگی و ثبت‌نام، درباره‌ی این موارد با هم صحبت می‌کنیم:\n"
            "🔹 نوع کلاس\n"
            "🔹 زمان‌بندی جلسات\n"
            "🔹 تعداد جلسات\n"
            "🔹 هزینه\n\n"
            "از یکی از راه‌های ارتباطی زیر با من در تماس باش تا بهترین گزینه را با هم "
            "انتخاب کنیم. 👇"
        ),
        # «سفارش برنامه»
        KEY_PLAN_ORDER_TEXT: (
            "برای سفارش برنامه تمرینی یا تغذیه، از طریق دکمه زیر وارد فرم ثبت سفارش شوید."
        ),
        # «راه‌های ارتباطی ما»
        KEY_CONTACT_INTRO: "از هر راهی که برایت راحت‌تر است، در دسترستم 🟢",
        KEY_SIGNUP_URL: cfg.signup_url,
        KEY_DEFAULT_ALLOWED_ABSENCE: "1",
        KEY_LOW_SESSION_THRESHOLD: str(cfg.low_session_threshold),
        KEY_NOTIFY_ON_ATTENDANCE: "1",
        KEY_CHECKIN_DAYS: "30",
        KEY_CHECKIN_REMIND: "0",
        KEY_WEB_REGISTRATION: "1",
        KEY_FOLLOW_FOODS: "1",
        # Off until the coach turns them on: each one is seen by, or sent to, students.
        KEY_REFERRAL_ON: "0",
        KEY_GATEWAY_ON: "0",
        KEY_SMS_ON: "0",
        KEY_SMS_DAILY: "100",
        KEY_COACH_PAGE_ON: "0",
        KEY_REFERRAL_FRIEND: "10",
        KEY_REFERRAL_REWARD: "10",
        KEY_CHECKIN_ON: "0",
        KEY_CHAT_ON: "0",
        KEY_HABITS_ON: "0",
        KEY_CHECKIN_DAY: "6",
        KEY_QUIET_DAYS: "14",
        KEY_SALES_GOAL: "0",
        KEY_ORDER_TITLE: "دورهٔ {فصل} را با ما شروع کن",
        KEY_ORDER_TEXT: "برنامهٔ تمرین و تغذیه برای خودت، با پیگیری مربی",
        # Sent to the student once their course's last paid session is recorded.
        KEY_COURSE_END_MESSAGE: (
            "سلام، وقتت بخیر 🌱\n\n"
            "دوره‌ی تمرینی‌ات به پایان رسیده ❤️\n"
            "می‌تونی برای دوره‌ی بعدی اقدام کنی. 💪🏻\n\n"
            "امیدوارم همیشه پرقدرت ادامه بدی! 🌟"
        ),
    }


def default_value(key: str) -> str:
    """The seeded default for a setting — the fallback when a value is blank."""
    return _defaults().get(key, "")


def start_poster_key(platform: Platform) -> str:
    """Per-platform setting key holding the start-menu poster's file_id."""
    return f"start_poster_{platform.value.lower()}"


def get_value(db: Session, key: str, default: str = "") -> str:
    setting = db.get(Setting, key)
    if setting is not None:
        return setting.value
    return _defaults().get(key, default)


def signup_link(db: Session) -> str:
    """Where «سفارش برنامه» leads: the coach's own address, else the panel's order page."""
    cfg = get_settings()
    base = cfg.app_base_url.rstrip("/")
    own = get_value(db, KEY_SIGNUP_URL).strip() or cfg.signup_url
    return own or (f"{base}/login?order=true" if base else "")


def order_words(db: Session) -> tuple[str, str]:
    """The order page's title and text; «{فصل}» in them is always the season of today."""
    now = season(clock.today())
    title, text = (
        (get_value(db, key).strip() or default_value(key)).replace("{فصل}", now)
        for key in (KEY_ORDER_TITLE, KEY_ORDER_TEXT)
    )
    return title, text


def get_int(db: Session, key: str, default: int = 0) -> int:
    try:
        return int(get_value(db, key, str(default)).strip())
    except (ValueError, AttributeError):
        return default


def get_bool(db: Session, key: str, default: bool = False) -> bool:
    value = get_value(db, key, "1" if default else "0").strip().lower()
    return value in {"1", "true", "yes", "on", "بله"}


def set_value(db: Session, key: str, value: str) -> Setting:
    setting = db.get(Setting, key)
    if setting is None:
        setting = Setting(key=key, value=value)
        db.add(setting)
    else:
        setting.value = value
    db.commit()
    return setting


def get_all(db: Session) -> dict[str, str]:
    values = dict(_defaults())
    for setting in db.query(Setting).all():
        values[setting.key] = setting.value
    return values


def seed_defaults(db: Session) -> None:
    """Insert default settings that don't exist yet (idempotent, run at startup)."""
    changed = False
    for key, value in _defaults().items():
        if db.get(Setting, key) is None:
            db.add(Setting(key=key, value=value))
            changed = True
    if changed:
        db.commit()
