"""Persian strings for forms sent by the coach's website, their orders and the bot link."""

NOT_FOUND = "ثبت‌نام پیدا نشد"
NO_NAME = "بدون نام (فرم سایت)"
METHOD = "کارت‌به‌کارت"

# --- follow-ups for the coach ---
FOLLOW_NEW = "ثبت‌نام تازه از سایت: {form}"
FOLLOW_LEAD = "درخواست تماس از سایت: {form}"
FOLLOW_MATCH = "فرم سایت با شمارهٔ این ورزشکار آمده: {form}. در «ثبت‌نام‌های سایت» تأییدش کن."
FOLLOW_UNSEEN = "حساب ساخته شد ولی نام کاربری و گذرواژه به دست ورزشکار نرسید؛ دسترسی بده."
FOLLOW_LINK = "نتوانست رباتش را خودکار به حساب ثبت‌نام سایت وصل کند؛ دو پرونده را بررسی کن."
FOLLOW_WRITE = "پرداخت تأیید شد: «{product}» را آماده کن."
ARRIVED = "🌐 {what}\n{name}\n{detail}\n\nدر پنل، «{where}» را باز کن."
ARRIVED_LEAD, ARRIVED_NEW = "درخواست تماس از سایت", "ثبت‌نام تازه از سایت"
ARRIVED_MATCH = "فرم سایت از شمارهٔ یک ورزشکار"
ARRIVED_ORDER = "سفارش تازه در پنل"
IN_LEADS, IN_LIST = "پیگیری‌ها", "ثبت‌نام‌های سایت"
RECEIPT_ARRIVED = (
    "🧾 رسید تازه\n{name}\n{product}\n{amount:,} تومان\n\n"
    "برای تأیید، «مالی» را در پنل باز کن."
)

# --- messages to the student ---
ACCEPTED = (
    "ثبت‌نامت تأیید شد ✅\nسفارش: {product}\nمبلغ: {amount:,} تومان\n\n"
    "رسید واریز را از «پرداخت‌ها» در پنل بفرست."
)
REJECTED = "رسید «{product}» تأیید نشد ❌\nدلیل: {reason}\n\nمی‌توانی از پنل رسید تازه بفرستی."

# --- rules ---
ALREADY_CONFIRMED = "این ثبت‌نام از قبل به یک ورزشکار وصل است"
CANNOT_JOIN = "این حساب از این فرم ساخته نشده؛ از این‌جا با پروندهٔ دیگری یکی نمی‌شود"
JOIN_STUDENT = "فقط به پروندهٔ یک ورزشکار وصل می‌شود"
LEAD_ONLY = "این فرم فقط درخواست تماس است؛ از «پیگیری‌ها» دنبالش کن"
NEEDS_PERSON = "اول ثبت‌نام را به ورزشکار وصل کن"
NOT_REVIEWABLE = "این سفارش در وضعیتی نیست که بررسی شود"
NO_RECEIPT_NOW = "برای این سفارش رسید لازم نیست"
RECEIPT_MISSING = "رسید پیدا نشد"
REASON_REQUIRED = "دلیل رد شدن را بنویس"
AMOUNT_REQUIRED = "مبلغ پرداخت باید بیشتر از صفر باشد"
THROTTLED = "درخواست‌ها زیاد شد؛ کمی بعد دوباره بفرست"

ORDER_STATUS = {
    "FREE": "رایگان", "PENDING": "منتظر رسید", "RECEIPT_SENT": "منتظر بررسی",
    "APPROVED": "تأیید شد", "REJECTED": "رد شد", "CANCELLED": "لغو شد",
}

INVALID_PHONE = "شمارهٔ نامعتبر در فرم"

# --- products, questions and orders in the panel ---
PANEL_FORM = "سفارش در پنل"
FOLLOW_ORDER = "سفارش تازه در پنل: «{product}»"
ITEM_NOT_FOUND = "این مورد پیدا نشد"
PRODUCT_GONE = "این دوره دیگر فروخته نمی‌شود"
TITLE_REQUIRED = "عنوان را بنویس"
TITLE_TAKEN = "دورهٔ دیگری با همین عنوان هست"
PRICE_REQUIRED = "قیمت باید بیشتر از صفر باشد"
OPTIONS_REQUIRED = "دست‌کم دو گزینه بنویس"
ANSWER_REQUIRED = "به «{label}» جواب بده"
ANSWER_INVALID = "جواب «{label}» از گزینه‌ها نیست"
ORDER_OPEN = "برای این دوره یک سفارش باز داری؛ رسید همان را بفرست یا لغوش کن"
CANNOT_CANCEL = "این سفارش دیگر لغو نمی‌شود"
NO_PHOTOS_NOW = "برای این سفارش عکس نمی‌شود فرستاد"

# --- the bot link ---
ASK = (
    "🔗 اتصال به حساب ثبت‌نام\n\n"
    "نام: {name}\n"
    "نام کاربری: {username}\n\n"
    "این حساب همین حالا با فرم سایت ساخته شده. فقط اگر خودت فرم را پر کرده‌ای وصلش کن."
)
CONFIRM = "✅ حساب منه، وصل کن"
REFUSE = "❌ مال من نیست"
LINKED = "✅ وصل شد. برنامه‌ها و پیام‌هایت از این به بعد همین‌جا هم می‌رسد. برای شروع /start را بزن."
REFUSED = "اتصال انجام نشد. اگر این حساب مال تو نبود، کاری لازم نیست."
EXPIRED = "این لینک منقضی شده یا قبلاً استفاده شده است. از مربی کمک بگیر."
STAFF = "این حساب، حساب مربی است و به حساب ورزشکار وصل نمی‌شود."
NEEDS_COACH = "تو از قبل پرونده داری و دو حساب خودکار یکی نمی‌شوند. به مربی خبر دادیم تا بررسی کند."
