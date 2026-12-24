---
title: "The product carries no coach's name or figures; each gym's look, formula and website are settings"
author: EmadHabibnia
date: 2026-12-24
branch: feat/gymcore-brand
cost: { minutes: 1, tokens: 11446 }
id: l-a3e2ed7b
scope: repo
status: active
replaces: l-6493a884
src: agent
touches:
  - app/services/branding.py
  - app/services/pdf_sheet.py
  - app/services/meals.py
  - web/src/features/nutrition/week.ts
---

## Decided
- The product is GymCore by NYXON. No coach's name, contact, logo, food table or formula is in the code, the seeds or the pictures; the owner asked for that because the repository is public. They live in the database as settings.
- A gym's own look (name, logos, any accent colour, contact links, sign-in words, student pages) also drives the PDFs. Until a logo is uploaded, the name stands beside a drawn dumbbell; the owner will bring a GymCore logo later.
- The starting food bank is Mankan's library only, with their permission. A coach's own foods come in as a table or by hand; an emptied bank stops following Mankan, or deleted foods would come back.
- A nutrition plan keeps the formula it was made with, so changing the rules never rewrites a plan already given. An empty formula means Mifflin-St Jeor, which is what every older plan used.
- The website key is made in the panel, shown once and kept only as a hash; the key in the server's settings still works, so sites already connected are not cut off.
- The bots are asked for their own names, so a forgotten setting cannot break sign-in links.
- Still true from before: program sheets are drawn with fpdf2 and uharfbuzz because they need no system packages; the meal table shows no calories; every food starts at its household measure; people are joined by an operator, never by name; the coach signs in by owner id.

## Tried and ruled out
- The old panel's importer: one coach's one-time job, done, and full of that coach's assumptions.
- WeasyPrint: needs pango on the server.

## Watch out
- Updating a gym that is already running: put its public contacts and nutrition rules in the settings first, or its PDFs show NYXON's links and new plans start from the general figures.
- The meal sums are done twice, on the server and in the browser, so change both.
- SQLite gives a freed person id to the next person; a delete must leave no session or password behind.

In the code: `app/services/branding.py`, `app/services/nutrition_rules.py`, `app/services/site_connection.py`, `app/services/food_table.py`, `app/services/bot_names.py`, `app/services/pdf_sheet.py`, `web/src/features/brand/`, `app/services/meals.py` and `web/src/features/nutrition/week.ts`.
