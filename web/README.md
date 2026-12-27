# GymCore web panel

A responsive panel (phone, tablet, desktop) for the coach and for students, on the same
services and database as the Telegram and Bale bots. Persian, right to left, light and dark,
installable as an app (PWA).

- **Coach:** dashboard (income, expenses, net, who owes, today's classes, follow-ups), the student
  roster with search and filters, a student's profile (courses, money, programs, body measurements), any course's grid,
  the program builder, the exercise bank, the courses for sale with their order questions, and orders from the panel or the website.
- **With many coaches** (`docs/platform.md`): the owner's page of coaches, plans and payments; a coach's own subscription, bots and
  domain; and the page behind an invite. To try it locally, set `PLATFORM_DOMAIN=gymcore.localhost` and open `<name>.gymcore.localhost:5173`.
- **Student:** their subscription, courses with the session grid, programs with a daily tick list,
  body progress, packages (the bot sends files and videos to their Telegram), a daily-calorie calculator, ordering a course and sending its receipt, and a request for a course. Apart from those orders, a student never sees money.

Stack: Vite · React 19 · TanStack Router/Query · Tailwind 4 · HeroUI 3 behind the
**Nasim** component library (`@nyxon/nasim` from npm). UI conventions: `.claude/skills/nasim`.

## Run it on your computer

```bash
./scripts/dev_web.sh        # demo database + API on :8815 + panel on :5173
```

Open <http://localhost:5173> and press **«ورود آزمایشی به‌عنوان مربی»** (or **ورزشکار**). The test login
exists only while `WEB_DEV_LOGIN=true` (the script sets it); a server never has it. Telegram's login
button can't run on `localhost`, so it appears only on a real domain registered with BotFather
(`/setdomain`).

## Develop

```bash
cd web && bun install
bun run dev         # panel with the API proxied to :8815
bun run typecheck && bun run test && bun run build
```

Sign-in: Telegram's widget → `POST /api/auth/telegram` verifies the signature → an httpOnly cookie
keeps the browser signed in for a year of use. Admin rights are the bot's own owner whitelist.

## The landing page

`landing/` is a page of its own, for the address of a platform (`PLATFORM_ONLY`, see `docs/platform.md`): plain HTML, one stylesheet and a small script, none of
the app's code. `bun run build` writes it to `dist/landing/index.html`; while developing it is at `/landing/index.html`. Its pictures come from the README's
screenshots: `python scripts/landing_shots.py` cuts them again after those are retaken.

## Shipping a change

`web/dist` is committed: the server has no build tools and serves it as it is (nginx,
`deploy/nginx/gymcore.conf`). So a change to the panel is:

```bash
cd web && bun run build && cd .. && git add -A web && git commit && git push
```

The server picks it up within a minute, like any other update. A change to `src/` without a
rebuilt `dist/` reaches nobody.
