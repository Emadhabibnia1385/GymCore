"""Centralized Persian strings for the in-bot admin panel."""

# --- generic ---
BACK = "🔙 بازگشت"
CANCEL = "✖️ لغو"
CONFIRM = "✅ تأیید"
SKIP = "⏭ رد کردن"
DONE = "✅ انجام شد"
PREV = "◀️"
NEXT = "▶️"
CANCELLED = "لغو شد."
SAVED = "🟢 با موفقیت ثبت شد."
NOTHING = "موردی برای نمایش نیست."
INVALID_NUMBER = "لطفاً یک عدد معتبر وارد کن."
INVALID_DATE = "تاریخ نامعتبر است. نمونه: 1405/04/28"

# --- students ---
STUDENTS_TITLE = "👥 مدیریت ورزشکاران"
STUDENTS_HINT = "برای جست‌وجو، نام یا شماره یا آیدی عددی را بفرست، یا از فهرست انتخاب کن:"
BTN_NEW_STUDENT = "➕ ورزشکار جدید"
BTN_SEARCH = "🔎 جست‌وجو"
ASK_STUDENT_NAME = "نام و نام خانوادگی ورزشکار را بفرست:"
ASK_STUDENT_PHONE = "شماره موبایل را بفرست (یا «⏭ رد کردن»):"
STUDENT_CREATED = "🟢 ورزشکار ثبت شد."
PROFILE = "پروفایل ورزشکار"
BTN_COURSES = "📚 دوره‌ها"
BTN_PROGRAMS = "📄 برنامه‌ها"
BTN_ATTENDANCE = "✅ حضور و غیاب"
BTN_PAYMENTS = "💳 پرداخت‌ها"
BTN_PAUSE = "⏸ غیرفعال‌سازی"
BTN_ACTIVATE = "🟢 فعال‌سازی"
BTN_DELETE_STUDENT = "🗑 حذف ورزشکار"
BTN_SEND_MESSAGE = "✉️ ارسال پیام"
COACH_MESSAGE = "💬 پیام از مربی:\n{text}"
ASK_STUDENT_MESSAGE = "متن پیام خصوصی برای این ورزشکار را بفرست:"
MESSAGE_SENT = "🟢 پیام برای ورزشکار ارسال شد."
STUDENT_NO_ACCOUNT = "این ورزشکار هنوز ربات را استارت نکرده؛ فعلاً نمی‌توان پیام فرستاد."
BTN_STUDENT_GRID = "📋 جدول جلسات"
BTN_NEW_COURSE_FOR = "➕ دوره جدید"
BTN_EDIT_STUDENT = "✏️ ویرایش اطلاعات"
EDIT_STUDENT_TITLE = "✏️ کدام مورد ویرایش شود؟"
BTN_EDIT_NAME = "👤 نام"
BTN_EDIT_PHONE = "📞 شماره تماس"
BTN_EDIT_PHONE2 = "📞 شماره دوم"
ASK_EDIT_NAME = "نام جدید را بفرست:"
ASK_EDIT_PHONE = "شماره تماس جدید را بفرست، یا «➖ حذف شماره» را بزن:"
ASK_EDIT_PHONE2 = "شماره دوم را بفرست، یا «➖ حذف شماره» را بزن:"
BTN_CLEAR_PHONE = "➖ حذف شماره"
LABEL_PHONE2 = "شماره دوم"
EDIT_DONE = "🟢 ویرایش ذخیره شد."
CLEAR_WORD = "حذف"
STUDENT_MENU_HINT = "مدیریت این ورزشکار 👇"
NO_ACTIVE_COURSE = "دورهٔ فعالی ندارد."
LABEL_ACTIVE_COURSE = "دورهٔ فعال"
LABEL_SESSIONS = "جلسات"
LABEL_LINKED = "حساب‌های متصل"
BTN_YES_DELETE = "🗑 بله، حذف کن"
CONFIRM_DELETE_STUDENT = (
    "⚠️ «{name}» حذف شود؟\n"
    "همهٔ دوره‌ها، پرداخت‌ها و برنامه‌های او هم حذف می‌شوند و بازگشت‌پذیر نیست."
)
LABEL_PHONE = "شماره"
LABEL_STATUS = "وضعیت"
LABEL_ACTIVE = "فعال"
LABEL_INACTIVE = "غیرفعال"
NO_STUDENTS = "هنوز ورزشکاری ثبت نشده است."
NO_STUDENTS_OF_TYPE = "در این دسته هنوز ورزشکاری نیست."
TYPE_LABELS = {"IN_PERSON": "🏋️ حضوری", "ONLINE": "🌐 غیرحضوری"}
TAB_SELECTED = "✅ {label}"
LABEL_STUDENT_TYPE = "نوع"
BTN_MOVE_TO_TYPE = "🔄 انتقال به {type}"
TYPE_CHANGED = "🟢 به {type} منتقل شد."
SESSIONS_LEFT = "{n} جلسه"
NO_COURSE = "بدون دوره"
COURSE_ENDED = "🏁 دوره تمام شده"
PROGRAM_COUNT = "{n} برنامه"
PACKAGE_COUNT = "📦 {n} پکیج"
NO_PROGRAM = "بدون برنامه"

