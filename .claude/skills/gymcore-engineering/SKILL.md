---
name: gymcore-engineering
description: Engineering constitution for GymCore — a gym-management system for one coach (any coach), with a web panel and Telegram and Bale bots on a shared Python backend (FastAPI, SQLAlchemy 2.0, Alembic, Postgres). Read this skill before writing, reviewing, or refactoring ANY code in this repository — including a "quick" one-line change, a single handler, a copy tweak, a migration, or a config edit. Use it whenever the task touches the client bot flow, the in-bot admin panel, courses, the session grid, attendance, payments, programs, contact links, settings, notifications, identity linking, Jalali dates, Persian copy, models or migrations, install.sh or the systemd services. If you are unsure whether this skill applies, it applies.
license: MIT
metadata:
  author: Emad Habibnia
  version: "1.0.0"
---

# GymCore — engineering constitution

GymCore is a **management system for personal fitness coaches**, one per
installation or many with their own spaces: no coach's name, contact, formula or data is in the code; those are settings
in the database (`services/branding.py`, `services/nutrition_rules.py`,
`services/site_connection.py`). It is a web panel (`web/`) and two
bots (**Telegram** and **Bale**) sharing one backend, one database and one
business-logic layer.

FastAPI serves the panel's `/api`, a health probe, a status page and an
optional webhook receiver. Long polling is the default and needs no public port.

Brand: primary green `#B2F828`, black `#000000`, white `#FFFFFF`.

---

## 1. Invariants — never break these

These are the load-bearing rules. A change that violates one is wrong even if
every test still passes.

1. **Remaining sessions are never stored.** They are always derived from the
   append-only attendance history — `courses.remaining_sessions(db, course)`.
   Only `PRESENT` and `ABSENT_UNAUTHORIZED` consume a paid session
   (`SESSION_CONSUMING_STATUSES` in `models/enums.py`). Never add a mutable
   `remaining_sessions` column.
2. **Attendance is append-only.** `services/attendance.py` deliberately has no
   update and no delete. A correction is a *new* event on the same
   `session_date`; the latest event wins (`courses.effective_status_map`).
   Never edit or delete an `AttendanceEvent`.
3. **Payments are immutable.** A correction is a new `Payment` row with a
   negative amount. Never update or delete a payment.
4. **Money is integer Toman.** `BigInteger` columns, `int` in Python. No floats,
   no decimals, no currency conversion anywhere.
5. **Admin access is a numeric owner-ID whitelist.** `core/admin_auth.is_owner`
   reads `TELEGRAM_OWNER_IDS` / `BALE_OWNER_IDS`. Usernames are **never**
   trusted. Authorization is enforced in `bots/common/router.py::_callback`
   *before* any admin handler runs, so callback tampering is rejected outright.
   Never authorize inside a section handler instead.
6. **Course terms are locked on the Course.** `tuition`, `gym_fee`,
   `allowed_absence` and `sessions_total` are per-person agreements copied onto
   the row. Changing a catalog default must never rewrite historical courses.
7. **Catalog rows referenced by history are deactivated, never deleted.**
   `ClassType` and `PlanType` deletion is refused when a course/assignment
   references them — set `active = False` instead.
8. **All user-facing Persian lives in `app/copy/`.** Fixed scaffolding (button
   labels, navigation, empty states) in `copy/texts.py` and
   `copy/admin_texts.py`. Content the coach may reword (intros, the
   registration and plan-order messages, contact links) lives in the
   **database** so it changes without a deploy. Never inline a Persian string
   in a handler.
9. **Business logic lives in `app/services/`.** Bot handlers and admin sections
   are thin: parse the callback, call a service, render a keyboard. Logic must
   never be duplicated between the Telegram and Bale paths — there is only one
   path, adapted by `BotContext`.
10. **The web panel is `web/`, on `/api`.** Do not serve HTML pages from FastAPI. `docs_url=None` and `redoc_url=None` stay off.
    A route is also a tool for agents (MCP, the assistant): give it an `operation_id` and words, see `docs/api.md`.
    One exception, asked for by the owner: `/api/site/*`, called by the coach's website with `SITE_API_KEY` (`docs/site-forms.md`). Put nothing about one
    website, form or coach in the code; the website's mapping decides.

11. **One process, many coaches.** With `PLATFORM_DOMAIN` each coach has a database of their own (`docs/platform.md`).
    Never add a `coach_id`, a module-level cache or a file path shared by coaches: key it by `tenancy.current().id`. Open sessions only through
    `get_db` / `session_scope`; work outside a request runs inside `tenancy.use(workspace)`. Never read a coach's token or address from
    `base_settings()`. Tables about accounts and money of the platform go in `app/platform/` + `migrations_platform/`, a coach's in `migrations/`.

---

## 2. Where code lives

