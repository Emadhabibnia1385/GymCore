<p align="center"><b>English</b> · <a href="README.fa.md">فارسی</a></p>

<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="GymCore — run the whole gym from the chat your students already use. Telegram, Bale and a web panel, with the session grid drawn beside the title.">
</p>

<p align="center">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11+-B2F828?style=flat-square&labelColor=000000&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-backend-B2F828?style=flat-square&labelColor=000000&logo=fastapi&logoColor=white">
  <img alt="React 19" src="https://img.shields.io/badge/React-19-B2F828?style=flat-square&labelColor=000000&logo=react&logoColor=white">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-or%20SQLite-B2F828?style=flat-square&labelColor=000000&logo=postgresql&logoColor=white">
  <img alt="MIT license" src="https://img.shields.io/badge/license-MIT-B2F828?style=flat-square&labelColor=000000">
</p>

<p align="center">
  <img src="./assets/readme/showcase-coach.png" width="100%" alt="The GymCore coach panel: dashboard with income, expenses, debtors and today's classes; the student roster; and the finance page.">
</p>

**GymCore** is a gym-management system for **one personal coach**. Students and the coach work in the
places they already are — a **Telegram bot**, a **Bale bot** and a **web panel** — and all three sit on
one backend, one database and one set of business rules. A student who moves from Telegram to Bale
keeps their courses, programs and attendance, because the same phone number is the same person.

> Every gym makes it its own: name, logo, colour, contact links, sign-in words, food formula and website are set in the panel.
> The panel is Persian, right-to-left, light and dark, and installs as an app (PWA).

## Three ways in

| | Who | What it does |
|---|---|---|
| **Bot** (Telegram & Bale) | Students, and the coach | A glass inline menu: classes, session grid, programs, contact links. The coach's whole admin panel lives in the same bot. |
| **Coach panel** (web) | The coach | Dashboard, roster, attendance, weekly timetable, payments and monthly reports, follow-ups, sales and marketing, weekly check-ins, the program builder and exercise bank, body measurements, packages, and an AI assistant that does the panel's work by text or voice. |
| **Student panel** (web) | Students | A first page with the coach's slides, what is left of the course, today's training, the week and the weight; the course grid, programs with a daily tick list, body progress, packages, a daily-calorie calculator, one page to order a course or ask for a class, and their own payments: what they owe, the next period's price and their receipts. Live workouts, chat with the coach, habits, challenges, group classes and contracts. An AI assistant too, once the coach opens it. |

All screenshots below come from a demo gym with invented names and numbers — no real student appears anywhere in this repository.

## The coach panel

<p align="center">
  <img src="./assets/screenshots/coach-dashboard.png" width="100%" alt="Coach dashboard: income this month, expenses, net profit, debtors, today's classes with one-tap attendance, things needing action, 30-day attendance, and a year chart of income and expenses.">
</p>

The day comes first: what needs action (transfers to approve, follow-ups due, courses to renew, open leads, courses
about to end, a problem in the system), then today's classes in order of time with one-tap attendance (present · excused ·
absent · cancelled · holiday), then the month's income, expenses and net profit, each beside **the same days of last
month**, and who still owes.

**A new gym starts with a list, not with zeros.** Until it is done or closed, the first page shows what is left before
the first student can use the panel: name and logo, the coach's own contacts, the card number, a class, a student and
a course. Each step ticks itself from what is really there.

<p align="center">
  <img src="./assets/screenshots/coach-students.png" width="100%" alt="The student roster as a table with sessions left, course progress and debt, filtered by online, in person, active, ending, finished and debtors.">
</p>

The roster, with search and filters: online, in person, active, ending soon, finished, no course, debtors. Each
row shows sessions left (days left for an online student), progress and what the student owes.

<p align="center">
  <img src="./assets/screenshots/coach-student.png" width="100%" alt="A student's profile: sessions left, attendance rate, paid amount, member since, contact details, current course and an activity timeline of payments, notes, programs and attendance.">
</p>

Everything about one student in one place — course, money, programs, notes — and one tap into the session grid.

**Online students get a course too.** It has no sessions or attendance: it runs from one date to another (1, 2, 3, 6
or 12 months, or any end date), takes its fee and the first payment in the same form, shows the days left, and closes
by itself when it ends. Later payments are recorded from the student's profile.

<table>
  <tr>
    <td width="50%"><img src="./assets/screenshots/coach-timetable.png" alt="Weekly timetable: every class of the week, by day and hour, colour-coded by class type."><br><sub><b>Weekly timetable</b> — built from the active courses' weekly patterns, so it always matches the grids.</sub></td>
    <td width="50%"><img src="./assets/screenshots/coach-course.png" alt="A course's session grid: one tile per session with its date and outcome, plus course terms and status actions."><br><sub><b>Session grid</b> — the coach's paper attendance table, one tile per session.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="./assets/screenshots/coach-attendance.png" alt="Attendance page: the day's classes with outcome buttons."><br><sub><b>Attendance</b> — record a whole day without opening a single course.</sub></td>
    <td width="50%"><img src="./assets/screenshots/coach-finance.png" alt="Finance page: income, expenses, net, debtors and the period's expenses, with month, year and custom-range filters."><br><sub><b>Finance</b> — who owes, the month's expenses, any period you choose.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="./assets/screenshots/coach-reports.png" alt="Reports page: year totals, a chart of income and expenses by month, per-class results and attendance."><br><sub><b>Reports</b> — the year at a glance: income, costs, per-class results.</sub></td>
    <td width="50%"><img src="./assets/screenshots/coach-followups.png" alt="Follow-ups page: leads by status — new, contacted, trial, became a student, lost."><br><sub><b>Follow-ups</b> — leads by status through to «became a student».</sub></td>
  </tr>
</table>

### The money, read for the coach

«مالی» has three pages: the books, **«تحلیل»** and **«قیمت‌گذاری»**. They use only the gym's own records, and a figure
with too little behind it says so instead of guessing.

<table>
  <tr>
    <td width="50%"><img src="./assets/screenshots/coach-analysis.png" alt="Financial analysis: renewal rate, income per student, the next 30 days, break-even, a list of what to do, and charts."><br><sub><b>Analysis</b> — what is happening to the money, and what to do about it.</sub></td>
    <td width="50%"><img src="./assets/screenshots/coach-pricing.png" alt="Price advice for each class with its reasons, a monthly goal, and a price simulator."><br><sub><b>Pricing</b> — an advice for each class, with the figures it rests on.</sub></td>
  </tr>
</table>

- **Analysis**: the renewal rate, a month's income per student, what renewals should bring in the next 30 days, how many
  paying students cover the costs, debts by age, and a year of charts. **«چه کار کنم؟»** lists what needs the coach, the
  urgent first: old debts, requests to cancel, a jump in costs, courses with no next price.
- **Price advice** for each class: raise, hold, or not enough data. It weighs renewals, how many left because of the price,
  last year's price against the inflation the coach enters, and a session's share of the costs. One press sets the accepted
  price for the **next** period of the running courses that have none yet; nobody's current fee changes.