# --- classes ---
CLASSES_TITLE = "🏋️ مدیریت کلاس‌ها"
CLASSES_HINT = "روی عنوان بزن تا فعال/غیرفعال شود · ✏️ ویرایش · 🗑 حذف"
BTN_NEW_CLASS = "➕ کلاس جدید"
ASK_CLASS_TITLE = "عنوان کلاس را بفرست:"
CLASS_SAVED = "🟢 کلاس ذخیره شد."
CLASS_DELETED = "🗑 کلاس حذف شد."
CLASS_DELETE_CONFIRM = "⚠️ کلاس «{title}» حذف شود؟"
BTN_ENABLE = "🟢 فعال"
BTN_DISABLE = "⚪ غیرفعال"

# --- courses ---
COURSES_TITLE = "📚 مدیریت دوره‌ها"
COURSES_OF = "📚 دوره‌های {name}"
COURSE_LEFT = "{n} جلسه مانده"
BTN_NEW_COURSE = "➕ دوره جدید"
ASK_COURSE_CLASS = "نوع کلاس را انتخاب کن:"
ASK_COURSE_SESSIONS = "تعداد کل جلسات را بفرست (عدد):"
ASK_COURSE_TUITION = "مبلغ شهریه به تومان را بفرست (عدد، یا 0):"
ASK_COURSE_GYM_FEE = "مبلغ ورودی باشگاه به تومان را بفرست (عدد، یا 0):"
ASK_COURSE_ALLOWED = (
    "تعداد غیبت مجاز این دوره را بفرست:\n"
    "بیشتر از این تعداد، غیبت مجاز ثبت نمی‌شود. (0 یعنی بدون محدودیت)"
)
ASK_COURSE_START = "تاریخ شروع را به‌صورت شمسی بفرست (نمونه: 1405/04/28):"
BTN_START_TODAY = "📅 امروز — {date}"
BTN_ALLOWED_DEFAULT = "✅ {n} (پیش‌فرض)"
STEP_EXPIRED = "⌛ این مرحله دیگر فعال نیست؛ از پروفایل ورزشکار دوباره شروع کن 👇"
ASK_COURSE_TIME = "ساعت کلاس را بفرست (نمونه: 18:30) یا «⏭ رد کردن»:"
ASK_COURSE_TIMES = "⏰ ساعت هر روز کلاس را تعیین کن (اختیاری)، بعد «✅ تأیید ساعت‌ها»:"
ASK_DAY_TIME = "⏰ ساعت روز {day} را بفرست (نمونه: 18:30) یا «⏭ رد کردن»:"
BTN_TIMES_DONE = "✅ تأیید ساعت‌ها"
SET_TIME_HINT = "تعیین ساعت"
COURSE_CREATED = "🟢 دوره ایجاد شد."
BTN_PAUSE_COURSE = "⏸ توقف"
BTN_RESUME_COURSE = "🟢 ازسرگیری"
BTN_FINISH_COURSE = "🏁 پایان دوره"
BTN_REACTIVATE_COURSE = "↩️ فعال‌سازی مجدد دوره"
BTN_RENEW_COURSE = "🔄 تمدید دوره"
ASK_RENEW_SESSIONS = "تعداد جلسات دورهٔ جدید را بفرست (عدد):"
CONFIRM_RENEW = (
    "🔄 دورهٔ «{title}» با همین شرایط دوباره فعال شود؟\n"
    "تعداد جلسات به {n} برمی‌گردد و حضور و غیاب از نو شروع می‌شود؛ "
    "ریز جلسات دورهٔ فعلی برای ورزشکار ارسال می‌شود."
)
CONFIRM_RENEW_TERM = (
    "🔄 «{title}» برای همین مدت و با همین شهریه تمدید شود؟\n"
    "اگر دورهٔ فعلی هنوز تمام نشده، دورهٔ تازه از فردای پایان آن شروع می‌شود."
)
BTN_YES_RENEW = "🔄 بله، تمدید کن"
RENEWED = "🟢 دوره تمدید شد و از نو فعال شد."
CANCEL_CREDIT_APPLIED = "🎁 اعتبار جلسات لغو‌شدهٔ مربی: {amount} تومان روی این دوره اعمال شد."
BTN_EDIT_COURSE = "✏️ ویرایش دوره"
EDIT_COURSE_TITLE = "✏️ کدام مورد ویرایش شود؟"
BTN_EDIT_TUITION = "💰 شهریه"
BTN_EDIT_GYM = "🏟 ورودی باشگاه"
BTN_EDIT_SCHEDULE = "🗓 روزها و ساعت‌ها"
ASK_EDIT_TUITION = "مبلغ شهریهٔ جدید را بفرست (تومان):"
ASK_EDIT_GYM = "مبلغ ورودی باشگاهِ جدید را بفرست (تومان):"
BTN_EDIT_ALLOWED = "🆓 غیبت مجاز"
ASK_EDIT_ALLOWED = (
    "سقف غیبت مجاز این دوره را بفرست (عدد؛ 0 یعنی بدون محدودیت):\n"
    "مقدار فعلی: {current}"
)
ALLOWED_SAVED = "🟢 سقف غیبت مجاز ذخیره شد."
NO_LIMIT = "بدون محدودیت"
BTN_DELETE_COURSE = "🗑 حذف دوره"
CONFIRM_DELETE_COURSE = (
    "⚠️ دورهٔ «{title}» حذف شود؟\n"
    "تاریخچهٔ جلسات این دوره پاک می‌شود (پرداخت‌ها حفظ می‌شوند). این کار برگشت‌پذیر نیست."
)
COURSE_DELETED = "🗑 دوره حذف شد."

