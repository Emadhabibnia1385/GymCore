---
title: "Program PDFs are drawn with fpdf2, and the brand is the green Sarmad wordmark"
author: EmadHabibnia
date: 2026-12-23
branch: main
cost: { minutes: 59, tokens: 701134 }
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

## Tried and ruled out
- WeasyPrint: needs pango on the server.
- Blaming the sign-in flow: the stored sessions showed each account opening its own record.

## Watch out
- An open search list hides the rest of the page from assistive tech and from browser tests until it is closed.
In the code: app/services/workout_pdf.py, web/src/features/brand/SarmadWordmark.tsx, web/src/features/body/axis.ts
- SQLite gives a freed person id to the next person created. Anything left behind by a delete, above all a web session or password, would then belong to a stranger.
- Importing with pictures takes about 40 seconds and may hold the database's write lock. Pause the bots and worker, and rehearse on a copy first.

In the code: app/services/person_merge.py, scripts/merge_persons.py, scripts/import_laravel.py --same OLD=PERSON, persons.delete in app/services/persons.py.