```
app/
  core/          config · logging · exceptions · jalali · phone · admin_auth · clock
  db/            base · session · init (SQLite create_all; Postgres = Alembic)
  models/        SQLAlchemy 2.0 models + enums
  repositories/  pagination helper
  services/      ALL business logic (see below)
  copy/          every Persian string (texts · admin_texts · finance_texts ·
                 crm_texts · packages_texts)
  bots/
    common/      BotClient · runner · router · context · keyboards ·
                 callbacks · state · formatting · grid · client_flow
    telegram/    entrypoint (python -m app.bots.telegram.main)
    bale/        entrypoint (python -m app.bots.bale.main)
  admin/         in-bot admin panel, one module per section
  notifications/ queued/idempotent notifications + worker + the coach's digest
  api/           FastAPI: /health, /health/ready, optional webhook
  platform/      many coaches: accounts, periods, payments, online, signup, bots, domains, provision
migrations/      Alembic (head: 0047), applied to every coach
migrations_platform/  Alembic of the platform's own tables (head: p002)
tests/           pytest with fakes — never touches the network
deploy/systemd/  gymcore-{api,telegram,bale,worker}.service
```

**Services** (`app/services/`): `persons` · `identities` · `classes` ·
`courses` · `attendance` · `schedule` · `payments` · `finance` ·
`finance_insights` · `pricing` · `exits` · `plans` ·
`packages` · `crm` · `contact_links` · `settings` · `auth` · `notifications` ·
`stats` · `heartbeat` · `system` · `setup_guide` · `export` ·
`sales` · `discounts` · `campaigns` · `retention` ·
`check_ins` · `bootstrap` · `nutrition` · `meals` · `foods` · `food_lookup` ·
`ai` (the one door to a language model) · `assistant/` (see `docs/assistant.md`).

**Admin sections** (`app/admin/`), routed by `panel.py::SECTIONS`:
`students` · `classes` · `courses` · `attend` · `plans` · `pkg` (packages) ·
`pay` · `fin` (expenses, monthly report) · `crm` (follow-ups) · `notify` ·
`settings` · `contacts` · `start` · `week`. Each exposes `handle_callback(req, args)` and
`handle_message(req, message, substep, state)`.

Reaching a student's courses, programs, attendance and payments goes **through
the student profile** (`students` → `view`), not a top-level courses section.

---

## 3. The session grid — the subtle core

`services/schedule.py` derives the coach's paper attendance table. Nothing about
it is stored. Get these rules right or the coach's counts silently break:

- The grid always ends up holding exactly `sessions_total` **consuming** slots.
- `ABSENT_ALLOWED` / `COACH_CANCELLED` / `HOLIDAY` do **not** consume, so each
  one pushes an extra row onto the end — the client gets that session back.
- Session numbers (`جلسه ۱، جلسه ۲…`) count **consuming slots only**, in date order.
- Dates walk `Course.weekdays` (Persian indexes, `شنبه = 0`) forward from
  `start_date`. A course with no pattern falls back to its start date's weekday.
- Skipped dates in the middle stay on the grid as «در انتظار» — the timeline is
  never allowed to lose a gap.
- `MOVED` vacates its original date and expects the session on `moved_to`; the
  original row leaves the grid but stays in the audit history.
- Every session date must sit near its own course —
  `start_date - 90 <= d < start_date + 365` (`attendance._check_in_window`),
  enforced on `record` and on a move's destination. The grid shows «۷ مهر» with
  no year, so a mistyped Jalali year («1404/07/07» for «1405/07/07») is the one
  typo nobody can see: the session sorts to the *top* as «جلسه ۱» and silently
  burns a paid session. The 90 days before the start are real: courses get
  registered after their first sessions. Recording `MOVED` is the one
  exemption — moving a session *away* is always safe (the destination is
  checked on its own), so a row recorded in error can still be moved where it
  belongs, yet a stale keyboard can never mark it again.
- Only the **end** of a move chain is expected: moved A → B, then B → C, leaves
  B vacated too (`schedule.build` subtracts `vacated` from `moved_to`), or B
  would come back as a phantom «در انتظار» row.
- **`allowed_absence == 0` means NO LIMIT**, not zero allowed. Render the
  counter bare in that case; only append `/N` when `allowed_absence > 0`. This
  rule appears in both `grid.header` and `formatting.format_course_detail` —
  keep them in step.
  The ceiling stays editable after creation («✏️ ویرایش دوره» →
  `courses.set_allowed_absence`); lowering it never rewrites absences already
  recorded, it only gates new ones.
- Active courses page at `grid.ROWS_PER_PAGE` (8). A **finished** course is
  shown whole on one screen (`grid.rows_per_page`, up to `MAX_ROWS_PER_SCREEN`
  = 33 rows: 100 buttons, the widely reported keyboard ceiling — neither
  platform documents one) so the coach can screenshot it. If a platform refuses
  the keyboard, `admin/attendance.py::_grid` falls back to ordinary pages.