# --- attendance (session grid) ---
ATTEND_TITLE = "✅ ثبت حضور و غیاب"
ATTEND_PICK_COURSE = "دوره را انتخاب کن:"
ATTEND_NO_ACTIVE = "دورهٔ فعالی برای ثبت حضور وجود ندارد."
ASK_ATTEND_DATE = "تاریخ جلسه را به‌صورت شمسی بفرست (نمونه: 1405/04/28):"
ASK_ATTEND_OUTCOME = "وضعیت این جلسه را انتخاب کن:"
ASK_ATTEND_NOTE = "توضیح این جلسه را بفرست (بعد وضعیت را انتخاب کن):"
ATTEND_SAVED = "🟢 حضور و غیاب ثبت شد."
ATTEND_FUTURE = "⏳ این جلسه هنوز فرا نرسیده است؛ پس از رسیدن تاریخ می‌توانی وضعیت را ثبت کنی."
ATTEND_DAY_TITLE = (
    "📅 حضور و غیاب — {date} ({weekday})\n"
    "روی هر ورزشکار بزن تا وضعیت جلسهٔ آن روزش ثبت شود 👇"
)
NO_SESSIONS_DAY = "این روز جلسه‌ای در برنامه نیست."
PREV_DAY = "◀️ روز قبل"
TODAY = "📅 امروز"
NEXT_DAY = "روز بعد ▶️"
BTN_ALL_COURSES = "📚 همهٔ دوره‌ها"
BTN_BACK_TO_DAY = "🔙 بازگشت به روز"
BTN_MOVE_SESSION = "🔀 جایگزین"
ASK_MOVE_DATE = (
    "تاریخ جدید این جلسه را به‌صورت شمسی بفرست (نمونه: 1405/05/20):\n"
    "جلسه از تاریخ فعلی حذف و به تاریخ جدید منتقل می‌شود."
)
MOVED_OK = "🔀 جلسه به {date} منتقل شد."

