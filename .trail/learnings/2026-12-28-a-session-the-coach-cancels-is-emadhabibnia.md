---
title: "A session the coach cancels is given back as time, never as money off the next course"
author: EmadHabibnia
date: 2026-12-28
branch: fix/no-cancel-credit
cost: { minutes: 8, tokens: 120756 }
id: l-cbf0e6af
scope: repo
status: active
src: agent
touches:
  - README.fa.md
  - README.md
  - app/api/web_assistant.py
  - app/bots/common/assistant.py
  - app/bots/common/callbacks.py
  - app/bots/common/client_flow.py
  - app/bots/common/keyboards.py
  - app/bots/common/router.py
  - app/copy/assistant_texts.py
  - app/core/config.py
---

## Decided
A coach-cancelled session only adds a make-up session to the end of the same course. Renewal takes nothing off the next course's price.
## Tried and ruled out
From August to December 2026 renewal also credited one session's price per cancelled session. It paid the client twice (the make-up session was already held), the coach did not expect it, and the renewal dialog never mentioned it.
## Watch out
Correcting the attendance after the renewal did not change the credit, because it was stored as a payment. Old credits stay in the payment history; undo one only with a negative payment row.
In the code: `renew` in app/services/courses.py.
