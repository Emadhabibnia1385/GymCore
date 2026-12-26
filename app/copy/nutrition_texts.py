"""Persian strings for the calorie and macro calculator."""

NOT_FOUND = "این محاسبه پیدا نشد"
RANGE = "{field} باید بین {low} و {high} باشد"
NO_ROOM = "با این پروتئین و چربی، جایی برای کربوهیدرات نمی‌ماند؛ یکی را کمتر کن."
BAD_FORMULA = "با این فرمول، متابولیسم پایه صفر یا منفی می‌شود؛ ضریب‌ها را نگاه کن."
FOODS_CLEARED = "بانک غذا خالی شد؛ برنامه‌های نوشته‌شده سر جایشان هستند."
DELETED = "محاسبه حذف شد."
FIELDS = {
    "age": "سن", "height_cm": "قد", "weight": "وزن", "body_fat": "درصد چربی بدن",
    "activity": "سطح فعالیت", "change": "درصد کاهش یا افزایش",
    "protein": "پروتئین به ازای هر کیلو", "fat": "درصد چربی",
}

# --- sending it to the student ---
PLAN_TYPE = "برنامه غذایی"
TITLE = "برنامهٔ غذایی روزانه"
SENT_CANNOT_DELETE = "این برنامه برای ورزشکار فرستاده شده؛ اول ارسالش را پس بگیر."
SENT = "برنامهٔ غذایی در صفحهٔ ورزشکار قرار گرفت و به پی‌وی او هم فرستاده می‌شود."
SENT_PANEL = "برنامهٔ غذایی در صفحهٔ ورزشکار قرار گرفت؛ او هنوز ربات را استارت نکرده و پیامی نمی‌گیرد."
UNSENT = "برنامهٔ غذایی از صفحهٔ ورزشکار برداشته شد."
CAPTION = "🥗 {title}\n📅 {date}\n\nاین برنامه در پنل هم هست."
DAY_TRAINING, DAY_REST, DAY_EVERY = "روز تمرین", "روز استراحت", "همهٔ روزها"
CALORIES, PROTEIN, CARBS, FAT = "کالری", "پروتئین", "کربوهیدرات", "چربی"
KCAL, GRAM = "کیلوکالری", "گرم"
MESSAGE_LINE = "▫️ {name}: {value} {unit}"
MESSAGE_NOTE = "📝 {note}"

# --- the PDF ---
PDF_HEAD = "برنامهٔ غذایی"
PDF_STUDENT, PDF_DATE, PDF_GOAL = "ورزشکار", "تاریخ", "هدف"
PDF_BODY = "سن، قد و وزن"
PDF_BODY_VALUE = "{age} سال · {height} سانتی‌متر · {weight} کیلوگرم"
PDF_BMR = "متابولیسم پایه (BMR)"
PDF_KCAL_DAY = "کیلوکالری در روز"
PDF_RANGE = "بین {low} تا {high} گرم"
PDF_SHARE = "{percent}٪ کالری · {kcal} کیلوکالری"
PDF_ACTIVITY = "سطح فعالیت {activity}"
PDF_CHANGE_DOWN, PDF_CHANGE_UP = "{n}٪ کاهش کالری", "{n}٪ افزایش کالری"
PDF_CHANGE_NONE = "کالری ثابت"
PDF_NOTE, PDF_GUIDE = "یادداشت مربی", "راهنما"
PDF_GUIDE_LINES = (
    "هر گرم پروتئین یا کربوهیدرات ۴ کیلوکالری و هر گرم چربی ۹ کیلوکالری انرژی دارد.",
    "بازهٔ زیر هر عدد، ۱۰ گرم کمتر یا بیشتر از هدف روزانه است.",
    "عددها با وزن همین روز حساب شده‌اند؛ با تغییر وزن، برنامهٔ تازه بگیر.",
)

# --- the food bank and the week ---
FOOD_NOT_FOUND = "این غذا پیدا نشد"
FOOD_EXISTS = "غذایی با همین نام هست"
FOOD_DELETED = "غذا از بانک حذف شد؛ در برنامه‌هایی که نوشته شده می‌ماند."
UNKNOWN_UNIT = "واحد «{unit}» برای {food} ثبت نشده؛ یکی از این‌ها را بنویس: {units}"
NO_WEEK = "هنوز وعده‌ای برای این برنامه نوشته نشده است"
WEEK_SHAPE = "برنامهٔ هفته باید هفت روز داشته باشد و هر روز همهٔ وعده‌ها را."
KIND_TRAINING, KIND_REST = "تمرین", "استراحت"
TABLE_BAD = "این فایل جدول غذا نیست؛ ستون «نام» باید داشته باشد و با فرمت CSV ذخیره شده باشد."
TABLE_DONE = "{added} غذای تازه اضافه و {changed} غذا به‌روز شد."
TABLE_SKIPPED = " {n} ردیف نادرست بود و رد شد؛ اولین: ردیف {row}."
TABLE_COLUMNS = ("نام", "واحدها", "کالری", "پروتئین", "کربوهیدرات", "چربی")
MESSAGE_DAY = "📌 {day}"
MESSAGE_MEAL = "🍽 {meal}: {items}"

PDF_GLANCE = "هفته در یک نگاه"
PDF_GLANCE_HINT = "کالری هر روز و سهم هر درشت‌مغذی؛ خط‌چین، هدف روزانه است"
PDF_TARGET = "هدف"
PDF_AVERAGE = "میانگین روزانه"
PDF_SHOPPING = "فهرست خرید هفته"
PDF_SHOPPING_HINT = "جمع همهٔ وعده‌های هفت روز"
PDF_NOTES = "توضیحات"

NO_CHAT = "ربات هنوز تو را نمی‌شناسد؛ یک بار ربات را باز کن و دوباره بزن."
SENT_TO_ME = "فایل برنامه به ربات خودت فرستاده شد."
LOOKUP_DOWN = "سایت مانکن جواب نداد؛ کمی بعد دوباره بزن یا عددها را خودت بنویس."