# --- weekly timetable ---
TIMETABLE_TITLE = "🗓 برنامهٔ هفتگی کلاس‌ها"
TIMETABLE_HINT = "روی هر روز بزن تا کلاس‌هایش را جدولی ببینی 👇"
TIMETABLE_EMPTY = "هنوز دورهٔ فعالی با روز کلاس ثبت نشده است."
TIMETABLE_DAY_EMPTY = "— کلاسی نیست"
TIMETABLE_NO_TIME = "بدون ساعت"
TIMETABLE_COUNT = "{n} کلاس"
TIMETABLE_DAY_TITLE = "🗓 کلاس‌های {day}"
TIMETABLE_DAY_HINT = "ساعت · ورزشکار · کلاس — روی هر ردیف بزن تا پروفایل ورزشکار باز شود 👇"
TIMETABLE_DAY_TRUNCATED = "{shown} کلاس اول از {total} کلاس این روز نمایش داده شده است."

# --- contact links ---
CONTACTS_TITLE = "📞 راه‌های ارتباطی"
CONTACTS_HINT = "روی هر مورد بزن تا متن، آدرس، ترتیب یا فعال‌بودنش را عوض کنی 👇"
LABEL_LINK_URL = "آدرس"
BTN_EDIT_LINK_LABEL = "✏️ متن"
BTN_EDIT_LINK_URL = "🔗 آدرس"
BTN_LINK_ON = "🟢 فعال کن"
BTN_LINK_OFF = "⚪ غیرفعال کن"
BTN_MOVE_UP = "⬆️ بالاتر"
BTN_MOVE_DOWN = "⬇️ پایین‌تر"
ASK_LINK_LABEL = "متن جدید این دکمه را بفرست:\nمتن فعلی: {current}"
ASK_LINK_URL = (
    "آدرس جدید را بفرست:\n"
    "نمونه: https://t.me/user · tel:09121234567 · mailto:name@mail.com\n"
    "آدرس فعلی: {current}"
)
LINK_SAVED = "🟢 ذخیره شد."
GRID_HINT = "روی هر ردیف بزن تا وضعیت آن جلسه ثبت شود 👇"
BTN_EXTRA_SESSION = "➕ جلسهٔ خارج از برنامه"
BTN_ADD_NOTE = "📝 افزودن توضیح"
BTN_BACK_TO_GRID = "🔙 بازگشت به جدول"
SLOT_TITLE = "📅 جلسهٔ {weekday} — {date}"
SLOT_CURRENT = "وضعیت فعلی"
SLOT_PENDING = "⏳ در انتظار"
SLOT_NOTE = "توضیح"
SLOT_STAGED_NOTE = "📝 توضیح آماده: {note}"

# --- session grid: weekly pattern ---
ASK_COURSE_WEEKDAYS = "روزهای کلاس را انتخاب کن، سپس «✅ تأیید» را بزن:"
BTN_WEEKDAYS_DONE = "✅ تأیید روزها"
BTN_EDIT_WEEKDAYS = "🗓 روزهای کلاس"
WEEKDAYS_SAVED = "🟢 روزهای کلاس ذخیره شد."
NO_WEEKDAYS = "حداقل یک روز هفته را انتخاب کن."

