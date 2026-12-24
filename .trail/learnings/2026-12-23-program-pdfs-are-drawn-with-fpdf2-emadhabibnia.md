---
title: "Program PDFs are drawn with fpdf2, and the brand is the green Sarmad wordmark"
author: EmadHabibnia
date: 2026-12-23
branch: main
cost: { minutes: 60, tokens: 704521 }
id: l-6493a884
scope: repo
status: active
src: agent
touches:
  - assets/readme/showcase-mobile.png
  - README.fa.md
  - README.md
  - app/copy/workouts_texts.py
  - app/services/laravel_import.py
  - app/services/person_merge.py
  - app/services/persons.py
  - app/services/workout_pdf.py
  - scripts/import_laravel.py
  - scripts/merge_persons.py
---

## Decided
- The program sheet is drawn with fpdf2 and uharfbuzz: both install from pip, so the server needs no system packages.
- The logo is the coach's green "Sarmad" wordmark and the square green S, drawn as blocks. The user rejected the older MS monogram.
- Weight and size charts start just under the smallest value and say so; from zero, a few kilos looked flat.
- The coach signs in by owner id and is never asked for a phone, so a second account or a record added by phone becomes a separate person. That, not sign-in or the old panel's import, is why the coach showed up under several names.
- Joining records stays a command run by an operator: the record that stays passes its role to every account it gains, so joining into a coach hands out coach access. Confirm who owns each account first.
- Old students without a usable phone are matched by hand, never by name.
- The delivered nutrition program is the coach's weekly table (seven days by his meals), with pages of figures before it. The table itself carries no calories: the user asked for that column to go. The coach still sees them while writing.
- Each food in a written week carries its own figures, copied from the food bank, so editing or deleting a food never rewrites a plan already given.
- Every food carries its household measures and starts at the usual one. The coach's rule: a plan written in grams is one nobody follows.
- The whole bank, the coach's table and Mankan's library together, is in the repository and loaded once by the migration. The owner decided this knowing the repository is public, and says Mankan agreed. Loading it at startup was dropped: foods the coach deletes would come back.
- What Mankan adds later is read by the worker once a day, only pages after the last one read; the form can look one up too.

## Tried and ruled out
- WeasyPrint: needs pango on the server.
- Blaming the sign-in flow: the stored sessions showed each account opening its own record.

## Watch out
- An open search list hides the rest of the page from assistive tech and from browser tests until it is closed.
In the code: app/services/workout_pdf.py, web/src/features/brand/SarmadWordmark.tsx, web/src/features/body/axis.ts
- SQLite gives a freed person id to the next person created. Anything left behind by a delete, above all a web session or password, would then belong to a stranger.
- Importing with pictures takes about 40 seconds and may hold the database's write lock. Pause the bots and worker, and rehearse on a copy first.

In the code: app/services/person_merge.py, scripts/merge_persons.py, scripts/import_laravel.py --same OLD=PERSON, persons.delete in app/services/persons.py.
- Mankan's search page is read as HTML. If its markup changes, a lookup finds nothing and the form still works by hand.

In the code: `app/services/meals.py` and `web/src/features/nutrition/week.ts` do the same sums, so change both. `app/services/food_lookup.py` reads Mankan, `app/services/nutrition_pdf.py` draws the table, `migrations/seed/foods.csv` is the bank, `foods.follow_library` reads new foods, `scripts/import_foods.py` loads a table by hand.
