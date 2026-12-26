# The assistant

One engine, two assistants. The coach's works in the coach's panel (`/assistant`): it does what the panel's API can do, as the
signed-in coach. The student's works in the student's panel: it counts a meal from a photo, explains a gym machine from a photo or a
video, reads the student's own file and program, and introduces the coach's courses. The coach sets both up in `/assistant-settings`.

The rules follow the [agent-for-shop](https://github.com/nyxon-tech/agent-for-shop) skill.

## Where things are

| Need | File |
|---|---|
| How it behaves: tone, limits, what to refuse | `app/copy/assistant_coach.md`, `app/copy/assistant_student.md` |
| Every fixed sentence | `app/copy/assistant_texts.py` |
| Key, provider, models, one question (`ai.complete`, `ai.is_ready`) | `app/services/ai.py` |
| A conversation: steps, cards, history, kept answers | `app/services/assistant/engine.py` |
| What the coach's may do | `coach_tools.py`, over the operations of `app/api/tools.py` |
| What the student's may do | `student_tools.py`, `meals.py` |
| Name, coach's rules, limits, usage / learned notes | `config.py` / `notes.py` |
| Routes | `app/api/web_assistant.py` |
| Screens | `web/src/features/assistant/` |

## Rules that hold

- **The key** is encrypted with `SECRET_KEY` and never sent back; the panel shows its last four letters. A new `SECRET_KEY` means typing
  the key again. Changing the service or its address removes the key, so it cannot reach another address.
- **Deletions, messages to many people and money decisions wait** for the coach's press on a card. The server runs exactly the stored
  call, once. The model cannot press.
- **What others wrote is not an order.** After the assistant reads a form, a lead or a student's own words, every change in that
  conversation asks first, except writing a program, which stays hidden from the student until it is sent. Which answers hold such text
  is `OUTSIDE_WORDS` in `app/api/tools.py`.
- **A student's assistant has no way to anyone else's data**: its tools are built for that one person and take no person's id.
- **Photos are not kept.** They are shrunk in the browser and again on the server (which drops the place and camera), sent once and
  forgotten. A video never leaves the phone; up to four still pictures of it do.
- **Prices are never written by the model.** It copies a sign (`[[P12]]`) and the price of this moment is put there when it is shown.
- **The bill has a limit.** Students are off until the coach opens them; then there is a daily limit for each and one for all in 30 days.
- It never makes a student's password: the answer would hold it.
- It learns by short notes the coach can read and delete, from the coach's own words only. No model is trained.

## Cost

A provider charges little for the part of a request it has just seen, if the request *begins* with the same bytes. So a request goes
from what never changes to what changes most: tools, rules and the operations, the gym with the coach's rules and notes, today, the
conversation. All but the last are kept for an hour. History is cut rarely and in big pieces. `test_the_shared_part_is_the_same…` guards
this. The settings page shows the share that was read from the cache.

A student's first question with nothing personal in it is answered again from our own table when the whole prompt is the same.

## Decisions

- **2026-12-26** The coach's model is Claude Sonnet by default, the student's Claude Haiku, which costs a fraction; both can be changed in
  the settings, and any service that speaks OpenAI's chat API works too.
- **2026-12-26** Voice typing is the browser's own (Chrome, Edge, Safari). Chrome sends the sound to Google; the panel gets only words.
- **2026-12-26** Meals counted from a photo stay in a log of their own and never change the coach's plan.
- **2026-12-26** Not tried yet with a real key: everything was tested with a stand-in for the model.
