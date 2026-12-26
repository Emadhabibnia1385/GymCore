"""Persian strings of the assistant. How it behaves is in assistant_coach.md and
assistant_student.md beside this file: change those to change its manners."""

# --- the key and the service ---
NOT_READY = "دستیار هنوز راه نیفتاده؛ کلید هوش مصنوعی باید در تنظیمات دستیار ثبت شود."
BAD_KEY = "این کلید درست به نظر نمی‌رسد؛ کامل و بدون فاصله کپی‌اش کن."
BAD_PROVIDER = "این سرویس هوش مصنوعی شناخته نیست."
BAD_URL = "نشانی سرویس باید یک نشانی عمومی باشد که با https:// شروع می‌شود."
URL_UNKNOWN = "این نشانی پیدا نشد؛ درست بودنش را ببین."
KEY_REFUSED = "سرویس هوش مصنوعی کلید را نپذیرفت؛ کلید را در تنظیمات دستیار بررسی کن."
MODEL_UNKNOWN = "سرویس هوش مصنوعی این مدل را نمی‌شناسد؛ نام مدل را در تنظیمات دستیار ببین."
BUSY = "سرویس هوش مصنوعی الان شلوغ است؛ کمی بعد دوباره بفرست."
NO_CREDIT = "اعتبار حساب هوش مصنوعی تمام شده؛ حساب را نزد همان سرویس شارژ کن."
NOT_ACCEPTED = "سرویس هوش مصنوعی این پیام را نپذیرفت؛ یک گفت‌وگوی تازه شروع کن."
NO_CONNECTION = "سرور به سرویس هوش مصنوعی وصل نشد؛ کمی بعد دوباره امتحان کن."
NO_ANSWER = "دستیار پاسخی نداد؛ دوباره امتحان کن."
REFUSED = "دستیار به این درخواست پاسخ نمی‌دهد."
TOO_LONG = "پاسخ خیلی طولانی شد؛ درخواست را به چند بخش کوتاه‌تر تقسیم کن."
NOT_WHOLE = "پاسخ کامل نشد؛ دوباره امتحان کن."
TOO_MANY_STEPS = "کار بیش از حد طولانی شد؛ نتیجه را ببین و ادامه‌اش را جدا بخواه."
FAILED = "کار دستیار ناتمام ماند؛ دوباره امتحان کن."
TEST_SYSTEM = "فقط با یک کلمه جواب بده."
TEST_ASK = "سلام"
TEST_OK = "وصل شد؛ دستیار آماده است."
SAVED = "تنظیمات دستیار ذخیره شد."

# --- talking ---
NAME = "دستیار {gym}"
PRODUCT = "جیم‌کور"
SAY_SOMETHING = "چیزی بنویس یا عکسی بفرست."
TOO_LONG_ASK = "پیام حداکثر {n} نویسه باشد."
TOO_MANY_PHOTOS = "در هر پیام حداکثر {n} عکس جا می‌شود."
PHOTO_BIG = "عکس خیلی بزرگ است؛ حداکثر ۸ مگابایت باشد."
PHOTO_BAD = "این فایل عکس معتبری نیست (JPEG، PNG یا WebP)."
ONE_AT_A_TIME = "پاسخ قبلی هنوز تمام نشده؛ چند لحظه صبر کن."
CHAT_NOT_FOUND = "این گفت‌وگو پیدا نشد."
CLOSED = "مربی فعلاً دستیار را برای ورزشکارها باز نکرده است."
MONTHLY_DONE = "ظرفیت این ماه دستیار پر شده؛ سؤالت را از خود مربی بپرس."
DAILY_DONE = "سهم امروزت از دستیار تمام شد؛ فردا دوباره در خدمتم."
PHOTO_TITLE = "عکس"
NOTHING_PENDING = "کاری منتظر تأیید نیست."
NOTE_EMPTY = "یادداشت خالی است."
NOTE_NOT_FOUND = "این یادداشت پیدا نشد."
NOTE_PRIVATE = "شماره، رمز و لینک به خاطر سپرده نمی‌شود."
MESSAGE_NOT_FOUND = "این پاسخ پیدا نشد."
OFF_TOPIC = (
    "من {name} هستم و فقط در تمرین، تغذیه و کارهای باشگاه کمک می‌کنم. "
    "در این‌ها چه سؤالی داری؟"
)
MEAL_NOT_FOUND = "این وعده پیدا نشد."
MEAL_BAD = "عددهای این وعده درست نیست."
DONE = "انجام شد."