- **A goal and a simulator**: the net income the coach wants, what price or how many students it takes, and what a change of
  price does if some students leave.
- **Why students leave.** A student can ask to stop a course, with a reason, from the panel or the bots. The course stays open:
  the coach is told, sees what a settlement would be today, and either keeps them («ماند») or closes it. A student who has
  not renewed a week after the end is asked why in the panel, and the coach is asked when closing a course early.

### Payments, from the card to the books

The student pays the coach's card outside the panel (or online, once the coach connects a gateway); everything around it is in one place:

- **The student's «پرداخت‌ها» page** shows the card number to copy, what is still owed for each course, the price of the
  next period, and the receipts sent so far. They write the amount and send a picture of the receipt.
- **«مالی» opens on the transfers waiting** — for a course, or an order from the site or the panel — with the picture, the
  amount written and the amount expected. Approving records one payment; refusing sends the reason. The menu shows how many wait.
- **The next period has its own price.** Courses near their end are listed (a term in its last 7 days, or few sessions
  left); the coach sets the price before the course is over and the student is told, with the card number. The
  current course keeps its price. Approving a receipt for the next period opens it, and unused sessions move along.
- **Debtors** get a reminder with one press, at most once a day for a course.

Amounts are whole Toman. A gym that kept them in thousands (6000 for six million) is converted once with
`scripts/amounts_to_toman.py` (a trial without `--apply`; back up first).

<p align="center">
  <img src="./assets/screenshots/student-payments.png" width="100%" alt="The student's payments page: the coach's card number, the debt of a course with a button to send a receipt, the next period's price, receipts and recorded payments.">
</p>

### The assistant

The coach writes or says what they want, «mark today's attendance», «who owes me», «suggest a program for this student», and the
assistant does it in the panel. It carries the gym's name, answers nothing outside the coach's work, and learns the coach's habits from
the conversation as short notes the coach can read and delete. A deletion, a message to many people or a decision about money waits for a press on
a card that shows exactly what will happen.

Students get their own when the coach opens it. A photo of a meal becomes an estimate of its calories and macros in today's log,
against the plan the coach sent; a photo or video of a gym machine becomes the exercises to do with it, from the coach's own bank. It
reads only that student's file, and introduces the coach's courses with today's price and a button to order.

