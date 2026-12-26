"""Persian strings for built programs, the exercise bank and body measurements."""

# --- exercises ---
EXERCISE_NOT_FOUND = "حرکت پیدا نشد"
SHARE_GONE = "این برنامه دیگر در دسترس نیست؛ از مربی‌ات بپرس."
PDF_SHARE = "نسخهٔ متحرک برنامه"
PDF_SHARE_HINT = "کد را اسکن کن یا روی لینک بزن"
EXERCISE_GROUP_UNKNOWN = "این دسته برای حرکت‌ها تعریف نشده است"
EXERCISE_NAME_REQUIRED = "نام حرکت الزامی است"
EXERCISE_EXISTS = "حرکتی با این نام قبلاً ثبت شده است"
EXERCISE_IN_USE = "این حرکت در برنامه‌ها یا رکوردها استفاده شده؛ به‌جای حذف، غیرفعالش کن."

# --- workouts ---
WORKOUT_NOT_FOUND = "برنامه پیدا نشد"
TITLE_REQUIRED = "عنوان برنامه الزامی است"
ITEM_NEEDS_EXERCISE = "برای هر ردیف یک حرکت انتخاب کن"
TOO_MANY_ITEMS = "هر برنامه حداکثر {n} حرکت دارد"
TOO_MANY_SETS = "هر حرکت حداکثر {n} ردیف ست دارد"
EMPTY_WORKOUT = "برنامه هنوز حرکتی ندارد؛ اول یک حرکت اضافه کن."
SENT_CANNOT_DELETE = "این برنامه ارسال شده؛ اول ارسالش را پس بگیر."
STUDENT_NOT_FOUND = "ورزشکار پیدا نشد"
DEFAULT_TYPE = "برنامه تمرینی"
COPY_TITLE = "{title} (کپی)"

# --- the program as a chat message ---
HEAD = "🏋️ {title}"
HEAD_DATE = "📅 {date}"
SECTION = {
    "WARMUP": "🔥 گرم‌کردن",
    "MAIN": "💪 تمرین اصلی",
    "CORE": "🧱 میان‌تنه / اصلاحی",
    "CARDIO": "🏃 هوازی",
}
LINE_ONE_RM = "1RM: {v}"
LINE_MINUTES = "زمان: {v}"
LINE_SPEED = "سرعت: {v}"
SET_SETS = "{v} ست"
SET_REPS = "{v} تکرار"
SET_WEIGHT = "وزنه {v}"
SET_INTENSITY = "شدت {v}"
SET_TEMPO = "تمپو {v}"
SET_REST = "استراحت {v}"
REST_BETWEEN = "⏱ استراحت بین حرکت‌ها: {v}"
COACH_NOTE = "🗒 یادداشت مربی: {v}"
SEE_PICTURES = "عکس حرکت‌ها را در پنل وب، بخش «برنامه‌ها» ببین."
PDF_CAPTION = (
    "🏋️ {title}\n📅 {date}\n\n"
    "برنامه‌ات آماده است؛ تمرین‌های انجام‌شده را در پنل وب تیک بزن. 💪"
)

# --- records ---
RECORD_NOT_FOUND = "رکورد پیدا نشد"
RECORD_WEIGHT = "وزنهٔ رکورد درست به نظر نمی‌رسد"
RECORD_REPS = "تکرار رکورد باید بین ۱ تا {n} باشد"
RECORD_DELETED = "رکورد حذف شد."

# --- body ---
MEASUREMENT_NOT_FOUND = "اندازه‌گیری پیدا نشد"
MEASUREMENT_EMPTY = "حداقل یک اندازه را وارد کن"
MEASUREMENT_RANGE = "عدد واردشده برای {field} درست به نظر نمی‌رسد"
PHOTO_NOT_FOUND = "عکسی نیست"
PHOTO_SLOT = "شمارهٔ عکس باید ۱ تا ۳ باشد"
FUTURE_DATE = "تاریخ نمی‌تواند در آینده باشد"
FIELDS = {
    "weight": "وزن", "chest": "سینه", "waist": "کمر", "abdomen": "شکم", "hip": "باسن",
    "thigh": "ران", "calf": "ساق پا", "biceps": "بازو", "wrist": "مچ دست", "height_cm": "قد",
    "neck": "گردن", "shoulder": "سرشانه", "forearm": "ساعد", "body_fat": "درصد چربی",
}

# --- the program as a PDF ---
PDF_FILE = "{name} - {title} - {date}.pdf"
PDF_HEAD = "برنامهٔ تمرینی"
PDF_STUDENT = "ورزشکار"
PDF_DATE = "روز و تاریخ شروع"
PDF_GOAL = "هدف"
PDF_SECTION = {
    "WARMUP": "گرم‌کردن", "MAIN": "تمرین اصلی", "CORE": "میان‌تنه / اصلاحی", "CARDIO": "هوازی",
}
PDF_COLUMNS = {
    "one_rm": "1RM", "intensity": "شدت", "sets": "ست", "reps": "تکرار", "weight": "وزنه",
    "tempo": "تمپو", "rest": "استراحت",
}
PDF_SUPERSET = "سوپرست"
PDF_TIME = "زمان"
PDF_SPEED = "سرعت / سطح"
PDF_REST_BETWEEN = "استراحت بین حرکت‌ها"
PDF_NOTE = "یادداشت مربی"
PDF_GUIDE = "راهنما"
PDF_VIDEO_HINT = "ویدیوی آموزشی: روی نام هر حرکت بزن تا در یوتیوب باز شود"
# The same search as the panel's (web/src/features/workouts/video.ts).
VIDEO_SEARCH = "https://www.youtube.com/results?search_query={query}"
VIDEO_QUERY = "{name} exercise"
PDF_GUIDE_LINES = {
    "intensity": "شدت: درصدی از سنگین‌ترین وزنه‌ای که یک بار می‌زنی",
    "tempo": "تمپو: ثانیهٔ پایین‌آوردن، مکث، بالابردن، مکث",
    "rest": "استراحت: فاصلهٔ بین ست‌های همان حرکت",
    "AMAP": "تکرار AMAP: تا جایی که می‌توانی ادامه بده",
}
PDF_FOOT = "صفحهٔ {n} از {total}"
UNIT_MINUTES = "{n} دقیقه"
UNIT_SECONDS = "{n} ثانیه"

# The ways to reach the coach at the foot of a PDF.
CONTACT_NAMES = {
    "website": "سایت", "instagram": "اینستاگرام", "telegram": "تلگرام", "bale": "بله",
    "phone": "تلفن", "email": "ایمیل", "whatsapp": "واتساپ", "eitaa": "ایتا",
    "rubika": "روبیکا", "youtube": "یوتیوب", "aparat": "آپارات", "linkedin": "لینکدین",
    "address": "آدرس", "other": "لینک",
}
SAMPLE_HEAD, SAMPLE_TITLE = "نمونهٔ سربرگ", "برنامهٔ نمونه"
SAMPLE_FACTS = [("ورزشکار", "نام ورزشکار"), ("تاریخ", "۱۴۰۵/۰۱/۰۱"), ("هدف", "تناسب اندام")]