# --- programs ---
PROGRAMS_TITLE = "📄 مدیریت برنامه‌ها"
PROGRAMS_HUB_HINT = (
    "برنامهٔ تغذیه، تمرینی یا ویدیوی تمرین را برای ورزشکار بفرست؛ "
    "انواع برنامه را هم از همین‌جا مدیریت کن 👇"
)
BTN_PLAN_TYPES = "🗂 انواع برنامه"
PLAN_TYPES_TITLE = "🗂 انواع برنامه"
PROGRAMS_HINT = "روی عنوان بزن تا فعال/غیرفعال شود · ✏️ ویرایش · 🗑 حذف"
BTN_NEW_PLAN_TYPE = "➕ نوع برنامه جدید"
PLAN_TYPE_SAVED = "🟢 نوع برنامه ذخیره شد."
PLAN_TYPE_DELETED = "🗑 نوع برنامه حذف شد."
PLAN_TYPE_DELETE_CONFIRM = "⚠️ نوع برنامهٔ «{title}» حذف شود؟"
BTN_ASSIGN_PLAN = "📎 ارسال برنامه به ورزشکار"
ASK_PICK_STUDENT = (
    "📎 ارسال برنامه — ورزشکار را انتخاب کن، یا نامش را بفرست تا پیدایش کنم "
    "(🌐 غیرحضوری‌ها بالاترند):"
)
PICK_STUDENT_RESULTS = "نتیجهٔ جست‌وجوی «{query}» — ورزشکار را انتخاب کن:"
PICK_STUDENT_NONE = "ورزشکاری با این مشخصات پیدا نشد؛ نام یا شمارهٔ دیگری بفرست:"
ASK_PLAN_TYPE_FOR = "📎 برنامه برای «{name}» — نوعش را انتخاب کن:"
ASK_PLAN_NOTE = (
    "توضیح برنامه را بفرست (اختیاری)، یا همین حالا فایل را بفرست؛ "
    "«⏭ رد کردن» برای رفتن به فایل:"
)
ASK_PLAN_FILE = "فایل برنامه را بفرست — PDF، عکس یا ویدیو؛ یا «⏭ رد کردن» برای برنامهٔ متنی:"
PLAN_FILE_EXPECTED = "⚠️ این‌جا فایل برنامه لازم است."
PLAN_EMPTY = "⚠️ برنامهٔ بدون فایل باید متن داشته باشد — متن برنامه را بفرست:"
ASK_PLAN_TYPE_TITLE = "عنوان نوع برنامه را بفرست (مثلاً «برنامه تمرینی»):"
PLAN_ASSIGNED = "🟢 برنامه برای ورزشکار ثبت و ارسال شد."
BTN_ANOTHER_PLAN = "📎 برنامهٔ دیگر برای همین ورزشکار"
PROGRAMS_OF = "📄 برنامه‌های {name}"
PROGRAMS_RESEND_HINT = "روی هر برنامه بزن تا دوباره برای ورزشکار ارسال شود · 🗑 حذف برنامه 👇"
BTN_REMOVE_PLAN = "🗑"
PLAN_REMOVE_CONFIRM = (
    "⚠️ برنامهٔ «{label}» حذف شود؟\n"
    "از «برنامه‌های من» ورزشکار هم پنهان می‌شود."
)
PLAN_REMOVED = "🗑 برنامه حذف شد."
NO_PROGRAMS_YET = "هنوز برنامه‌ای برایش نفرستاده‌ای."
PLAN_RESENT = "🟢 برنامه دوباره برای ورزشکار ارسال شد."

# --- payments ---
PAYMENTS_TITLE = "💳 مدیریت پرداخت‌ها"
PAYMENTS_OWING = (
    "🔴 {count} دوره هنوز بدهی دارد — مجموع {total}\n"
    "روی هر مورد بزن تا پرداختش را ببینی یا ثبت کنی 👇"
)
PAYMENTS_OWING_MORE = "(فقط ۳۰ مورد بزرگ‌تر نمایش داده می‌شود؛ {n} مورد دیگر هم هست.)"
PAYMENTS_ALL_SETTLED = "🟢 همهٔ دوره‌ها تسویه‌اند."
PAYMENTS_OF = "💳 پرداخت‌های {name}"
COURSE_OWES = "🔴 مانده {amount}"
COURSE_SETTLED = "🟢 تسویه"
BTN_NEW_PAYMENT = "➕ ثبت پرداخت"
ASK_PAYMENT_AMOUNT = "مبلغ پرداخت به تومان را بفرست (برای اصلاح، عدد منفی):"
ASK_PAYMENT_DATE = "تاریخ پرداخت را به‌صورت شمسی بفرست (نمونه: 1405/04/28):"
ASK_PAYMENT_KIND = "بابت چه چیزی؟"
ASK_PAYMENT_NOTE = "یادداشت (اختیاری) را بفرست یا «⏭ رد کردن»:"
PAYMENT_SAVED = "🟢 پرداخت ثبت شد."
KIND_TUITION = "شهریه"
KIND_GYM_FEE = "ورودی باشگاه"
KIND_OTHER = "سایر"
LABEL_TOTAL_DUE = "مجموع بدهی"
LABEL_PAID = "پرداخت‌شده"
LABEL_OUTSTANDING = "باقی‌مانده"

