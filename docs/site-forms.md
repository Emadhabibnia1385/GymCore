# Website forms

A coach's website can send its registration forms here. A new visitor gets an account at the end of the
form, starts the Telegram or Bale bot with a one-time link, and sends the payment receipt in the panel.
Nothing about one website is in the code: the website decides what each form means.

For WordPress with Gravity Forms, use the plugin in
[`integrations/wordpress/gymcore-forms`](../integrations/wordpress/gymcore-forms). Any other website can
call the same API from its **server** — never from a browser, where the key would be public.

## Turning it on

In the panel open «تنظیمات» → «اتصال به وب‌سایت» and press «ساخت کلید». The key is shown once and only its hash
is kept; a new key ends the old one. Without a key the API is closed (503).

| `.env` | |
|---|---|
| `APP_BASE_URL` | The panel's address, for the sign-in link. |
| `SITE_API_KEY` | Optional: a key fixed on the server (`openssl rand -hex 32`). It works beside the panel's own. |
| `TELEGRAM_BOT_USERNAME`, `BALE_BOT_USERNAME` | Optional: the bots are asked for their own names. |

The card number students see is the `card_number` setting, as in the bot.

## `POST /api/site/registrations`

```http
Authorization: Bearer <the key>
Idempotency-Key: <one fixed value per form entry, 3 to 200 characters>
Content-Type: application/json
```

```json
{
  "version": 1,
  "mode": "live",
  "intent": "SIGNUP",
  "form_title": "Online coaching",
  "submitted_at": "2026-12-24T08:30:00Z",
  "person": {"name": "…", "phone": "0912…", "email": null, "gender": "FEMALE",
             "birth_date": "1374-01-23", "height_cm": 165, "job": null, "goal": null},
  "measurement": {"weight": 60.5, "waist": 70},
  "answers": [{"label": "Injuries", "value": "none"}, {"label": "Days", "value": ["Sat", "Mon"]}],
  "files": [{"label": "Photos", "url": "https://…"}],
  "order": {"product": "Three months", "amount": 1400000, "coupon": null, "payment_method": null}
}
```

- `intent`: `LEAD` (call me back; no account), `SIGNUP` or `RENEWAL`.
- `mode`: `live` while the visitor waits, `retry` when sending again later, `import` for old entries.
- `amount` is whole **Toman**. `0` is a free order. No `order` means nothing was bought.
- A birth year under 1500 is Jalali. `measurement` takes weight, chest, waist, abdomen, hip, thigh, calf,
  biceps and wrist. A date or size that makes no sense is left out; the form is still accepted.
- `answers` are shown to the coach as they are. Files are not downloaded: the coach gets the link.

| Answer | Meaning |
|---|---|
| `201` `created` | `username`, `password`, `login_url`, `telegram_url`, `bale_url`. Show them **once**; never store or log them. |
| `200` `existing` | The phone belongs to a student, or was typed on an earlier form that already made one. No account data is returned; the coach confirms the match. |
| `200` `received` | Kept: a lead, an import, a retry, or an entry that had already arrived. |
| `401`, `422` | Wrong key, wrong format. Sending the same thing again will not help. |
| `429`, `503`, no answer | Try again later with the same `Idempotency-Key` and `mode: retry`. |

At most 60 forms an hour; imports are not counted.

## One list of courses

The panel is the main place: under «دوره‌ها و فرم سفارش» the coach keeps the courses, their prices, the
package each one opens, and the questions an order asks. A student can order there without the website:
the sign-in page has a «سفارش دوره» button while something is for sale, and `<panel>/login?order=true`
goes straight to it. A website can use the same list:

- `GET /api/site/catalog` returns the active courses: `[{"id", "title", "description", "price"}]`, in Toman.
- `POST /api/site/catalog` with `{"products": [{"title", "price"}], "questions": [{"label", "kind",
  "options", "required"}]}` copies a website's own list in once. `kind` is `TEXT`, `LONG`, `CHOICE` or
  `MULTI`. Only what is missing (by title or label) is added; nothing in the panel changes.

An order whose `product` is a course's title is joined to that course, so its package is offered. The price
of an order made in the panel is always the panel's. A coupon is only text: the coach checks it and corrects
the amount when approving.

## What is trusted

- **A number that is not a mobile phone** is kept as the first answer, and is in the coach's bot message and a
  lead's follow-up, so the coach can still read it.
- **The phone in a form proves nothing.** A new account is made without it. When it matches a student,
  nothing in that student's file changes until the coach presses «وصل کن».
- **The bot link is one-time**, for seven days, once in each messenger. The bot names the account and asks
  before joining. Two people with a history each are never merged automatically; the coach gets a follow-up.
- **The password is returned once** and kept only as a hash. If the website misses the answer, a retry does
  not return it; the coach gets a follow-up to hand over access.
- **An order is paid once.** The status and the payment are written in one transaction.

## In the panel

«ثبت‌نام‌های سایت» lists what needs a decision: match a form with a student, look at the receipt, change the
amount if needed, choose the package to open, approve, or reject with a reason. The student sees the order
and sends the receipt on their first page. The coach's bot tells him when a form or an order arrives.

- **Approving** records the payment. When the course has a length in days, it also opens an online course of that
  length, starting today or after the one that is running, with the payment on it. The phone typed in the form is
  put on the student's file if the file has none and nobody else has that number.
- **«ورزشکار خودت است؟»** joins the form to a student the coach picks, when the phone does not show it. If the form
  already made an account, the two files become one: the student's own sign-in and body facts win, what they lack
  comes from the form, and the made account is removed. This cannot be undone.

## WordPress plugin

1. In the panel, «اتصال به وب‌سایت» → «دانلود افزونهٔ وردپرس». Install that zip from Plugins → Add New → Upload.
2. In Settings → GymCore Forms, type the panel's address and the key. A key in `wp-config.php`
   (`define( 'GYMCORE_FORMS_KEY', '…' );`) is used instead when it is there.
3. On the same page, say for each form what it is for and which field holds what: name, mobile, weight, product.
   The page guesses from the fields' labels; check it and save. No code is needed.

The choices are kept as JSON, which the «پیشرفته» box shows and takes:

```json
{
  "2": {
    "intent": "SIGNUP",
    "confirmation": "append",
    "person": {"name": ["1", "3"], "phone": "6", "gender": "4", "birth_date": "51"},
    "gender_values": {"مرد": "MALE", "زن": "FEMALE"},
    "measurement": {"weight": "10"},
    "order": {"product": "32", "total": "33", "coupon": "46", "payment_method": "53", "divide": 10}
  }
}
```

«دوره و قیمت از پنل خوانده شود» (`"catalog": true` in `order`) fills the form's product field from the panel's list (kept for five minutes; when
the panel can't be reached, the last list is used). First press «کپی به پنل» on the settings page, which
copies the forms' courses, prices and questions to the panel.

`divide` is `10` when the website's prices are in Rial. `confirmation` is `append` (after the form's own
message) or `replace`. Fields that are not mapped are sent as answers. A failed or cut-off entry is tried again after
5 minutes, 30 minutes, 2, 12 and 24 hours. The words the visitor reads can be changed with the
`gymcore_forms_texts` filter. Its tests need only PHP: `php integrations/wordpress/tests/test.php`.
