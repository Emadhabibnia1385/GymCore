"""What the platform says: to its owner about coaches, and to a coach about their subscription."""

NOT_OWNER = "این بخش فقط برای صاحب پلتفرم است"
NOT_HERE = "این بخش برای این پنل فعال نیست"
NO_PANEL = "پنلی با این نشانی وجود ندارد"
PANEL_CLOSED = "این پنل فعلاً در دسترس نیست"
SUSPENDED = "این پنل موقتاً بسته شده است. برای پیگیری با پشتیبانی تماس بگیر."
CLOSED_COACH = "اشتراکت تمام شده و پنل بسته است. همهٔ داده‌ها سر جایش است؛ با تمدید دوباره باز می‌شود."
READ_ONLY = "اشتراکت تمام شده؛ همه‌چیز را می‌بینی ولی تا تمدید، تغییری ثبت نمی‌شود."
READ_ONLY_BOT = f"⏳ {READ_ONLY}\n\nبرای تمدید، «اشتراک من» را در پنل وب باز کن:\n{{url}}"

COACH_NAME = "نام مربی را بنویس"
BAD_PHONE = "شمارهٔ موبایل درست نیست"
BAD_SLUG = "نشانی ۳ تا ۳۰ نویسه باشد: حروف کوچک انگلیسی، عدد و خط تیره، و با حرف شروع شود"
RESERVED_SLUG = "این نشانی برای خود پلتفرم کنار گذاشته شده؛ یکی دیگر انتخاب کن"
TAKEN_SLUG = "این نشانی قبلاً گرفته شده"
COACH_NOT_FOUND = "این مربی پیدا نشد"
BUILD_FAILED = "مربی ثبت شد ولی ساخت پنلش کامل نشد. «ساخت دوباره» را بزن."
NOT_READY = "پنل این مربی هنوز ساخته نشده"
NEED_REASON = "دلیلش را بنویس؛ در سابقه می‌ماند"
BAD_DAYS = "تعداد روز باید بین ۱ تا ۷۳۰ باشد"

BAD_INVITE = "این لینک معتبر نیست یا قبلاً استفاده شده. از پشتیبانی یک لینک تازه بخواه."

PLAN_NOT_FOUND = "این پلن پیدا نشد"
PLAN_CLOSED = "این پلن دیگر فروخته نمی‌شود"
PLAN_TITLE = "نام پلن را بنویس"
PLAN_PRICE = "قیمت باید عددی از ۰ تا ۱۰ میلیارد تومان باشد"
PLAN_ATHLETES = "سقف ورزشکار باید حداقل ۱ باشد"
SALES_CLOSED = "خرید و تمدید فعلاً بسته است؛ با پشتیبانی تماس بگیر"
ALREADY_WAITING = "یک پرداختت منتظر بررسی است؛ بعد از جوابش می‌توانی دوباره بخری"
PAYMENT_NOT_FOUND = "این پرداخت پیدا نشد"
ALREADY_DECIDED = "به این پرداخت قبلاً جواب داده شده"
FILE_MISSING = "فایل این رسید پیدا نشد"
REFERENCE_USED = "این شمارهٔ پیگیری قبلاً ثبت شده"
BAD_AMOUNT = "مبلغ درست نیست"
BAD_SETTING = "مقدار «{name}» درست نیست"

BAD_TOKEN = "این توکن درست نیست. همان متنی را که BotFather داده کامل کپی کن."
TOKEN_REFUSED = "{platform} این توکن را قبول نکرد. شاید باطل شده؛ از BotFather توکن تازه بگیر."
TOKEN_UNREACHABLE = "{platform} الان جواب نمی‌دهد. توکن ذخیره نشد؛ چند دقیقهٔ دیگر دوباره امتحان کن."
TOKEN_USED = "این ربات به پنل دیگری وصل است. برای هر پنل یک ربات جدا بساز."
BAD_HOST = "دامنه درست نیست. مثل panel.example.com بنویس، بدون https و بدون /"
HOST_OURS = "این دامنه مال خود پلتفرم است؛ دامنهٔ خودت را بنویس"
HOST_USED = "این دامنه به پنل دیگری وصل است"
NO_HOST = "هنوز دامنه‌ای ثبت نکرده‌ای"

PLATFORM_NAMES = {"TELEGRAM": "تلگرام", "BALE": "بله"}
SETTING_NAMES = {
    "trial_days": "روزهای آزمایشی", "grace_days": "مهلت بعد از پایان",
    "close_days": "روزهای فقط‌خواندنی", "card_number": "شمارهٔ کارت",
    "card_name": "نام صاحب کارت", "support": "راه تماس پشتیبانی", "sales_open": "فروش",
}

TRIAL_TITLE = "دورهٔ آزمایشی"
GIFT_TITLE = "هدیهٔ پشتیبانی"

# The history of an account.
E_CREATED = "مربی اضافه شد؛ {days} روز آزمایشی"
E_EDITED = "مشخصات مربی عوض شد"
E_SLUG = "نشانی از {old} به {new} تغییر کرد"
E_SUSPENDED = "پنل بسته شد: {reason}"
E_RESUMED = "پنل دوباره باز شد"
E_GIFT = "{days} روز اضافه شد: {reason}"
E_INVITE = "لینک ورود تازه ساخته شد"
E_JOINED = "مربی نام کاربری و گذرواژه‌اش را ساخت"
E_SENT = "رسید پرداخت برای «{title}» فرستاده شد"
E_APPROVED = "پرداخت «{title}» تأیید شد؛ تا {until}"
E_REJECTED = "پرداخت «{title}» رد شد: {reason}"
E_BOT_SET = "ربات {platform} وصل شد: @{username}"
E_BOT_OFF = "ربات {platform} جدا شد"
E_DOMAIN = "دامنهٔ {host} ثبت شد"
E_DOMAIN_OK = "دامنهٔ {host} تأیید شد"
E_DOMAIN_OFF = "دامنهٔ {host} برداشته شد"

# To the owner's bot, and to the coach's.
OWNER_NEW_PAYMENT = "💳 {name} رسید «{title}» را فرستاد ({amount:,} تومان). در «مربی‌ها» بررسی‌اش کن."
COACH_APPROVED = "✅ پرداختت تأیید شد. اشتراک «{title}» تا {until} فعال است."
COACH_REJECTED = "پرداخت «{title}» تأیید نشد.\nدلیل: {reason}\nاز «اشتراک من» دوباره بفرست."
WARN_BEFORE = (
    "⏳ اشتراک GymCore تا {until} فعال است ({days} روز دیگر). از «اشتراک من» تمدیدش کن:\n{url}"
)
WARN_LAST = "⏳ امروز آخرین روز اشتراک توست. از «اشتراک من» تمدیدش کن:\n{url}"
WARN_GRACE = (
    "⚠️ اشتراکت تمام شد. تا {until} همه‌چیز مثل قبل کار می‌کند؛ بعد از آن پنل فقط‌خواندنی می‌شود."
    "\nتمدید:\n{url}"
)
WARN_READ_ONLY = (
    "🔒 پنلت حالا فقط‌خواندنی است. داده‌هایت سر جایش است و با تمدید همه‌چیز باز می‌شود:\n{url}"
)