The grid renders as three glass buttons per row (weekday · Jalali date ·
outcome). Every cell in a row carries the same callback, so tapping anywhere on
the row opens that session's outcome picker. The client sees the same layout
with inert cells (`cb.NOOP`).

---

## 4. Platform differences (Telegram vs Bale)

Bale exposes a Telegram-compatible Bot API at `https://tapi.bale.ai`, so one
`BotClient` and one set of handlers serve both. Differences are absorbed by
`BotContext` capabilities — **never** fork a handler per platform.

| Capability | Telegram | Bale |
|---|---|---|
| `supports_edit` (edit a message with an inline keyboard) | ✅ | ❌ send fresh |
| `supports_button_style` (coloured buttons) | ✅ | ❌ `style` stripped |
| `supports_copy_text` (tap-to-copy buttons) | ✅ | ❌ rendered as text |
| `supports_web_app` (Mini App) | ✅ | ❌ plain URL button |

Hard constraints on both:

- Inline button URLs accept **only** `http://`, `https://`, `tg://`.
  `mailto:` and `tel:` are rejected with `BUTTON_URL_INVALID` and fail the whole
  message — use `keyboards.is_button_url()` and fall back to copy buttons or text.
- `callback_data` is capped at **64 bytes**. Keep tokens short; admin callbacks
  are `a:<section>:<action>:<args>`.
- Every inbound callback argument is parsed tamper-safely — `cb.parse_int` and
  `grid.parse_date_token` return `None` on anything malformed. Never trust
  callback data.
- A file **caption** stops at 1024 characters and a **message** at 4096; past
  either the whole send fails. `client_flow._deliver_program` sends the file
  with a short caption and the coach's note after it in `_chunks`.
- A `file_id` only works on the platform that issued it, and is typed: a
  program's `file_kind` (`document` / `photo` / `video`) picks
  `send_document_id` / `send_photo_id` / `send_video_id` — one call. NULL
  (programs from before 0014) falls back to document-then-photo.

Owner IDs are **per platform**: a Telegram owner is not automatically an admin
on Bale.

**Single-message UX:** `BotContext` tracks one "screen" message per chat.
`ctx.show()` edits it in place where reliable, otherwise deletes and re-sends.
The user's own messages are deleted after handling. Use `ctx.show()` for
navigation and `ctx.send()` only for things that should persist.

Document any new divergence in `docs/PLATFORM_DIFFERENCES.md`. Never pretend an
unsupported feature exists.

---

## 5. Identity

A `Person` is the shared human identity and owns everything. A
`ChannelIdentity` links one platform account (`TELEGRAM` or `BALE`) to that
person.

On a client's **first contact only**, the bot asks once for a mobile number —
the join key that makes the same human resolve to one `Person` across both
platforms (`identities.link_by_phone`). Owners bypass it. This is the *single*
question the bots ever ask a client and it is deliberately **not** part of class
registration, which stays form-free. Phones are normalized to `09xxxxxxxxx`
(`core/phone.py`) before any lookup.

---

## 6. Data and migrations

- Postgres in production, SQLite for local dev and tests.
- SQLite auto-creates from the models (`db/init.py::init_dev_schema`). Postgres
  is **Alembic only** — never run `create_all()` against it.
- Every schema change needs a migration. Migrations are forward-only and
  data-preserving; the database is never reset.
- New enum columns are non-native (`Enum(..., native_enum=False)`, stored as
  VARCHAR — see `Person.student_type`), so adding a value later needs no
  Postgres `ALTER TYPE`. The older columns are native enums; see 0012 for how
  those are extended.
- Retired tables that still hold history (currently `reminder_logs`) are listed
  in `RETIRED_TABLES` in `migrations/env.py` so autogenerate never proposes
  dropping them.
- Content refreshes for existing deployments (seed rows already inserted) need
  an explicit `UPDATE` migration — startup seeding only fills in *missing* keys.

---

## 7. Persian copy rules

- Informal, warm, second-person singular («بزن», «بفرست», «خوش آمدی»).
- Green cues (🟢 ✅) for success; keep emoji purposeful, not decorative clutter.
- Jalali dates everywhere a date is shown (`core/jalali.py`). Never show a
  Gregorian date to a user.
- "Today" is `core/clock.today()` — the coach's day in `TIMEZONE`
  (Asia/Tehran). The server keeps UTC; a bare `date.today()` is a day behind
  from midnight to 03:30 Tehran. Never call `date.today()` in app code.
- Money formatted with thousands separators plus `تومان`.
- Attendance outcome labels are fixed:
  ✅ حاضر · 🟡 غیبت مجاز · 🔴 غیبت غیرمجاز · 🔵 لغو توسط مربی · ⚪ تعطیلی · 🔀 جایگزین شد

