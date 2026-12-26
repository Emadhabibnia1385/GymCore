# Many coaches on one installation

GymCore runs for one coach by default. With `PLATFORM_DOMAIN` in `.env` the same installation serves many: its owner adds
coaches and sells them subscriptions, and every coach gets a panel, bots, an address and data of their own.

## What the owner does

The owners are the people in `TELEGRAM_OWNER_IDS` / `BALE_OWNER_IDS`: the admin of the installation's first panel, whose own
students stay where they are. That panel gets one more page, «مربی‌ها»:

1. **Add a coach**: a name and an address (`sara` opens at `sara.<PLATFORM_DOMAIN>`). The database is built at once and an invite
   link appears, to send to the coach. It is shown once, works once and lasts 7 days.
2. **Sell**: plans (price, days, an optional ceiling of athletes with a running course), and the card number coaches pay to.
3. **Approve payments**: a coach sends the picture of a card transfer; approving it adds the days at that moment.
4. Per coach: record a payment made elsewhere, add free days, close or reopen the panel, make a new invite, confirm a domain.

The owner sees how many athletes a coach has, and nothing else of the coach's data.

## What a coach does

They open the invite, choose a username and password, and are in. In settings:

- **«ربات و دامنه»**: paste the token of their own Telegram and Bale bots. The token is checked with the messenger, stored encrypted,
  and never shown again; the bot answers within seconds, with no restart. A custom domain needs one CNAME record.
- **«اشتراک من»**: what is left, renewing, and where each payment stands.

## The subscription

| | The coach | Athletes and bots |
|---|---|---|
| Paid or on trial (14 days) | everything | everything |
| Grace, 5 days after the end | everything, with a line on every page | everything |
| Read-only, the next 30 days | sees everything, changes nothing | everything, as before |
| Closed | only signs in, to renew | closed |

The three numbers are in the page's settings. Nothing is ever deleted, and a payment opens everything at once. A renewal starts after
the days already paid for. At a plan's ceiling only a **new** course is refused; running ones go on.

## How the coaches are kept apart

- Each coach is a *workspace* with a database of its own: a PostgreSQL schema `ws_<id>`, or an SQLite file `<main>-ws_<id>.db` beside the
  main one. There is no `coach_id` column to forget in a query.
- The request's address alone decides whose panel it is (`app/api/workspaces.py`). `app/core/tenancy.py` holds the current workspace;
  `get_db`, `session_scope`, `SessionLocal` and `get_settings` answer for it, and refuse to work when there is none.
- Work outside a request says for whom: `with tenancy.use(workspace):`. The worker goes over every coach
  (`for_every_coach`), and one coach's failure does not stop the others.
- The platform's own tables (accounts, workspaces, periods, payments, bots, domains) are in a database of their own, with their own migrations in
  `migrations_platform/`. An *account* pays and may later own several workspaces: that is where gyms with several branches will fit.
- `tests/test_platform.py` proves the separation; it runs on SQLite and, with `TEST_DATABASE_URL`, on PostgreSQL.

## Turning it on

1. DNS: point `PLATFORM_DOMAIN` and `*.PLATFORM_DOMAIN` to the server.
2. `.env`: set `PLATFORM_DOMAIN`, and `APP_BASE_URL` to the first panel's address. `SECRET_KEY` must be your own (install.sh makes one). **Keep a copy of it apart from
   the backups**: the coaches' bot tokens are encrypted with it, and without it each coach has to paste theirs again.
3. Run `install.sh` again (or `python -m app.platform.provision`, then restart the services). It is safe to repeat.
4. The web server: every address needs a certificate, also a domain a coach adds at night. [deploy/caddy/Caddyfile.example](../deploy/caddy/Caddyfile.example)
   does that; it needs ports 80 and 443. With nginx, use a wildcard certificate and add each custom domain by hand. Pass the `Host` header on unchanged.
5. In the panel: «مربی‌ها» → plans, and the card number in its settings.

Updates migrate every coach's database (`app.platform.provision`); one that fails is named and the others go on. Bots of coaches always use long polling.

## Migrations

`alembic revision` works as before and is applied to every coach. For the platform's own tables:
`python scripts/platform_revision.py "what changed"`. Never put a coach's table there, or the reverse.

## Not there yet

Coaches signing up by themselves, online payment of a subscription, and gyms with several coaches.