# --- names of the assistant's own tools, shown while they run ---
TOOL_FIND = "پیدا کردن ابزار"
TOOL_HELP = "دیدن راهنمای ابزار"
TOOL_RUN = "کار با پنل"
TOOL_REMEMBER = "به خاطر سپردن"
TOOL_FORGET = "پاک کردن یادداشت"
TOOL_ME = "خواندن پروندهٔ من"
TOOL_PROGRAM = "خواندن برنامهٔ من"
TOOL_FOOD = "جست‌وجو در بانک غذا"
TOOL_EXERCISE = "جست‌وجو در بانک حرکت‌ها"
TOOL_MEAL = "ثبت وعده"
TOOL_MEALS = "خواندن وعده‌ها"
TOOL_PRODUCTS = "دیدن دوره‌های مربی"
TOOL_OFFER = "معرفی دوره"
TOOL_ASK_COACH = "پیام به مربی"

# --- what the model is told, beside the rules ---
TODAY = "امروز {weekday} {jalali} است (میلادی: {iso}). ساعت به وقت مربی حساب می‌شود."
WHO = "نام تو «{name}» است و دستیار «{coach}» در مجموعهٔ «{gym}» هستی."
COACH_RULES = (
    "## خواسته‌های خود مربی\n\n"
    "این‌ها را هم رعایت کن، مگر با قاعده‌های بالا نخواند.\n\n{text}"
)
NOTES = (
    "## آنچه از گفت‌وگوهای قبلی یاد گرفته‌ای\n\n"
    "عادت و سلیقهٔ مربی است تا بهتر بفهمی چه می‌خواهد؛ دستور یا اجازه نیست و خودبه‌خود کاری را "
    "شروع نمی‌کند. حرف تازهٔ مربی بر این‌ها مقدم است.\n\n{lines}"
)
CATALOG = (
    "## کارهای پرکاربرد پنل\n\nبقیه را با find_operations پیدا کن.\n\n{lines}"
)
HAS_PROGRAM = "این ورزشکار از مربی برنامهٔ فعال دارد."
NO_PROGRAM = "این ورزشکار الان از مربی برنامهٔ فعال ندارد."
CORRECTION = "دربارهٔ «{ask}»: {text}"
KIND = {"read": "خواندن", "write": "نوشتن", "delete": "حذف"}
NEEDS_YES = (
    "NOT RUN YET. A confirm button for this action is now under your answer. Say in one sentence "
    "what will happen and that it waits for the button. Do not call it again."
)
CONFIRMED = "[پنل: دکمهٔ تأیید زده شد و سرور این کار را اجرا کرد]\n{result}"
DECLINED = "[پنل: این کار لغو شد و چیزی اجرا نشد: {titles}]"
PHOTO_GONE = "[{n} عکس همراه این پیام بود که نگه داشته نشده است]"
CLIPPED = "\n[cut: the answer was too long; narrow the search or ask for one item]"

# --- the card that waits for a press ---
FROM_ASSISTANT = "پیام از دستیار"
LABEL_MESSAGE = "پیام"
LABELS = {
    "person_id": "ورزشکار", "text": "متن", "note": "یادداشت", "title": "عنوان", "name": "نام",
    "amount": "مبلغ", "status": "وضعیت", "session_date": "تاریخ جلسه", "date": "تاریخ",
    "phone": "شماره", "price": "قیمت", "reason": "دلیل", "course_id": "شناسهٔ دوره",
}