Admin screens (`app/admin/`) follow the same few rules everywhere:

- An input prompt always has a way out: `common.prompt` adds «✖️ لغو» when no
  keyboard is given; pass `common.cancel_keyboard(<parts>)` to land somewhere
  more useful than the panel.
- Deleting anything asks first — «… حذف شود؟» with «🗑 بله، حذف کن» / «✖️ لغو».
- A result or a refusal is a **flash** line on top of the re-rendered screen,
  never a separate message sent before it.
- A screen about one student names them («📄 برنامه‌های {name}»).
- Money still owed is 🔴 until it is 🟢 zero; on/off settings are 🟢/⚪ toggles,
  never a typed 0/1.

---

## 8. Testing

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
```

**Python 3.11+ is required to run the tests.** SQLAlchemy resolves
`Mapped[str | None]` at runtime, which needs 3.10+; on 3.9 the whole suite fails
at import with `MappedAnnotationError`. Ruff works on any version.

- `tests/conftest.py` sets a throwaway SQLite DB, a temp upload dir and fixed
  owner IDs (`111,222` Telegram / `333` Bale) **before** importing the app, and
  sets `notifications.enabled = False`.
- `tests/fakes.py` provides the fake bot client. **Tests never touch the network
  and never send a real message.** Any new bot code must be testable through the
  fake.
- Cover the invariant, not just the happy path: session derivation, append-only
  corrections, tamper-safe callbacks, and both platforms.

CI (`.github/workflows/ci.yml`) runs ruff + pytest on Python 3.12 for every push
to `main` and every PR.

---

## 9. Deployment and server safety

The server hosts **other applications**. The installer is deliberately narrow:

- Default bind is loopback: `APP_HOST=127.0.0.1`, `APP_PORT=8815`.
- `install.sh` checks the port with `ss -tulpn` and **stops** if it is taken —
  it never kills the occupant.
- It touches **only** `gymcore-*` systemd units. Never nginx, never firewall
  rules, never ports 80/443, never Docker, never another app.
- Secrets are never printed or logged (`core/logging.py` redacts
  `settings.secret_values`). Never echo a bot token.
- Every install and auto-update first runs `deploy/backup.sh`: the database goes
  to `/var/backups/gymcore` (root-only, gzipped, newest `BACKUP_KEEP` kept), and
  a failed backup stops the update before anything changes. SQLite migrations
  are not transactional, so a half-applied one is only recoverable from that
  copy — keep migrations small and give them a working `downgrade`.
- If `install.sh` fails, `deploy/autoupdate.sh` resets the source clone so the
  next run retries, instead of treating the new commit as installed.

Services: `gymcore-api`, `gymcore-telegram`, `gymcore-bale`, `gymcore-worker`.

```bash
sudo gymcore                      # management menu (install/update/logs/status)
systemctl status gymcore-telegram
journalctl -u gymcore-bale -f
```

An optional `gymcore-update.timer` pulls `origin/main` every minute and
reinstalls when it moves.

---

## 10. Common tasks

**Add an admin section** — create `app/admin/<name>.py` with `handle_callback`
and `handle_message`, register it in `panel.py::SECTIONS`, add a button in
`keyboards.admin_menu()` (or a hub button), and put its strings in a
`copy/<area>_texts.py` module of its own, as finance, crm and packages do.

**Add an editable setting** — add the `KEY_*` constant in `models/setting.py`,
a default in `services/settings.py::_defaults()`, and a label in
`admin_texts.SETTINGS_LABELS` (that alone makes it editable in-bot). No
migration needed; seeding fills it in on next start.

**Add an attendance outcome** — extend `AttendanceStatus`, decide whether it
belongs in `SESSION_CONSUMING_STATUSES`, then update `grid.STATUS_CODES`,
`_CELL_LABELS`, `PICKER_LABELS`, `STATUS_STYLES`, the picker rows, and
`attendance._STATUS_LABELS`. Add a migration for the enum on Postgres.

**Add a contact link** — it is data, not code: the coach adds it from
«📞 راه‌های ارتباطی». Only `_DEFAULT_LINKS` in `services/contact_links.py`
changes, and existing deployments need an `UPDATE` migration.

**Change client-visible wording** — if the coach should be able to change it,
it belongs in DB settings, not in `copy/`.

---

## 11. Before you commit

1. `ruff check .` clean.
2. `pytest -q` green (needs Python 3.11+).
3. `git diff` reviewed in full.
4. README and `docs/` updated if behaviour, the menu, or the migration head moved.
5. Commit message: a short topic-prefixed subject, then prose explaining *why*
   — match the existing history (`git log`).
6. Never commit `.env`, database files, tokens, logs, uploads, `.venv`, or
   `__pycache__`.
