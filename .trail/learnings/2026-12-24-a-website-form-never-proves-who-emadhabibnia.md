---
title: "A website form never proves who someone is, but one phone still makes only one student"
author: EmadHabibnia
date: 2026-12-24
branch: feat/site-registration
cost: { minutes: 9, tokens: 157335 }
id: l-37ba9642
scope: repo
status: active
src: agent
touches:
  - ".env.example"
  - README.fa.md
  - README.md
  - app/api/main.py
  - app/api/web.py
  - app/api/web_calories.py
  - app/api/web_catalog.py
  - app/api/web_site.py
  - app/bots/common/callbacks.py
  - app/bots/common/router.py
---

## Decided
- A phone typed on the website is a claim. A new account is made without it, and nothing in an existing student's file changes until the coach agrees.
- A second form from a phone that already made an account waits for the coach. It used to make a second account, so one person who ordered twice became two students.
- When the coach approves a payment, the typed phone goes on the file. By then he has dealt with the person, and without it the bots would make another record of them.
- Approving can open an online course, because payment without a course left a paying student with nothing running.
- Joining a form's account to a student is a button only for accounts a form made. A general merge stays a command, since merging into staff would give away coach access.

## Tried and ruled out
- Merging the two files automatically when the phone matches: anyone can type someone else's number.

## Watch out
- When two files are joined, the student's own sign-in and body facts win and the made account's are dropped. It cannot be undone.

In the code: `app/services/site_registrations.py` (`_known`, `join`, `_keep_phone`, `_open_term`), `app/services/person_merge.py`, `docs/site-forms.md`.
