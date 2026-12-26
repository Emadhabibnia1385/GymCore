"""Persian words of the program templates, and the ready-made ones a coach can start from.

The samples are ordinary full-body and upper/lower splits; names are those of the exercise bank
(`migrations/seed/exercises.csv`), and the coach changes whatever they like.
"""

NOT_FOUND = "این قالب پیدا نشد"
TITLE = "برای قالب یک نام بنویس"
TAKEN = "قالبی با این نام هست؛ نام دیگری بنویس یا به همان اضافه کن"
EMPTY = "این برنامه هنوز حرکتی ندارد"
TOO_MANY_DAYS = "هر قالب حداکثر {n} روز دارد"
NO_DAY = "این روز در قالب نیست"

SAVED = "در قالب‌ها ذخیره شد ✅"
DELETED = "قالب حذف شد؛ برنامه‌هایی که از رویش ساخته‌ای می‌مانند."
USED = "{n} پیش‌نویس برای {name} ساخته شد. نگاهشان کن، وزن‌ها را بنویس و بفرست."
MISSING = "\nاین حرکت‌ها در بانک نبودند و جا افتادند: {names}"

WARM_UP = [("Jumping Jack", "۳ دقیقه"), ("Arm Circles", "۱ دقیقه")]
# (title, for whom, [(day, [(exercise, sets, reps, rest)], [core exercise, sets, reps, rest])])
SAMPLES = [
    ("شروع بدنسازی، ۳ روز در هفته", "تازه‌کار سالم، در باشگاه. بین دو روز تمرین یک روز استراحت.", [
        ("روز ۱: تمام بدن", [
            ("Dumbbell Goblet Squat", "3", "12-10", "90"),
            ("Dumbbell Bench Press", "3", "12-10", "90"),
            ("Cable Seated Row", "3", "12-10", "90"),
            ("Dumbbell Lateral Raise", "2", "15", "60")],
         [("Front Plank", "3", "۳۰ ثانیه", "45")]),
        ("روز ۲: تمام بدن", [
            ("Dumbbell Romanian Deadlift", "3", "12-10", "90"),
            ("Cable Pulldown", "3", "12-10", "90"),
            ("Dumbbell Incline Bench Press", "3", "12-10", "90"),
            ("Dumbbell Biceps Curl", "2", "12", "60")],
         [("Dead Bug", "3", "هر طرف ۱۰", "45")]),
        ("روز ۳: تمام بدن", [
            ("Dumbbell Lunge", "3", "هر پا ۱۰", "90"),
            ("Push Up", "3", "تا دو تکرار مانده به ناتوانی", "90"),
            ("Dumbbell Bent Over Row", "3", "12-10", "90"),
            ("Cable Pushdown", "2", "12", "60")],
         [("Side Plank", "3", "هر طرف ۲۰ ثانیه", "45")]),
    ]),
    ("حجم، ۴ روز بالاتنه و پایین‌تنه", "کسی که دست‌کم شش ماه تمرین منظم داشته.", [
        ("روز ۱: بالاتنه", [
            ("Barbell Bench Press", "4", "8-6", "120"),
            ("Barbell Bent Over Row", "4", "8-6", "120"),
            ("Dumbbell Incline Bench Press", "3", "10-8", "90"),
            ("Cable Pulldown", "3", "10-8", "90"),
            ("Dumbbell Lateral Raise", "3", "15-12", "60")], []),
        ("روز ۲: پایین‌تنه", [
            ("Barbell Squat", "4", "8-6", "150"),
            ("Barbell Romanian Deadlift", "3", "10-8", "120"),
            ("Dumbbell Lunge", "3", "هر پا ۱۰", "90"),
            ("Standing Calf Raise", "4", "15-12", "60")],
         [("Front Plank", "3", "۴۵ ثانیه", "45")]),
        ("روز ۳: بالاتنه", [
            ("Dumbbell Bench Press", "4", "12-10", "90"),
            ("Cable Seated Row", "4", "12-10", "90"),
            ("Dumbbell Lateral Raise", "3", "15-12", "60"),
            ("Dumbbell Biceps Curl", "3", "12-10", "60"),
            ("Cable Pushdown", "3", "12-10", "60")], []),
        ("روز ۴: پایین‌تنه", [
            ("Barbell Hip Thrust", "4", "10-8", "120"),
            ("Dumbbell Goblet Squat", "3", "12-10", "90"),
            ("Dumbbell Romanian Deadlift", "3", "12-10", "90"),
            ("Standing Calf Raise", "4", "15-12", "60")],
         [("Side Plank", "3", "هر طرف ۳۰ ثانیه", "45")]),
    ]),
    ("تمرین در خانه بدون وسیله، ۳ روز", "کسی که به باشگاه نمی‌رود؛ فقط وزن بدن.", [
        ("روز ۱: پا و میان‌تنه", [
            ("Air Squat", "4", "15", "60"), ("Walking Lunge", "3", "هر پا ۱۰", "60"),
            ("Bodyweight Standing Calf Raise", "3", "20", "45")],
         [("Front Plank", "3", "۳۰ ثانیه", "45"), ("Bird Dog", "3", "هر طرف ۱۰", "45")]),
        ("روز ۲: بالاتنه", [
            ("Push Up", "4", "تا دو تکرار مانده به ناتوانی", "90"),
            ("Superman", "3", "15", "45")],
         [("Side Plank", "3", "هر طرف ۲۰ ثانیه", "45"), ("Dead Bug", "3", "هر طرف ۱۰", "45")]),
        ("روز ۳: تمام بدن و نفس", [
            ("Air Squat", "3", "20", "45"), ("Push Up", "3", "10", "45"),
            ("Mountain Climber", "3", "۳۰ ثانیه", "45"), ("Burpee", "3", "8", "90")], []),
    ]),
]
