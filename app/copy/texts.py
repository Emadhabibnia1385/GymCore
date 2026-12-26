"""All user-facing Persian bot strings in one place.

Editable message *content* (intros, contact / registration / plan-order copy)
lives in the database (services.settings) so the coach can reword it without a
code change. This module holds the fixed scaffolding: button labels, navigation
copy, empty states and error fallbacks.
"""

# --- Client main-menu buttons ---
# Real button colours are applied via the Telegram `style` field (Bot API,
# Feb 2026): primary=blue (register/order), success=green (my classes/programs),
# danger=red (contact). See keyboards.main_menu. Bale ignores styling (it gets
# plain buttons), so the labels keep their own topic emoji.
BTN_REGISTER_CLASS = "🏋️ ثبت‌نام در کلاس‌ها"
BTN_ORDER_PLAN = "📋 سفارش برنامه"
BTN_MY_CLASSES = "🗓 کلاس‌های من"
BTN_MY_PLANS = "📄 برنامه‌های من"
BTN_CONTACT = "📞 راه‌های ارتباطی ما"
BTN_ADMIN_PANEL = "⚙️ ورود به پنل مدیریت"

# --- Navigation ---
BTN_BACK = "🔙 بازگشت"
BTN_BACK_TO_MENU = "🔙 بازگشت به منوی اصلی"
BTN_HOME = "🏠 منوی اصلی"

# --- Plan order ---
BTN_PLAN_SIGNUP = "🟢 سفارش برنامه از وب‌سایت"

MENU_PROMPT = "از منوی زیر انتخاب کن 👇"
BACK_TO_MENU = "به منوی اصلی بازگشتی 🟢"

# --- Registration (phone, for Telegram↔Bale sync) ---
BTN_SHARE_PHONE = "📱 ارسال شماره‌ی من"
ASK_PHONE = (
    "📱 سلام! برای شروع، شماره‌ی موبایلت را برایم بفرست.\n"
    "با دکمه‌ی «📱 ارسال شماره‌ی من» بفرست یا خودت تایپ کن (مثل 09121234567؛\n"
    "شماره‌ی خارج از ایران را با کد کشور بنویس، مثل +44…).\n\n"
    "🔒 این شماره فقط برای این است که کلاس‌ها و برنامه‌هایت در تلگرام و بله هماهنگ باشند."
)
INVALID_PHONE = (
    "شماره درست به نظر نمی‌رسد 🤔\n"
    "نمونه‌ی درست: 09123456789 — یا برای شماره‌ی خارج از ایران، با کد کشور مثل +447700900123"
)
REGISTERED = "🟢 خوش آمدی! حسابت ثبت شد. حالا از منوی زیر استفاده کن 👇"
NEED_PHONE = "برای شروع، /start را بزن و شماره‌ی موبایلت را بفرست."

TITLE_MY_COURSES = "🗓 کلاس‌های من"
TITLE_MY_PROGRAMS = "📄 برنامه‌های من — یکی را برای دریافت انتخاب کن:"
PROGRAM_SENT = "🟢 این هم برنامه‌ات. سلامت باشی!"

NO_COURSES = (
    "🏋️ هنوز کلاسی ثبت‌نام نکردی!\n"
    "همین الان از راه‌های ارتباطی زیر با من در تماس باش و کلاس موردنظرت را "
    "آنلاین یا حضوری ثبت‌نام کن."
)
NO_PROGRAMS = (
    "📖 هنوز برنامه‌ی غذایی یا ورزشی برایت ثبت نشده است.\n"
    "همین الان از دکمه‌ی زیر برنامه‌ی موردنظرت را سفارش بده."
)
NO_CONTACT_LINKS = "هنوز راه ارتباطی‌ای تنظیم نشده است."

UNKNOWN = "متوجه نشدم 🌿 لطفاً از دکمه‌های منو استفاده کن."
ERROR = "چیزی درست پیش نرفت. کمی بعد دوباره تلاش کن."
ACCESS_DENIED = "این بخش مخصوص مدیر است."
NOT_FOUND = "موردی پیدا نشد."

# --- Course detail (client view) ---
LABEL_STATUS = "وضعیت"
LABEL_START = "تاریخ شروع"
LABEL_END = "تاریخ پایان"
COURSE_SESSIONS_LEFT = "{n} جلسه"
LABEL_TOTAL = "کل جلسات"
LABEL_CONSUMED = "جلسات استفاده‌شده"
LABEL_REMAINING = "جلسات باقی‌مانده"
LABEL_ALLOWED_ABSENCE = "غیبت مجاز"
LABEL_ATTENDANCE_HISTORY = "تاریخچه حضور"
LABEL_FINANCIAL = "خلاصه مالی"
LABEL_TUITION = "شهریه"
LABEL_GYM_FEE = "ورودی باشگاه"
LABEL_PAID = "پرداخت‌شده"
LABEL_OUTSTANDING = "باقی‌مانده"
NO_ATTENDANCE_YET = "هنوز جلسه‌ای ثبت نشده است."
ATTENDANCE_REPORT_TITLE = "📋 ریز حضور و غیاب دورهٔ «{title}»:"
ATTENDANCE_REPORT_FOOTER = "— پایان دوره —\nبرای ادامه با مربی هماهنگ کن 🟢"
TOMAN = "تومان"

# --- Session grid (shared by the client view and the admin panel) ---
GRID_TITLE = "📋 جدول جلسات"
BTN_SCHEDULE = "📋 جدول جلسات"
LABEL_TRAINING_DAYS = "روزهای کلاس"
LABEL_CLASS_TIME = "ساعت کلاس"
LABEL_UNAUTHORIZED = "غیبت غیرمجاز"
GRID_PAGE = "صفحه {page} از {pages}"
GRID_EMPTY = "هنوز برنامه‌ی جلسات برای این دوره تنظیم نشده است."
GRID_HINT_CLIENT = "جلسه‌های پیشِ رو و وضعیت هر جلسه 👇"

COURSE_STATUS_LABELS = {
    "ACTIVE": "فعال",
    "FINISHED": "تمام‌شده",
    "PAUSED": "متوقف",
}

# --- Admin panel main menu (per product spec) ---
ADMIN_TITLE = "⚙️ پنل مدیریت"
ADMIN_WELCOME = "به پنل مدیریت خوش آمدی 🟢\nیکی از بخش‌ها را انتخاب کن:"
BTN_ADMIN_STUDENTS = "👥 مدیریت ورزشکاران"
BTN_ADMIN_WEEK = "🗓 برنامهٔ هفتگی"
BTN_ADMIN_CRM = "📇 پیگیری‌ها"
BTN_ADMIN_CLASSES = "🏋️ مدیریت کلاس‌ها"
BTN_ADMIN_COURSES = "📚 مدیریت دوره‌ها"
BTN_ADMIN_ATTENDANCE = "✅ ثبت حضور و غیاب"
BTN_ADMIN_PLANS = "📄 مدیریت برنامه‌ها"
BTN_ADMIN_PAYMENTS = "💳 مدیریت پرداخت‌ها"
BTN_ADMIN_NOTIFY = "🔔 اعلان‌ها"
BTN_ADMIN_SETTINGS = "⚙️ تنظیمات"
BTN_ADMIN_CONTACTS = "📞 راه‌های ارتباطی"
BTN_ADMIN_START = "🖼 متن و پوستر استارت"
BTN_ADMIN_EXIT = "🏠 خروج از پنل مدیریت"