# --- notifications ---
NOTIFY_TITLE = "🔔 اعلان‌ها"
BTN_BROADCAST = "📢 پیام همگانی"
ASK_BROADCAST = "متن پیام همگانی را بفرست (به همهٔ ورزشکاران فعال ارسال می‌شود):"
BROADCAST_CONFIRM = "این پیام برای {count} ورزشکار ارسال شود؟"
BROADCAST_QUEUED = "🟢 پیام برای ارسال ثبت شد ({count} گیرنده)."
BTN_LOW_SESSIONS = "⚠️ یادآوری جلسات کم"
LOW_SESSIONS_DONE = "🟢 یادآوری‌ها برای دوره‌های کم‌جلسه ارسال شد ({count})."

# --- start menu (text + poster) ---
START_TITLE = "🖼 متن و پوستر منوی استارت"
START_HINT = "متن خوش‌آمد یا پوستر منوی استارت را اینجا تنظیم کن:"
BTN_EDIT_START_TEXT = "✏️ ویرایش متن استارت"
BTN_SET_POSTER = "🖼 تنظیم/تغییر پوستر"
BTN_CLEAR_POSTER = "🗑 حذف پوستر"
ASK_START_TEXT = "متن تازهٔ منوی استارت را بفرست:"
ASK_POSTER = "یک عکس بفرست تا پوستر منوی استارت شود:"
START_TEXT_SAVED = "🟢 متن استارت ذخیره شد."
POSTER_SAVED = "🟢 پوستر استارت ثبت شد."
POSTER_CLEARED = "🟢 پوستر استارت حذف شد."
NOT_A_PHOTO = "لطفاً یک «عکس» بفرست (نه فایل یا متن)."

# --- settings ---
SETTINGS_TITLE = "⚙️ تنظیمات"
SETTINGS_HINT = (
    "یک مورد را برای ویرایش انتخاب کن؛ موارد 🟢/⚪ با یک لمس روشن و خاموش می‌شوند:"
)
ASK_SETTING_VALUE = "مقدار تازه را بفرست:"
SETTING_SAVED = "🟢 تنظیمات ذخیره شد."
SETTING_NEEDS_TEXT = "⚠️ این‌جا فقط متن ذخیره می‌شود."
SETTING_NEEDS_NUMBER = "⚠️ این مقدار باید یک عدد باشد (مثلاً 2)."
SETTING_NEEDS_LINK = "⚠️ این مقدار باید یک لینک کامل باشد که با https:// شروع شود."
SETTING_ON = "🟢 {label}: روشن"
SETTING_OFF = "⚪ {label}: خاموش"
SETTINGS_LABELS = {
    "coach_display_name": "نام مربی",
    "card_number": "شماره کارت",
    "main_intro_message": "پیام خوش‌آمد",
    "registration_contact_message": "متن ثبت‌نام کلاس",
    "plan_order_message": "متن سفارش برنامه",
    "contact_intro_message": "متن راه‌های ارتباطی",
    "course_end_message": "پیام پایان دوره",
    "order_title": "عنوان صفحهٔ سفارش دوره ({فصل} = فصل همان روز)",
    "order_text": "متن صفحهٔ سفارش دوره",
    "signup_url": "لینک سفارش برنامه (خالی = صفحهٔ سفارش پنل)",
    "default_allowed_absence": "غیبت مجاز پیش‌فرض",
    "low_session_threshold": "آستانه هشدار جلسات کم",
    "notify_on_attendance": "اعلان خودکار حضور",
    "check_in_days": "فاصلهٔ گزارش‌های ماهانه (روز)",
    "check_in_remind": "یادآوری گزارش ماهانه به ورزشکاران در ربات",
    "web_registration_open": "ثبت‌نام ورزشکار در پنل وب",
    "food_library_follow": "افزودن خودکار غذاهای تازهٔ مانکن به بانک غذا",
}
