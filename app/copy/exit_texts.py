"""Words about a student stopping: the reasons, the question, and what the coach is told."""

REASONS = {
    "PRICE": "هزینه برایم زیاد بود",
    "TIME": "وقت یا ساعتش جور نمی‌شد",
    "RESULTS": "نتیجه‌ای که می‌خواستم نگرفتم",
    "COACHING": "از برنامه یا پیگیری راضی نبودم",
    "MOTIVATION": "انگیزه‌ام کم شد",
    "HEALTH": "بیماری یا آسیب‌دیدگی",
    "MOVED": "جابه‌جایی یا سفر",
    "OTHER_COACH": "جای دیگری ادامه می‌دهم",
    "GOAL_DONE": "به هدفم رسیدم",
    "OTHER": "دلیل دیگر",
}
# The same reasons as the coach reads and picks them.
COACH_REASONS = {
    "PRICE": "هزینه",
    "TIME": "وقت و ساعت کلاس",
    "RESULTS": "نتیجه نگرفتن",
    "COACHING": "نارضایتی از برنامه یا پیگیری",
    "MOTIVATION": "کم شدن انگیزه",
    "HEALTH": "بیماری یا آسیب",
    "MOVED": "جابه‌جایی یا سفر",
    "OTHER_COACH": "رفتن به جای دیگر",
    "GOAL_DONE": "رسیدن به هدف",
    "OTHER": "دلیل دیگر",
}

# --- to the coach ---
REQUEST_PREFIX = "درخواست لغو دوره"
REQUEST_NOTE = "درخواست لغو دوره: {title} — {reason}"
ANSWER_NOTE = "دلیل تمدید نکردن: {title} — {reason}"
COACH_NOTE = "دلیل پایان زودتر دوره: {title} — {reason}"
ARRIVED = (
    "🔴 درخواست لغو دوره\n{name}\n{title}\nدلیل: {reason}\n\n"
    "دوره هنوز باز است؛ با او صحبت کن و بعد تصمیم بگیر."
)

# --- the bots ---
BTN_CANCEL = "✋ لغو یا توقف دوره"
BTN_WHY = "💬 چرا تمدید نکردم؟"
ASK_CANCEL = (
    "می‌خواهی «{title}» را متوقف کنی؟\n\n"
    "دلیلش را بزن تا به مربی برسد. دوره همین حالا بسته نمی‌شود؛ مربی با تو هماهنگ می‌کند."
)
ASK_WHY = "«{title}» تمام شد و هنوز تمدید نکرده‌ای. دلیلش چیست؟ جوابت به بهتر شدن کار کمک می‌کند 🌱"
THANKS_CANCEL = "درخواستت به مربی رسید ✅\nبه‌زودی با تو هماهنگ می‌کند."
THANKS_WHY = "ممنون که گفتی 🌱"
ASK_COACH = "دوره بسته شد و هنوز جلسه یا مهلت داشت. دلیلش چه بود؟"
SAVED_COACH = "دلیل ثبت شد ✅"

# --- rules ---
NOT_YOURS = "این دوره پیدا نشد"
NOT_FOUND = "این درخواست پیدا نشد"
ALREADY = "جوابت برای این دوره قبلاً ثبت شده است"
NOT_NOW = "برای این دوره لازم نیست چیزی ثبت کنی"