Both also answer **in the Telegram and Bale bots**: write, send a voice, or send a photo or an album. A card's yes and no come as buttons
there. With a **Gemini key** voices become text first (in the bots and with the panel's microphone); the photo itself goes to the model.

It needs the coach's own key for Claude, OpenAI or a compatible service, and for voices one from Google AI Studio, typed in «تنظیمات» →
«دستیار هوشمند» (stored encrypted, never shown again). There the coach also sets its name, their own rules, the models, and limits on how much students may ask, and sees what was used.
How it works: [docs/assistant.md](docs/assistant.md).

## Building a program

<p align="center">
  <img src="./assets/screenshots/coach-builder.png" width="100%" alt="The program builder: title and date, then warm-up, main, core and cardio sections with each exercise's sets, reps, intensity, tempo and rest.">
</p>

The coach writes a training program inside the panel, on a page of its own:

- **Four sections** — warm-up, main, core and cardio — with sets, reps, intensity, weight, tempo and rest per
  row, supersets, 1RM and a note for each exercise. A program can be copied to another student.
- **One row per student** — the list shows each student once; opening one shows all of their programs.
- **Exercise bank** — every exercise with its picture or animated GIF; upload one, or a whole folder at once
  (the file name becomes the exercise name). Lists and pickers show a small still picture, so they stay quick on a slow line. `migrations/seed/exercises.csv` lists 3399 exercises of
  [liftmanual.com](https://liftmanual.com), used with the site's permission; `scripts/import_exercises.py` adds those the bank
  lacks (`--pictures DIR` for their pictures, which are not in this repository; `--apply` to write). Each exercise has its
  muscles and equipment: two boxes narrow the bank, and the builder's search, to «triceps» or «without a machine». The
  same script fills those groups in, and with `--moving` replaces a still picture by the list's moving one.
- **One press sends it**: it opens on the student's programs page and goes to their Telegram and Bale chats as a
  branded landscape A3 PDF named «student - title - date», with the starting weekday and date and a picture per exercise,
  cardio included, its rows sized to fit one page. Saving a sent program updates the student's page.
- **Weights from a record** — record what the student lifted and for how many reps (the coach, or the student from
  their own program). `1RM = weight × (1 + reps / 30)`; a set given as a percentage then gets its weight by itself,
  rounded to 0.5 kg, in the panel, the chat message and the PDF. A weight the coach types always wins.
- **Start and peak on paper** — a PDF cannot play a GIF, so it prints two pictures of each movement side by side, its
  start and its peak, cut from the GIF by itself; the coach can put his own picture for either. A QR code and the written link in the
  header opens the same program with its pictures moving, with no sign-in, and names no student; taking the program back
  closes it. It needs `APP_BASE_URL`.
- **How-to videos** — tapping an exercise's name, in the PDF or in the panel, searches YouTube for it.
- Ready-made files (PDF, photo, video) are still sent from the tab beside it.
- **Body and progress** — on each student's profile: age, height, goal, injuries, measurements with a chart, and
  up to three photos per measurement that only the coach and that student can open.
- **Athlete avatars** — someone without a photo gets a drawn athlete, a man or a woman by the gender on their file,
  or picks one of the 40 themselves («حساب کاربری» → «انتخاب آواتار»); the coach can pick for a student too. With
  no gender and no pick, the first letter of the name is shown. `scripts/avatars/make.mjs` draws them; the faces are
  [Avataaars](https://avataaars.com/) by Pablo Stanley, through [DiceBear](https://github.com/dicebear/dicebear) (MIT).
- **Monthly progress** — each student sends a monthly report from «پیشرفت من»: weight and sizes, photos, five scores from 1
  to 5 (training, food, sleep, energy, calm), what went well, what got in the way, pain, and a question. The coach answers it
  and sets measurable goals («weight from 80 to 72 by Nowruz»); a chart draws the real figures beside the goal's line, with
  the percentage of the way, on track or behind, and when it is reached at this pace. Fixed rules read the figures without
  any AI: weight changing too fast or not at all, waist down at a steady weight, low attendance, poor sleep, pain, stronger
  lifts. «پیشرفت شاگردها» lists everyone, whoever needs the coach first.
- **AI analysis** — once an AI key is connected, one press writes an analysis for the coach and a separate text for the
  student, from the figures alone: no name or phone is sent. The student sees theirs only after the coach edits and sends it.
- **Monthly reminder** — off until «یادآوری گزارش ماهانه» is switched on in the settings; then the bots ask for the report
  once each time it falls due (every 30 days unless changed).
- **Comparison chart** — pick two to five measurement dates and get them side by side, every value on its bar, as a
  picture to download and send.
- **Nutrition** — daily calories, protein, carbs and fat from gender, age, height and weight by the coach's own formula, with
  the activity level, percent change, protein factor and fat share he sets; a separate rest day if wanted. «فرمول و الگوی
  تغذیه» in the settings holds the formula (Mifflin-St Jeor to begin with; Harris-Benedict, Katch-McArdle or his own
  figures), the starting figures, his usual meals and standing notes. A plan keeps the formula it was made with.
- **Weekly meal plan** — on top of those figures the coach writes his own week: seven days, as many meals as he likes
  with their own names and times, foods from his food bank with amounts in his units (or plain words, like a free
  meal), and notes. Each day's calories and macros add up against the target as he types; a day copies onto others,
  and a week can start from any plan written before. A plan can be copied to another student, or to the same one's next
  month: the foods stay, and their amounts are fitted to that student's own calories, protein, carbs and fat together, in
  steps a kitchen can measure. The same button fits the week being written, and names any macro the day's foods cannot
  bring within 3 grams. It opens on the student's panel, goes to their bots, comes to
  the coach's own chat, or downloads as a branded landscape A3 PDF: the targets, the week at a glance with a shopping
  list, then the week's table.

<table>
  <tr>
    <td width="50%"><img src="./assets/screenshots/coach-nutrition.png" alt="The meal plan builder: a bar for each day against its target, the chosen day's calories and macros, and its meals with foods, amounts and units."><br><sub><b>Weekly meal plan</b> — every day against its target while the coach writes.</sub></td>
    <td width="50%"><img src="./assets/screenshots/coach-compare.png" alt="The comparison chart: a group of bars for each body measure, one bar per chosen date, with the student's name on top."><br><sub><b>Comparison chart</b> — any dates side by side, saved as a picture.</sub></td>
  </tr>
  <tr>
    <td colspan="2"><img src="./assets/screenshots/coach-progress.png" alt="Every student's progress: whose monthly report waits, who is behind their goal, the percentage of the way and the weight."><br><sub><b>Students' progress</b> — whose report waits and who is falling behind, at a glance.</sub></td>
  </tr>
</table>

## The student panel

<p align="center">
  <img src="./assets/readme/showcase-student.png" width="100%" alt="The student panel: home with the next session and progress, a course session grid, and the programs and packages page.">
</p>

<p align="center">
  <img src="./assets/screenshots/student-home.png" width="100%" alt="Student home: sessions left, next session, attendance rate, excused absences, course progress, upcoming and recent sessions and the latest programs.">
</p>

A student opens one page and sees the next session, how many sessions are left, their attendance rate,
upcoming and recent sessions, and the newest programs — and is nudged to renew when the course is nearly done.

<table>
  <tr>
    <td width="50%"><img src="./assets/screenshots/student-course.png" alt="The student's read-only session grid."><br><sub><b>My classes</b> — the same grid as the coach's, read-only.</sub></td>
    <td width="50%"><img src="./assets/screenshots/student-programs.png" alt="Programs and packages the coach sent, with type filters and new marks."><br><sub><b>Programs &amp; packages</b> — diet, training, videos; the bot sends files to the student's Telegram.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="./assets/screenshots/student-workout.png" alt="A training program with today's progress, a tick for each exercise and its sets."><br><sub><b>Today's workout</b> — pictures, sets and a tick per exercise, kept for each day; PDF download.</sub></td>
    <td width="50%"><img src="./assets/screenshots/student-nutrition.png" alt="The student's meal plan: a bar for each day of the week and the chosen day's meals with their times and amounts."><br><sub><b>My meal plan</b> — opens on today; PDF download and send to Telegram.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="./assets/screenshots/student-progress.png" alt="The student's progress: the monthly report, the coach's analysis and the goal's chart."><br><sub><b>My progress</b> — weight and sizes over time, the goal, and the monthly report the student sends.</sub></td>
  </tr>
  <tr>
    <td colspan="2"><img src="./assets/screenshots/student-request.png" alt="Course request: class cards, preferred days and time, and the steps."><br><sub><b>Order a course: an in-person class</b> — pick a class, preferred days and time; the coach is told.</sub></td>
  </tr>
</table>

### Training live, chat, habits and classes

<p align="center">
  <img src="./assets/readme/showcase-training.png" width="100%" alt="Four phones: a live workout with sets and a rest timer, the chat with the coach, daily habits, and group classes to book.">
</p>

- **Live workout.** «شروع تمرین» opens the day's program one set at a time, filled with the last weights. Each saved set
  starts the rest timer, a new record is marked, and a set logged without internet waits on the phone and is sent later.
  The end shows time, sets, total weight and records; the coach sees every session in the student's profile.
- **Chat.** A private talk with the coach and groups the coach makes. Text, pictures, and **form videos** (private talk
  only, up to 20 MB, deleted after 90 days) that the coach answers with a verdict. Someone who joins a group does not see
  what was said before. The bot tells people only about the first unread message.
- **Habits and challenges.** Water, steps, stretching or the person's own habit, with a week and a streak. Challenge
  scores come from real records (training days, steps, habit days), nobody is in one without joining, and only those
  who joined are in the table. Sleep, food and energy stay in the weekly check-in and are not asked twice.
- **Health form and contract.** A student answers a short health form, seen only by them and
  the coach. The coach writes contract texts and sends one; the student signs with their full name and consent. The signed
  text is frozen with its time and a SHA-256 seal, and has a PDF. The sample text is a start, not legal advice.
- **Group classes.** A capacity, a cancelling deadline and a waiting list: when someone cancels, the next in line gets the place
  and a message. Booking takes no session from a course.
- **QR at the door.** The coach opens «کد ورود» on a tablet; the code changes every 30 seconds. Scanning it records today's
  course session and booked class, and a photo of an old code does not work.

Chat and habits are **off until the coach turns them on**, so an update changes nothing for a running gym.

<table>
  <tr>
    <td width="50%"><img src="./assets/screenshots/coach-chat.png" alt="The coach's chats: the list of talks and the open talk with a student."><br><sub><b>Chats</b> — every student and group in one place, with form videos waiting for an answer.</sub></td>
    <td width="50%"><img src="./assets/screenshots/coach-classes.png" alt="The coach's group classes with their booked places and waiting list."><br><sub><b>Group classes</b> — places, waiting list and who came.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="./assets/screenshots/coach-challenges.png" alt="A challenge with its goal, its dates and its table."><br><sub><b>Challenges</b> — a goal, two dates and a table from real records.</sub></td>
    <td width="50%"><img src="./assets/screenshots/coach-papers.png" alt="Health forms to read, unsigned contracts and contract texts."><br><sub><b>Health and contracts</b> — what needs reading and who has not signed.</sub></td>
  </tr>
</table>

### On a phone, and in light

<p align="center">
  <img src="./assets/readme/showcase-mobile.png" width="100%" alt="Four phone screens: coach dashboard, coach roster, student home and a student's session grid.">
</p>

<p align="center">
  <img src="./assets/screenshots/coach-dashboard-light.png" width="100%" alt="The coach dashboard in the light theme.">
</p>

The panel is responsive (phone, tablet, desktop), follows the system theme, and installs as a PWA.

### Making it your own

Under **«تنظیمات»**:

- **«ظاهر و برند»** — the name, a slogan, the logos, the main colour (any colour; it is fitted to the light and the dark
  theme), the words of the sign-in page and which pages students see. Up to eight public contacts, in the coach's own
  order and with his own titles: phones, networks, website, address. Until a logo is uploaded the name stands beside
  GymCore's dumbbell.
- **The PDFs** read all of that: logo or name, slogan and colour in the header, the contacts at the foot. What is faint
  behind the page is chosen too: the logo, a text, a picture or nothing, in three strengths. «دیدن نمونهٔ PDF» shows a sample.
- **«فرمول و الگوی تغذیه»** — the coach's own formula, starting figures, meals and notes.
- **«اتصال به وب‌سایت»** — the WordPress plugin to download, the key, and whether forms arrive.
- **«اتصال و API»** — keys for agents and programs, with the ready text that connects each one.
- The bot's contact buttons, the messages, the classes, the courses on sale and the slides.

<table>
  <tr>
    <td width="33%"><img src="./assets/screenshots/coach-appearance.png" alt="The look page: name and logos, main colour, sign-in words, contact links and the pages students see."><br><sub><b>Look and brand</b></sub></td>
    <td width="33%"><img src="./assets/screenshots/coach-formula.png" alt="The nutrition page: BMR figures for men and women, ready formulas, starting figures, meals and notes."><br><sub><b>Nutrition formula</b></sub></td>
    <td width="33%"><img src="./assets/screenshots/coach-website.png" alt="The website page: status, plugin download, panel address and key."><br><sub><b>Website connection</b></sub></td>
  </tr>
</table>

### Is everything running?

**«تنظیمات» → «وضعیت سیستم و خروجی داده‌ها»** says what a coach would otherwise hear first from a student: whether the bots, the
reminders and the nightly backup are alive (the bots and the worker leave a sign of life every minute), and which messages of the last seven days did
not reach a student. The dashboard shows a problem as soon as there is one. The same page downloads **the coach's own data as
one Excel file**: students, courses, attendance, payments, expenses, measurements and leads.

<p align="center">
  <img src="./assets/screenshots/coach-system.png" width="100%" alt="The system page: the state of the Telegram bot, the Bale bot, the reminders and the backup, the Excel export, and messages that did not arrive.">
</p>

**«حساب کاربری»** tells on how many other devices an account is open and signs them all out with one press. A new
password does the same by itself, and a student whose file is paused is signed out at once.

One line at the foot of every page names the maker, [NYXON](https://nyxon.tech).

### Many coaches, by subscription

One installation can serve many coaches. Its owner adds a coach with a name and an address, sends an invite link, and sells
plans of their own price, length and size after a trial. Each coach gets a panel at their own address, connects **their own Telegram and Bale bots**
by pasting a token, may bring **their own domain**, and has a **database of their own**: no coach sees another's students, and the owner sees only how many there are.
A coach pays online, to the owner's Zarinpal or Zibal gateway, or by card transfer with a receipt the owner approves. The owner may also let coaches **sign up by themselves**: a name, a mobile number
and an address, and the panel is there, or only leave a number to be called. When the time runs out there are days of grace, then the panel is read-only, then closed;
nothing is deleted, and a payment opens it all again. It is off until `PLATFORM_DOMAIN` is set. See [docs/platform.md](docs/platform.md).

The owner also gets an **income page** (this month, 12 months, the monthly income of running subscriptions, renewals ahead, how many buy after the trial and how many stay)
and a **customers page**: everyone who ordered or asked, with notes and a day to follow up.
`PLATFORM_ONLY=true` makes an installation that is nothing but this: a **landing page** at its address, ordering, and the owner's panel.
`deploy/platform.sh` sets it up beside a panel that is already on the server, apart from it.

<p align="center">
  <img src="./assets/screenshots/landing.png" width="100%" alt="The landing page: a lime hero with the order button, and a working attendance register to try.">
  <img src="./assets/screenshots/platform-income.png" width="100%" alt="The owner's income: received this month, monthly income, subscribers, renewals ahead and the last 12 months.">
  <img src="./assets/screenshots/platform-customers.png" width="100%" alt="The owner's customers: who ordered, who is on trial, who pays, and who is to be called today.">
</p>
<p align="center">
  <img src="./assets/screenshots/platform-coaches.png" width="100%" alt="The coaches page of the owner: income this month, how many pay, are on trial or stopped, and every coach with the days left.">
</p>
<p align="center">
  <img src="./assets/screenshots/platform-start.png" width="32%" alt="A coach signs up alone on a phone.">
  <img src="./assets/screenshots/platform-subscription.png" width="32%" alt="A coach's own subscription on a phone.">
  <img src="./assets/screenshots/platform-channels.png" width="32%" alt="A coach connects their own bots and domain on a phone.">
</p>

### Your own agent, and the API

Everything the coach does in the panel or the bot, an agent can do for them: Claude Code, Codex, Cursor or any other
that speaks **MCP** reads the students, writes a training program from the exercise bank, builds a week of meals that meets its
calories and macros, records attendance and payments, and says who needs a call. A key is made in the panel, is shown once, either only
reads or also writes, as the coach picks, and can be taken back; one can also act as a single student, for a student app. The panel
hands over the **OpenAPI document**, a guide for agents and an MCP address, all behind the key. ChatGPT and claude.ai on the web
connect with OAuth only, so they are not covered yet. See [docs/api.md](docs/api.md).

<p align="center">
  <img src="./assets/screenshots/coach-connections.png" width="100%" alt="The connections page: the keys with what each may do, ready texts to connect Claude Code, Codex, Cursor or a program, sample requests, and the API documents.">
</p>

### Selling and keeping students

**«فروش و بازاریابی»** answers one question every morning: where is the money today?

- **Suggestions** in the order they pay: receipts waiting, orders nobody paid for, new leads, students slipping away, courses
  that ended, birthdays. Each opens a ready message or the page where it is done, beside the month's income against the goal.
- **Students at risk**: an active course and no sign of the student — absences, no attendance or workout tick for some days
  (the coach sets how many), or a bad check-in — with the reasons, a call and a follow-up.
- **Campaigns**: one message with `{نام}`, `{کد}` and `{لینک}` to one of twelve groups through the bot. The coach sees who gets it
  before sending, nobody gets two in a week unless he says so, a student can turn them off on their account page, and it shows who paid in the 30 days after.
- **Discount codes**: percent or amount, for one course or all, with an end date, a number of uses, or first purchase only.
  The server works the price out; the link of a code opens the order form with the code in it.
- **Invites**: every student has a code. The friend's first order is cheaper, and once it is paid the student gets a code too.
- **Sales report**: leads by source, why they were lost, what open leads are worth, orders, courses and best referrers.

**«چک‌این‌ها»** is the week of an online student in their words: training, food, sleep, energy, stress, weight and a note, in a minute.
The bot reminds them on the day the coach picked; the coach answers from one list, bad weeks first, and the answer reaches the bot.
In a week with a monthly report it is not asked for, and the report opens with that week's weight and scores filled in.

Invites and the weekly check-in are **off** until the coach turns them on under «فروش و بازاریابی» → «تنظیمات».

<table>
  <tr>
    <td width="50%"><img src="./assets/screenshots/coach-growth.png" alt="The sales page: this month's income against the goal and what to do today, each with a ready message or a link."><br><sub><b>Suggestions</b> — nearest money first.</sub></td>
    <td width="50%"><img src="./assets/screenshots/coach-sales.png" alt="The sales report: online sales, paid orders, leads by source, sales of each course and why leads were lost."><br><sub><b>Sales report</b> — from the lead to the payment.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="./assets/screenshots/coach-checkins.png" alt="Check-ins waiting for the coach's answer, a bad week marked."><br><sub><b>Check-ins</b> — answered from one list.</sub></td>
    <td width="50%"><img src="./assets/screenshots/student-checkin.png" alt="The student's weekly check-in: five questions, weight and a note, and the coach's answers to earlier weeks."><br><sub><b>My week</b> — five taps and a note.</sub></td>
  </tr>
</table>

### Selling by itself

Everything here is **off until the coach turns it on**; the coach's own accounts are used and money never passes through GymCore.

- **Online payment** («تنظیمات» ← «پرداخت آنلاین»): the coach's own Zarinpal or Zibal merchant code, beside card-to-card receipts.
  The server sets the amount and asks the gateway itself before anything is booked. A payment is booked once however often the
  bank returns, a closed browser is followed up every minute for a day, and a paid order opens its course and package by itself.
- **SMS** («تنظیمات» ← «پیامک»): the coach's own Kavenegar or SMS.ir panel, only for students with **no bot**, only what
  matters (money, a course ending, a new program), from 9 to 21, under a daily ceiling. Never campaigns. A student can turn it off.
- **Automatic messages** («فروش و بازاریابی» ← «پیام خودکار»): three editable sequences — a first course, an unpaid order, a
  course that was not renewed. Paying or renewing ends them, nobody gets more than one a day, and turning one on never writes
  to old customers.
- **Program templates** («برنامه‌ها» ← «قالب‌ها»): keep any built program as a template of one or more days, or start from three
  samples. Using one makes drafts, without the first student's weights; nothing is sent by itself.
- **A public page** at `/c` («تنظیمات» ← «صفحهٔ عمومی»): who the coach is, courses with a buy button, reviews and
  before-and-afters. A review is the student's own words: the coach can hide it, not edit it. A before-and-after is seen only
  after the student agrees to that exact picture, disappears the moment they take it back, and is refused under 18.

The gateways and SMS panels are built from their published SDKs and tested against stand-ins; make one small real payment and
one test SMS before you rely on them. The payment link needs an `https` `APP_BASE_URL`.

<table>
  <tr>
    <td width="50%"><img src="./assets/screenshots/public-page.png" alt="The coach's public page: headline, results, reviews and courses to buy."><br><sub><b>Public page</b> — one link for the coach's bio.</sub></td>
    <td width="50%"><img src="./assets/screenshots/coach-templates.png" alt="Program templates with their days and a button to use one for a student."><br><sub><b>Templates</b> — written once, used for many.</sub></td>
  </tr>
</table>

### Advertising slides

Under **«تنظیمات» → «اسلایدرها»** the coach makes slides for the student's first page, the order page and the login page: a
picture, a title, a short text, and on the first page a button to a page of the panel or an https link. A slide
without a picture is drawn in the brand's colour; with no slides, the login page keeps a poster in the brand's colour.
Pictures of the order page are designed ones: they are shown above the courses one at a time, whole, with their own words, beside a title and a text
that stay. The coach edits those two in the settings, in the panel or the bot; `{فصل}` in them
becomes the season of the day by itself.

### One page to start a course

«سفارش دوره» comes right after the first page in the menu. A student orders a course that is for sale there, or picks the
class, days and hours that suit for an in-person one and the coach is told. With nothing for sale, only the class request is shown.
The birth date is picked from a Persian calendar, and a height, weight or size out of range is said under its own box.

### From the coach's website

The forms on the coach's website can make the account: the visitor sees a username, a password and a
one-time link to the Telegram or Bale bot, then sends the payment receipt from their payments page. The coach
approves it under **«مالی»** or **«ثبت‌نام‌های سایت»**, which records the payment, opens the package, and starts the online course
the order paid for. The coach's bot says when a form arrives. One person stays one student: a second form from the
same phone waits for the coach instead of making another account, and an account made for someone he already has can be
joined to their file. A student can also order in the panel: the coach keeps one list of courses, prices and questions, and the website reads the same list. «تنظیمات» → «اتصال به وب‌سایت» gives a
ready WordPress plugin and its key; in WordPress each form's fields are picked from lists, with no code. See [docs/site-forms.md](docs/site-forms.md).

## The bot

**Clients** (inline "glass" menu):

| | |
|---|---|
| 🏋️ ثبت‌نام در کلاس‌ها | Shows the coach's contact links to arrange a class (no form, no phone prompt) |
| 📋 سفارش برنامه | Opens the signup form (Telegram Mini App / Bale URL) |
| 🗓 کلاس‌های من | Courses with **remaining sessions derived from attendance**, Jalali history, financials, the read-only **📋 جدول جلسات**, and asking to stop a course with a reason |
| 📄 برنامه‌های من | Packages first (📦 bundles the coach built: diet, training videos, text — opened item by item), then single programs (PDF, photo, video or text) |
| 📞 راه‌های ارتباطی ما | All active contact links |
| 🤖 دستیار هوشمند | Only while the assistant is open to them: any text, voice or photo sent to the bot is answered |

The **⚙️ ورود به پنل مدیریت** row appears **only** for configured owners.

**One deliberate prompt.** On a client's *very first* `/start`, the bot asks once for their mobile number
(shared via a contact button or typed). That is the only question the bot ever asks a client, and it is
not part of class registration — it is what makes the **same phone resolve to the same `Person` on
Telegram and Bale**. Owners skip it entirely.

**Coach / admin** (in-bot panel, same on both platforms). The menu leads with the two catalogs, then
ورزشکاران — the hub every per-student action hangs off:

```
🏋️ مدیریت کلاس‌ها      📄 مدیریت برنامه‌ها
            👥 مدیریت ورزشکاران
🗓 برنامهٔ هفتگی         📇 پیگیری‌ها
✅ ثبت حضور و غیاب      💳 مدیریت پرداخت‌ها
🔔 اعلان‌ها             ⚙️ تنظیمات
📞 راه‌های ارتباطی      🖼 متن و پوستر استارت
        🏠 خروج از پنل مدیریت
```

- **Students** are split into **🏋️ حضوری** (in-person: courses, the session grid, attendance) and
  **🌐 غیرحضوری** (online: programs only). In-person students are sorted by remaining sessions, fewest
  first. A search covers both tabs.
- **🗓 برنامهٔ هفتگی** lays out the whole week — each day with its classes in time order — from the
  active courses' weekly patterns.
- **📄 مدیریت برنامه‌ها** sends a program (PDF, photo, video, text) and holds **📦 پکیج‌ها**: bundles built
  once and sent to one or many students. A package is live — an item added later reaches everyone who
  has it. A file only plays on the messenger it was uploaded to, so an item can carry a Telegram and a Bale copy.
  On a student's program list, tapping a program re-sends it and 🗑 beside it (after a confirmation) removes
  one sent by mistake — it disappears from the student's «📄 برنامه‌های من» too.
- **📇 پیگیری‌ها** is the follow-up list: students whose course ended and haven't renewed, leads by
  status through to «✅ تبدیل به ورزشکار», dated follow-ups, and a notes timeline on every student. It is
  a screen you open, not a notification: the bot sends no daily message about it.
- **💳 مدیریت پرداخت‌ها** opens on who still owes, then **📊 گزارش ماه** (income by kind, expenses by
  category, net profit, month by month and a year summary) and **➖ ثبت هزینه**. Expenses are
  append-only like payments: a mistake is corrected with a negative entry.
- When a course's last session is recorded, the student gets the coach's course-end message, once per course.

### 📋 The session grid

The coach's paper attendance table, rendered as inline buttons — three cells per row, one row per session:

```
شنبه     │ 25 تیر  │ ✅ جلسه 1
دوشنبه   │ 27 تیر  │ 🟡 غیبت مجاز
چهارشنبه │ 29 تیر  │ ✅ جلسه 2
شنبه     │ 1 مرداد │ ⏳ در انتظار
```

Tapping a row opens that session's outcome picker — ✅ present / 🔴 absent / 🟡 excused, plus
🔵 coach-cancelled and ⚪ holiday — with an optional note. The client sees the same grid, read-only.
Dates come from the course's weekly pattern (`Course.weekdays`) walking forward from the start date;
off-schedule make-up sessions are merged in by date. A **finished** course opens on one screen, ready to
screenshot for a student who isn't on the bot.

## Business rules baked in

- **Remaining sessions are never stored** — always derived from attendance history; only `PRESENT` and
  `ABSENT_UNAUTHORIZED` consume a session.
- **The grid is derived too** — it always holds exactly `sessions_total` consuming slots, so every
  🟡 excused / 🔵 coach-cancelled / ⚪ holiday pushes one extra row onto the end and the client gets that session back.
  It is given back as time only: a renewal never takes money off for a session the coach cancelled.
- **Session numbers count consuming slots only**, in date order.
- **Attendance is append-only** — corrections are appended (latest event per session date wins).
- **Payments are immutable** — corrections are new rows with negative amounts.
- **Money is integer Toman**; catalog changes never rewrite historical course terms.
- **Admin auth is a numeric owner-ID whitelist** — usernames are never trusted. The web panel uses the
  same whitelist.

## Architecture

```
 Telegram bot ┐                       ┌ services/ (all business logic)
 Bale bot     ┤─ bots/common (router, ┤  courses · attendance · schedule · payments · finance · reports
 (long poll)  │   inline keyboards,   │  plans · packages · crm · persons · identities · classes
              │   grid, BotContext)   │  settings · contact_links · auth (whitelist) · web_auth
 admin/ (shared in-bot panel) ────────┤
 notifications/ (queue + worker) ─────┤─ models/ (SQLAlchemy 2.0) ─ Alembic ─ PostgreSQL
 api/ (health · webhook · /api for the web panel) ┘                          (SQLite for dev)
   └─ tools (every /api route as an operation) ── MCP server at /api/mcp ── Claude Code, Codex, …
 web/ (React 19 panel, served as static files by nginx) ── calls /api
```

Platform-specific code is thin: `BotContext` knows each platform's capabilities (Telegram edits messages +
Mini App; Bale sends fresh messages + URL buttons). See
[docs/PLATFORM_DIFFERENCES.md](docs/PLATFORM_DIFFERENCES.md). The original product brief is kept as
[docs/PRODUCT_SPEC.md](docs/PRODUCT_SPEC.md).

| Layer | Path |
|---|---|
| Models | `app/models/` |
| Services (business logic) | `app/services/` |
| Client bot flow | `app/bots/common/` |
| Platform entrypoints | `app/bots/telegram/`, `app/bots/bale/` |
| In-bot admin panel | `app/admin/` |
| Notifications + worker | `app/notifications/` |
| API (health, webhook, web panel, keys, MCP) | `app/api/` |
| Many coaches: accounts, subscriptions, bots, domains | `app/platform/`, `app/core/tenancy.py` |
| Web panel | `web/` |
| Persian copy (single source) | `app/copy/` |

## Local development

```bash
python -m venv .venv                               # Python 3.11+
.venv/bin/pip install -r requirements-dev.txt      # Windows: .venv\Scripts\pip
cp .env.example .env                               # SQLite works out of the box
.venv/bin/python -m app.bots.telegram.main         # Telegram bot (polling)
.venv/bin/python -m app.bots.bale.main             # Bale bot (polling)
.venv/bin/python -m app.notifications.worker       # reminders/notifications worker
.venv/bin/uvicorn app.api.main:app --reload        # API for the web panel
```

On SQLite the schema is auto-created from the models. Lint and test:

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
```

### The web panel

Stack: Vite · React 19 · TanStack Router/Query · Tailwind 4 · HeroUI 3 behind the **Nasim**
component library (`@nyxon/nasim` from npm). Try it with a demo database and a test login — nothing touches a real database:

```bash
./scripts/dev_web.sh        # demo database + API on :8815 + panel on :5173
```

Open <http://localhost:5173> and press **«ورود آزمایشی به‌عنوان مربی»** (or **ورزشکار**). The test login
exists only while `WEB_DEV_LOGIN=true`; a server never has it. Sign-in on a real domain is Telegram's
login button or a username and password; admin rights are the bot's own owner whitelist. More in
[web/README.md](web/README.md).

`web/dist` is committed — the server has no build tools and serves it as it is (nginx,
`deploy/nginx/gymcore.conf`). After a change to `web/src`, rebuild before committing:

```bash
cd web && bun run build
```

### Retaking the screenshots

The pictures in this README come from a throwaway demo gym (`scripts/readme_shots/seed.py`, invented data).
After a screen changes, retake them:

```bash
PYTHON=.venv/bin/python ./scripts/readme_shots/run.sh
```

It needs Python 3.11+ with the requirements installed, bun, node and Google Chrome.

### Code map and learnings for coding agents (optional)

The repo is wired for [trail](https://github.com/trailhq/Trail-Code), which gives coding agents a code map
instead of grepping the tree. The wiring and `.trail/learnings/` (short notes on what was decided and ruled
out) are committed; the map itself is a local cache:

```bash
npm install -g @trailhq/trail-code
trail build
```

The app does not depend on it. Without trail installed, Claude Code is only shown the learnings and an offer
to set trail up.

## Server installation (Debian/Ubuntu)

**Management menu** (install, edit tokens, update, start/stop/restart, logs, uninstall) — download then
run (robust under `sudo`):

```bash
curl -fsSL https://raw.githubusercontent.com/Emadhabibnia1385/GymCore/main/gymcore.sh -o gymcore.sh && sudo bash gymcore.sh
```

Pick **1) Install** the first time. Afterwards the `gymcore` command is installed, so you can just run
`sudo gymcore` to reopen the menu.

> Avoid `sudo bash <(curl …)` — `sudo` closes the process-substitution file descriptor and it fails with
> `/dev/fd/63: No such file or directory`.

Or install directly:

```bash
git clone https://github.com/Emadhabibnia1385/GymCore.git
cd GymCore && sudo bash install.sh
```

The installer is **safe for a shared server**: it creates a dedicated `gymcore` user and `/opt/gymcore`, a
virtualenv with pinned deps, a `600`-permission `.env` (auto-generated `SECRET_KEY`), runs migrations, and
installs **only** the `gymcore-*` systemd services. It **never** touches nginx, firewall rules, ports
80/443, Docker, or any other app. It checks that `APP_PORT` is free and **stops (without killing
anything) if it is taken**.

```bash
systemctl status gymcore-api
systemctl restart gymcore-telegram
journalctl -u gymcore-bale -f
journalctl -u gymcore-worker -f
```

Services: `gymcore-api`, `gymcore-telegram`, `gymcore-bale`, `gymcore-worker`, the
`gymcore-backup` timer that backs up every night, and the `gymcore-update` timer that applies updates.

### The web panel on a server

The panel is static files plus `/api`. Add a vhost to your **existing** nginx that serves `web/dist` and
proxies `/api` to `127.0.0.1:${APP_PORT}` — [deploy/nginx/gymcore.conf](deploy/nginx/gymcore.conf)
is a worked example. GymCore never edits your web server for you. Set `TELEGRAM_BOT_USERNAME` and
register the domain with BotFather (`/setdomain`) for Telegram's login button.

## Configuration

Everything comes from `.env` — see [.env.example](.env.example). No token, password or secret is ever
hardcoded or logged.

| Variable | Purpose |
|---|---|
| `APP_HOST` / `APP_PORT` | API bind — default **`127.0.0.1:8815`** (loopback, non-privileged) |
| `APP_DOMAIN` / `APP_BASE_URL` | Webhook mode, and the web panel's public address |
| `DATABASE_URL` | `postgresql+psycopg://…` (prod) or `sqlite:///./gymcore.db` (dev) |
| `PLATFORM_DOMAIN` | Optional: many coaches, each at `<name>.PLATFORM_DOMAIN` ([docs/platform.md](docs/platform.md)). Empty: one coach |
| `PLATFORM_ONLY` | Optional, with `PLATFORM_DOMAIN`: the first panel is only the owner's, with no gym of its own. Default `false` |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_OWNER_IDS` | Telegram bot + **comma-separated** numeric admin IDs |
| `TELEGRAM_BOT_USERNAME`, `BALE_BOT_USERNAME` | Optional: the bots' names for sign-in and links. Empty: each bot is asked for its own |
| `BALE_BOT_TOKEN` / `BALE_OWNER_IDS` | Bale bot + admin IDs |
| `TELEGRAM_BOT_MODE` / `BALE_BOT_MODE` | `polling` (default, safe) or `webhook` |
| `SIGNUP_URL` | Optional plan-order form opened by «سفارش برنامه»; the setting in the panel comes first. Neither: the panel's own order page |
| `SECRET_KEY` | Internal signing / webhook secret (`openssl rand -hex 32`); also encrypts the assistant's AI and Gemini keys, so a new one means typing those keys again. With many coaches it encrypts their bot tokens too: keep a copy |
| `GEMINI_BASE` | Optional: a relay's address for turning voices into text, when the server is in a country Google does not serve |
| `UPLOAD_DIR` / `MAX_UPLOAD_MB` | Where program files go, and their size limit |
| `LOG_LEVEL`, `TIMEZONE` | `INFO`, `Asia/Tehran` |
| `LOW_SESSION_THRESHOLD`, `REMINDER_*` | Reminder worker thresholds/cadence |
| `BACKUP_KEEP`, `BACKUP_BEFORE_UPDATE`, `BACKUP_DAILY` | Backup retention, a copy before every update, and one every night (`false` turns the timer off at the next install or update) |
| `SITE_API_KEY` | Optional fixed key for website forms, beside the one made in the panel ([docs/site-forms.md](docs/site-forms.md)). With neither, that API is closed |
| `WEB_DEV_LOGIN`, `WEB_COOKIE_SECURE` | Local test login (**never on a server**), and the cookie's `Secure` flag |

## Docker (optional)

```bash
cp .env.example .env      # set tokens; point DATABASE_URL at the db service
docker compose up -d --build
```

Project-scoped (`name: gymcore`, `gymcore_pgdata` volume). The API publishes to `127.0.0.1:${APP_PORT}`
only — never 80/443. Services: `db`, `migrate` (one-shot `alembic upgrade head`), `api`, `telegram`,
`bale`, `worker`.

## Database migrations

Schema is managed by **Alembic** on Postgres; SQLite (dev/tests) auto-creates from the models.

```bash
alembic upgrade head                                   # apply (run on deploy)
alembic revision --autogenerate -m "describe change"   # after editing a model
alembic downgrade -1                                   # roll back one
```

Migrations are forward-only and data-preserving — the schema is never reset. The latest revision is
`0047`; the chain runs `0001 → 0047`. The recent ones add the web panel's tables: `0018` sessions, `0019`
username and password credentials, `0020` login requests, `0021` link requests, `0022` student photos,
`0023` the exercise bank, built programs with their ticks, and body measurements, `0024` exercise
records, the food bank, nutrition plans with their week of meals, and the end date of an online student's course,
`0025` courses for sale, order questions, and orders from the panel or the website, `0026` the advertising slides, `0027` the avatar a person picked, `0028` payment receipts and the price of a course's next period, `0029` the muscles and equipment of an exercise, `0030` the coach's own start and peak pictures and a program's private link, `0031` the formula a nutrition plan was made with, `0032` discount codes, campaigns, weekly check-ins and the value of a lead, `0033` the API keys, `0034` the assistant's conversations, notes and usage, and the meals students counted, `0035` monthly reports, goals and analyses, `0036` why a student cancelled or did not renew, `0040` live workouts and their sets, `0041` chats and groups, `0042` habits and challenges, `0043` health forms and contracts, `0044` group classes, `0045` online payments and text messages, `0046` message sequences and program templates, `0047` reviews and before-and-afters of the public page.
There is no `0037`, `0038` or `0039`; `0040` follows `0036`.
Run `alembic current` to see where a deployment sits.

`reminder_logs` is a retired v1 table. Its rows are kept for audit history, so the table is deliberately
left in the database with no model behind it and is excluded from autogenerate (see `migrations/env.py`).

### Filling the food bank

«برنامه‌ها» → «تغذیه» shows the bank as a table — calories, protein, carbs, fat and the main unit per food — sortable and
searchable; tapping a row edits it. Exercises, packages and program types are tables of the same kind.

The bank arrives filled: migration `0024` loads `migrations/seed/foods.csv`, about 1,970 foods from
[Mankan](https://www.mankan.me/mag/lib/)'s library, used with its permission, with figures per 100 grams. Each food carries the
household measures it is written in (glass, tablespoon, ladle, bowl, piece…) and what one of them weighs, so a plan
reads «a glass of doogh» and not «245 grams»; grams can still be picked for any food. Kitchen measures are
approximate, and the coach can correct any of them.

- **New foods come in by themselves.** Once a day the worker reads the pages Mankan has added since the last look. A
  food the coach deleted stays deleted, and one he already has is left as he wrote it.
- **By hand**, in the panel (Programs → Nutrition) or while writing a meal. The form can look a food up in Mankan and
  fill in its figures and units, through GymCore's own server, sending nothing but the words typed. Mankan has no API,
  so its pages are read; if they change or do not answer, the figures are typed by hand.
- **His own bank.** «جدول غذا» above the list downloads the bank as a table for Excel, takes one back (a food of the
  same name is updated), or empties the bank so a coach starts with only his own foods; an emptied bank stops following Mankan.
- **From the command line**, a CSV with the columns `name,units,kcal,protein,carbs,fat`, where units are written
  `لیوان:245|قاشق غذاخوری:15`, the usual one first. Foods already there are left as they are. Without a file name
  it loads the starting bank, for a database made without migrations:

```bash
python scripts/import_foods.py foods.csv
```

### One human, several records

A coach signs in by owner id and is never asked for a phone, so a second account or a record added by phone can
leave them with more than one. `scripts/merge_persons.py` moves everything to the record that stays:

```bash
python scripts/merge_persons.py KEEP_ID EXTRA_ID [EXTRA_ID ...]           # trial: reports, writes nothing
python scripts/merge_persons.py KEEP_ID EXTRA_ID [EXTRA_ID ...] --apply   # back up first
```

The record that stays keeps its name and role, and **its role covers every account it gains**: merging into a coach
gives those Telegram and Bale accounts coach access.

### The platform's own tables

With many coaches, `python -m app.platform.provision` (run by `install.sh`, each update and Docker) brings every coach's database to the newest
revision. The accounts and subscriptions have a small Alembic tree of their own, `migrations_platform/` (latest `p003`).

## Backups

**Automatic.** Every install and every auto-update backs up the database *before* it changes anything, so no
migration ever runs without a fresh copy. Backups land in `/var/backups/gymcore` (root-only), gzipped and
named after the update — e.g. `gymcore-20260916T101500Z-5214604-to-7c1e9aa.db.gz` — and the newest
`BACKUP_KEEP` (default 30) are kept. If a backup can't be made, the update stops before touching anything.

**Every night too**, at 04:00 Tehran (`gymcore-backup.timer`), counted apart from the others, so many updates in one day never push the
nightly copies out. Turn it off with `BACKUP_DAILY=false`.

**Uploaded files are copied with it** — programs, receipts, body photos — to `/var/backups/gymcore/uploads`; only what is
new is copied. A file deleted in the panel stays in `uploads-removed/` for 30 days. When the disk has no room for
them, the database is still backed up and the system page says so.

SQLite is copied with SQLite's online backup API (consistent while the bots are writing) and
integrity-checked; PostgreSQL uses `pg_dump`. Take one by hand:

```bash
sudo bash /opt/gymcore/deploy/backup.sh manual
```

With many coaches on SQLite the copy is one `.tar.gz` holding every coach's database and the platform's; unpack it in `/opt/gymcore`
instead of the `gunzip` line below. On PostgreSQL the one dump holds them all.

**Restoring (SQLite).** Stop the updater and the services, put the copy back, start them again:

```bash
sudo systemctl stop gymcore-update.timer gymcore-api gymcore-telegram gymcore-bale gymcore-worker
gunzip -c /var/backups/gymcore/BACKUP.db.gz | sudo -u gymcore tee /opt/gymcore/gymcore.db >/dev/null
sudo systemctl start gymcore-api gymcore-telegram gymcore-bale gymcore-worker gymcore-update.timer
```

A backup made for an update holds the database from *before* that update. To undo a bad update rather than
just recover data, keep `gymcore-update.timer` stopped and reinstall the commit named first in the
filename (`5214604` above) — otherwise the updater simply applies the same update again.

Put uploaded files back with `sudo cp -an /var/backups/gymcore/uploads/. /opt/gymcore/uploads/`, then
`sudo chown -R gymcore:gymcore /opt/gymcore/uploads`.

All of this is on the **same server**. Against the loss of the server itself, copy `/var/backups/gymcore` somewhere else
from time to time, or keep the monthly Excel file.

## Security

Numeric owner-ID whitelist · callback authorization gated in the router (tamper rejection) ·
callback-data validation · web sign-in by Telegram's signed widget or username and password, with an
httpOnly cookie and per-visitor throttling · a changed password ends every other sign-in · secret redaction in logs (tokens never printed) · the AI key encrypted in the database and never sent to a browser · safe file
validation (extension + size limits) · ORM-only queries · one API for the coach's website, behind a key · API keys stored as hashes, each acting as one person, and never able to change a sign-in or a key · no public API docs · the webhook stays shut until `SECRET_KEY` is set · every coach's data in a database of its own, chosen by the address alone · bot tokens of coaches encrypted · chats, health forms, signing and the door code closed to API keys and to the AI · no debug in production ·
no default passwords.

## Tests

`pytest` with fakes for Telegram/Bale — tests never touch the network or send real messages. Coverage
includes identity linking, admin authorization + callback tampering, menu generation, register/order
flows, session derivation, the session grid (weekly pattern, numbering, extra-row rule, pagination,
tamper-safe callbacks), attendance outcomes, Jalali dates, payment balances, both platforms, settings,
and notification dedup/retry. One test walks every route of the API as a visitor, a student and
another student, so a new route that forgets its guard fails. The web panel has its own tests: `cd web && bun run typecheck && bun run test`.

## License

Released under the [MIT License](LICENSE) — © 2026 Emad Habibnia. The NYXON name and logo belong to NYXON and are
not covered by it.
