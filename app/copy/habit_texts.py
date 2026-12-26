"""Words of the daily habits and the challenges."""

# kind: (title, unit, the target offered first, the most a day can hold)
PRESETS = {
    "WATER": ("نوشیدن آب", "لیوان", 8, 30),
    "STEPS": ("قدم", "قدم", 8000, 100_000),
    "STRETCH": ("کشش و نرمش", "دقیقه", 10, 300),
    "WALK": ("پیاده‌روی", "دقیقه", 30, 600),
}
CUSTOM_MOST = 1000

OFF = "عادت روزانه و چالش هنوز روشن نشده است"
NOT_FOUND = "این عادت پیدا نشد"
TITLE = "نام عادت را بنویس"
TARGET = "هدف روزانه عددی از ۱ تا {n} باشد"
AMOUNT = "مقدار بین ۰ تا {n} باشد"
SAME = "این عادت را همین حالا داری"
TOO_MANY = "حداکثر {n} عادت هم‌زمان؛ یکی را کنار بگذار"
BY_COACH = "این عادت را مربی گذاشته است؛ برای برداشتنش به او بگو"
DAY = "فقط امروز و دیروز را می‌توانی ثبت کنی"

CHALLENGE_NOT_FOUND = "این چالش پیدا نشد"
CHALLENGE_TITLE = "نام چالش را بنویس"
CHALLENGE_DATES = "پایان چالش باید بعد از شروع آن و حداکثر ۱۲۰ روز باشد"
CHALLENGE_PAST = "روز پایان چالش گذشته است"
CHALLENGE_GOAL = "هدف چالش عددی از ۱ تا {n} باشد"
CHALLENGE_LOCKED = "این چالش شروع شده و عضو دارد؛ نوع امتیاز و تاریخ شروعش دیگر عوض نمی‌شود"
CHALLENGE_OVER = "این چالش تمام شده است"
NEEDS_HABIT = "برای این چالش اول عادت «{title}» را اضافه کن"

ASSIGNED = "🌱 مربی یک عادت روزانه برایت گذاشت\n{title}: {target} {unit}"
ASSIGNED_PLAIN = "🌱 مربی یک عادت روزانه برایت گذاشت\n{title}"
ADDED = "عادت اضافه شد."
REMOVED = "عادت برداشته شد."
CHALLENGE_DELETED = "چالش حذف شد."
CHALLENGE_LEFT = "از چالش بیرون آمدی."
