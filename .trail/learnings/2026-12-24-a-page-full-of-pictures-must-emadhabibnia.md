---
title: A page full of pictures must not use up the database connections
author: EmadHabibnia
date: 2026-12-24
branch: fix/pictures-block-saving
cost: { minutes: 1, tokens: 1976 }
id: l-c17e4706
scope: repo
status: active
src: agent
touches:
  - app/db/session.py
---

## Decided
On SQLite every request opens its own connection instead of sharing a small pool. Picture requests also give theirs back before the file is sent.

Why: opening the exercise list asks for hundreds of pictures at once. They took all 15 pooled connections, the waiting requests held all 40 worker threads, and giving a connection back needs a worker thread too. Nothing could move, so saving and even signing in hung until the service was restarted.

## Tried and ruled out
Load tests with an ordinary HTTP client did not show it: they send requests gradually. It only appears when a few hundred arrive in the same instant, as they do from a browser behind nginx.

## Watch out
A larger pool alone only moves the limit. On Postgres the pool must stay larger than the number of worker threads.

In the code: `app/db/session.py` (`NullPool`), `tests/test_db_session.py`; the sign in the log is `QueuePool limit of size 5 overflow 10 reached`.
