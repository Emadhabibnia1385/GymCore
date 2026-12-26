"""Words about a student's payments: what is owed, the receipt, and the next period's price."""

STATUS = {"WAITING": "منتظر بررسی", "APPROVED": "تأیید شد", "REJECTED": "رد شد"}
NEXT_PERIOD = "دورهٔ بعد"

# --- to the coach ---
ARRIVED = (
    "🧾 رسید واریز تازه\n{name}\n{title}\n{amount:,} تومان\n\n"
    "برای تأیید، «مالی» را در پنل باز کن."
)

# --- to the student ---
REJECTED = (
    "رسید {amount:,} تومانی «{title}» تأیید نشد ❌\nدلیل: {reason}\n\n"
    "از «پرداخت‌ها» در پنل رسید تازه بفرست."
)
APPROVED = "واریزت تأیید شد ✅\n{title}\nمبلغ: {amount:,} تومان"
RENEWED = "\nدورهٔ تازه‌ات از {start} شروع می‌شود 🟢"
OWES = "سلام {name} 👋\nاز «{title}» {amount:,} تومان مانده است."
NEXT_PRICE = "سلام {name} 👋\nمبلغ دورهٔ بعدی «{title}» {amount:,} تومان است."
ENDS_ON = "\nدورهٔ فعلی‌ات {date} تمام می‌شود."
CARD = "\n\n💳 شمارهٔ کارت:\n{card}"
SEND_RECEIPT = "\nبعد از واریز، عکس رسید را از «پرداخت‌ها» در پنل بفرست."

# --- rules ---
AMOUNT = "مبلغ واریز را بنویس"
NOT_FOUND = "این رسید پیدا نشد"
NOT_YOURS = "این دوره پیدا نشد"
NOTHING_OWED = "این دوره تسویه است"
NO_NEXT_PRICE = "مربی هنوز مبلغ دورهٔ بعد را اعلام نکرده است"
ALREADY_WAITING = "رسید قبلی‌ات برای همین مورد هنوز بررسی نشده است"
REVIEWED = "این رسید قبلاً بررسی شده است"
REASON = "دلیل رد شدن را بنویس"
FILE_MISSING = "عکس رسید پیدا نشد"
NO_BOT = "این ورزشکار ربات را استارت نکرده؛ پیام به او نمی‌رسد و باید خودت خبر بدهی"
TOLD_TODAY = "امروز یک بار یادآوری فرستاده شده است"
METHOD = "کارت‌به‌کارت (رسید پنل)"
