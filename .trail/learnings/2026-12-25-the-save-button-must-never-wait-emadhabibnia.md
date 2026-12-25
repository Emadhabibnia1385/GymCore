---
title: The save button must never wait for the exercise bank
author: EmadHabibnia
date: 2026-12-25
branch: fix/light-exercise-pictures
cost: { minutes: 10, tokens: 295988 }
id: l-2bdbf2c1
scope: repo
status: active
src: agent
touches:
  - app/api/web_workouts.py
  - app/db/session.py
  - tests/test_db_session.py
  - app/services/exercises.py
---

## Decided
A picker is given only its best 30 matches with small still pictures, and saving a program marks the lists as old without fetching them again.

Why: one typed letter matched thousands of exercises, and the picker's avatar downloads the picture of every row it is given, even after the list closes. The coach's browser fetched about 800 MB of moving pictures. His program was saved at once, but the button kept turning for 15 minutes because it waited for the exercise list, which was queued behind the pictures.

## Tried and ruled out
Lazy loading does not help inside the picker: its avatar loads pictures by itself, not through a lazy image tag.

## Watch out
A slow save may already be saved: compare the time of the PUT in the web server's log with the next list request before looking at the server.

In the code: `useExerciseSearch.ts`, `shared/search.ts`, `refreshLists` in `BuilderPage.tsx`, `small_path` in `app/services/exercises.py`.
