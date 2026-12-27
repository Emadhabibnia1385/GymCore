# Many coaches on one installation

GymCore runs for one coach by default. With `PLATFORM_DOMAIN` in `.env` the same installation serves many: its owner adds
coaches and sells them subscriptions, and every coach gets a panel, bots, an address and data of their own.

## What the owner does

The owners are the people in `TELEGRAM_OWNER_IDS` / `BALE_OWNER_IDS`: the admin of the installation's first panel, whose own
students stay where they are. That panel gets one more page, «مربی‌ها»:

1. **Add a coach**: a name and an address (`sara` opens at `sara.<PLATFORM_DOMAIN>`). The database is built at once and an invite
   link appears, to send to the coach. It is shown once, works once and lasts 7 days.
2. **Sell**: plans (price, days, an optional ceiling of athletes with a running course), and the card number coaches pay to.
   Coaches can also **pay online**: connect a Zarinpal or Zibal gateway in the same settings. It is the platform's, apart from the gateway the
   owner's own gym may have, and must be registered with the gateway company for the first panel's address (`APP_BASE_URL`, with https).
3. **Approve payments**: a coach sends the picture of a card transfer; approving it adds the days at that moment.
   An online payment needs no approval.
4. Per coach: record a payment made elsewhere, add free days, close or reopen the panel, make a new invite, confirm a domain.

The owner sees how many athletes a coach has, and nothing else of the coach's data.

Two more pages, «درآمد» and «مشتری‌ها», are about the owner's own trade:

- **Income**: received this month and in the last 12 Jalali months, the monthly income of the subscriptions running today, what the next 30
  days' renewals are worth, how many went from the trial to buying, how many stayed through the last 30 days, and who renews within two weeks.
- **Customers**: everyone who ordered, asked or bought, each with a phone, the gym, the city, what they need, notes and a day to follow up.
  Where a customer with a panel stands (on trial, subscriber, ended) comes from the subscription and is never typed. A panel can be made from a
  customer's page. From 9 in the morning the owner's bot says, once a day, how many are to be called.

## An installation that is only the platform

With `PLATFORM_ONLY=true` beside `PLATFORM_DOMAIN` the first panel is nobody's gym: its menu is income, customers, coaches and settings, and its owner needs
no messenger account. The first way in is a link that works once, within 2 days:

    python -m app.platform.owner "name" --month 999000

makes the owner and prints the link, where they pick a username and password. `--month` also makes a monthly plan at that price (Toman) and opens
ordering, when there is no plan yet. Run it again when the password is lost.

- `/` is the **landing page** for a visitor who has not signed in (`web/landing/`, built to `web/dist/landing/index.html`); the web server chooses, see
  [gymcore-platform.conf](../deploy/nginx/gymcore-platform.conf). It reads the price and the trial days from the platform's settings.
- `/start` is the order: a panel at once, or `/start?ask=true`, which only leaves a number for the owner to call.
- `/login` asks a coach for their panel's address and takes them there; the owner signs in under it.

### Beside a panel that is already on the server

    sudo bash /opt/gymcore/deploy/platform.sh install gymcore.example      # port 8825, or give another
    sudo bash /opt/gymcore/deploy/platform.sh owner "name" --month 999000

It runs the code of `/opt/gymcore` with settings, a secret key, databases and files of its own in `/var/lib/gymcore-platform`, as the services
`gymcore-platform-{api,worker,telegram,bale}`. The panel that was there is not touched. `install.sh` restarts it after every update; as it starts it backs up
and migrates its databases. Backups are in `/var/backups/gymcore-platform`, each night and before new migrations. The web server is yours to set up:
copy [gymcore-platform.conf](../deploy/nginx/gymcore-platform.conf), with a certificate for the domain and `*.` under it.

## Coaches signing up by themselves

Off until the owner turns on «مربی‌ها خودشان ثبت‌نام کنند». Then `<first panel>/start` takes a name, a mobile number and an address, builds the panel with
the trial days, and leads to the page where the coach picks a username and password. The owner's bot says who came.

Every panel is a database, so there are limits: one panel for a mobile number, a ceiling of new panels a day (20, in the settings), and a few tries from one
visitor. The form also takes the name of the gym, the city, the kind of work, how many athletes, and what is needed; all of it optional, and kept on the
customer's page. Whoever only wants a call is written there too, also while signing up is off. When the SMS panel of the owner's own gym is on, the number is proven with a code first; without it the number is only written down.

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

## An online payment, step by step

`app/platform/online.py`. The bank sends the coach back to the first panel's address, and that proves nothing: the gateway is asked. Its yes writes the payment and adds the
days in one transaction, once, whoever asks and however often. When the browser was closed or the booking failed, the worker asks again every
minute; after a day without a clear answer the owner is told, with the number to look for in the gateway's own panel.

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
5. In the panel: «مربی‌ها» → plans, and in its settings the card number, the gateway, and whether coaches may sign up alone.

Updates migrate every coach's database (`app.platform.provision`); one that fails is named and the others go on. Bots of coaches always use long polling.

## Migrations

`alembic revision` works as before and is applied to every coach. For the platform's own tables:
`python scripts/platform_revision.py "what changed"`. Never put a coach's table there, or the reverse.

## Not there yet

Gyms with several coaches.
