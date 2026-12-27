"""Inline ("glass") keyboard builders — Telegram Bot API format, Bale-compatible.

Buttons carry Telegram colour `style`s (Bot API, Feb 2026): blue = register/order,
green = my classes/programs and contact links, red = contact menu-button and every
back/home navigation button. Bale does not support the field, so BotContext strips
`style` before sending there (the buttons still work, just uncoloured).
"""

from __future__ import annotations

from app.bots.common import callbacks as cb
from app.copy import assistant_texts, texts
from app.models import ContactLink

# Telegram button styles (Bot API, Feb 2026): coloured button backgrounds.
STYLE_PRIMARY = "primary"  # blue
STYLE_SUCCESS = "success"  # green
STYLE_DANGER = "danger"  # red


def _inline(rows: list[list[dict]]) -> dict:
    return {"inline_keyboard": rows}


def button(text: str, data: str, style: str | None = None) -> dict:
    btn = {"text": text, "callback_data": data}
    if style:
        btn["style"] = style
    return btn


def url_button(text: str, url: str, style: str | None = None) -> dict:
    btn = {"text": text, "url": url}
    if style:
        btn["style"] = style
    return btn


def copy_button(text: str, copy_value: str, style: str | None = None) -> dict:
    """A tap-to-copy button (Telegram `copy_text`) — used for phone/email."""
    btn = {"text": text, "copy_text": {"text": copy_value[:256]}}
    if style:
        btn["style"] = style
    return btn


# Telegram/Bale only accept these schemes for inline URL buttons; mailto:/tel:
# are rejected (Bad Request: BUTTON_URL_INVALID) and would fail the whole message.
_BUTTON_URL_SCHEMES = ("http://", "https://", "tg://")


def is_button_url(url: str) -> bool:
    return (url or "").lower().startswith(_BUTTON_URL_SCHEMES)


def _back_home(back_text: str = texts.BTN_BACK_TO_MENU, back_cb: str = cb.HOME) -> dict:
    """A red (danger) back/home navigation button."""
    return button(back_text, back_cb, STYLE_DANGER)


def _order_button(signup_url: str) -> dict:
    """«سفارش برنامه» opens the signup as a plain link (blue)."""
    if signup_url and is_button_url(signup_url):
        return url_button(texts.BTN_ORDER_PLAN, signup_url, STYLE_PRIMARY)
    return button(texts.BTN_ORDER_PLAN, cb.ORDER, STYLE_PRIMARY)


def main_menu(is_admin: bool = False, signup_url: str = "", assistant: bool = False) -> dict:
    """Main client menu: blue register/order, green my-classes/programs, red contact."""
    rows = [
        [button(texts.BTN_REGISTER_CLASS, cb.REGISTER, STYLE_PRIMARY),
         _order_button(signup_url)],
        [button(texts.BTN_MY_CLASSES, cb.COURSES, STYLE_SUCCESS),
         button(texts.BTN_MY_PLANS, cb.PROGRAMS, STYLE_SUCCESS)],
        [button(texts.BTN_CONTACT, cb.CONTACT, STYLE_DANGER)],
    ]
    if assistant:
        rows.append([button(assistant_texts.BTN_ASSISTANT, cb.assistant("hello"))])
    if is_admin:
        rows.append([button(texts.BTN_ADMIN_PANEL, cb.ADMIN)])
    return _inline(rows)


def back_to_menu() -> dict:
    return _inline([[_back_home()]])


def home_button() -> dict:
    """The single red «منوی اصلی» navigation button (to append under content)."""
    return _back_home(texts.BTN_HOME, cb.HOME)


def share_phone() -> dict:
    """Reply keyboard with a share-contact button (phone registration)."""
    return {
        "keyboard": [[{"text": texts.BTN_SHARE_PHONE, "request_contact": True}]],
        "resize_keyboard": True,
        "one_time_keyboard": True,
    }


def remove_keyboard() -> dict:
    return {"remove_keyboard": True}


def contact_links(links: list[ContactLink], support_copy: bool = False) -> dict:
    """Contact links keyboard. Web links → URL buttons; mailto:/tel: → tap-to-copy
    buttons when supported (Telegram), else omitted (caller shows them as text).
    Rendered buttons alternate blue/green; the back button is red."""
    rows: list[list[dict]] = []
    idx = 0
    for link in links:
        label = f"{link.icon + ' ' if link.icon else ''}{link.label}"
        style = STYLE_PRIMARY if idx % 2 == 0 else STYLE_SUCCESS
        if is_button_url(link.url):
            rows.append([url_button(label, link.url, style)])
            idx += 1
        elif support_copy:
            value = link.url.split(":", 1)[1] if ":" in link.url else link.url
            rows.append([copy_button(label, value, style)])
            idx += 1
    rows.append([_back_home()])
    return _inline(rows)


def plan_signup(url: str) -> dict:
    """The plan-order signup button — a plain URL link (opens the website)."""
    return _inline([[url_button(texts.BTN_PLAN_SIGNUP, url)], [_back_home()]])


def order_prompt(signup_url: str) -> dict:
    """Empty «برنامه‌های من» state: the same blue «سفارش برنامه» button + red back."""
    return _inline([[_order_button(signup_url)], [_back_home()]])


def course_list(items: list[tuple[int, str, str, bool]]) -> dict:
    """items: (course_id, class_title, what is left of it, whether anything is).

    Two glass buttons per course — the class name (right) and the remaining
    sessions (left) — coloured green while sessions remain and red once the
    course is used up, both opening the same course detail.
    """
    rows = []
    for course_id, title, left, running in items:
        style = STYLE_SUCCESS if running else STYLE_DANGER
        rows.append([
            button(title, cb.course(course_id), style),
            button(left, cb.course(course_id), style),
        ])
    rows.append([_back_home()])
    return _inline(rows)


def exit_button(course_id: int, label: str) -> dict:
    return button(label, cb.exit_reason(course_id))


def exit_reasons(course_id: int, reasons: dict[str, str]) -> dict:
    rows = [[button(label, cb.exit_reason(course_id, key))] for key, label in reasons.items()]
    rows.append([button(texts.BTN_BACK, cb.course(course_id), STYLE_DANGER)])
    return _inline(rows)


def course_detail_nav(course_id: int | None = None, extra: list[dict] | None = None) -> dict:
    rows = [extra] if extra else []
    if course_id is not None:
        rows.append([button(texts.BTN_SCHEDULE, cb.schedule(course_id), STYLE_SUCCESS)])
    rows.append([button(texts.BTN_BACK, cb.COURSES, STYLE_DANGER)])
    rows.append([_back_home(texts.BTN_HOME, cb.HOME)])
    return _inline(rows)


def session_grid(grid_rows: list[list[dict]], course_id: int, page: int, pages: int) -> dict:
    """The client's read-only grid: inert three-cell rows + paging + navigation."""
    rows = list(grid_rows)
    nav: list[dict] = []
    if page > 1:
        nav.append(button("◀️", cb.schedule(course_id, page - 1)))
    if page < pages:
        nav.append(button("▶️", cb.schedule(course_id, page + 1)))
    if nav:
        rows.append(nav)
    rows.append([button(texts.BTN_BACK, cb.course(course_id), STYLE_DANGER)])
    rows.append([_back_home(texts.BTN_HOME, cb.HOME)])
    return _inline(rows)


def program_list(
    items: list[tuple[int, str]], packages: list[tuple[int, str]] | None = None
) -> dict:
    """items: (assignment_id, label) — the label leads with what the program holds.
    packages: (package_id, label), listed first."""
    rows = [[button(label, cb.package(package_id))] for package_id, label in packages or []]
    rows += [[button(label, cb.program(assignment_id))] for assignment_id, label in items]
    rows.append([_back_home()])
    return _inline(rows)


def package_items(package_id: int, items: list[tuple[int, str]]) -> dict:
    """A package's screen: items: (item_id, label), one button each, sent on tap."""
    rows = [[button(label, cb.package_item(package_id, item_id))] for item_id, label in items]
    rows.append([button(texts.BTN_BACK, cb.PROGRAMS, STYLE_DANGER)])
    rows.append([_back_home(texts.BTN_HOME, cb.HOME)])
    return _inline(rows)


def program_detail_nav() -> dict:
    return _inline([
        [button(texts.BTN_BACK, cb.PROGRAMS, STYLE_DANGER)],
        [_back_home(texts.BTN_HOME, cb.HOME)],
    ])


def admin_menu() -> dict:
    """The admin panel main menu (shown only to authorized owners).

    Layout follows the coach's own priority: the two catalogs side by side on
    top, then ورزشکاران — the hub every day-to-day task is reached through — with
    the weekly timetable and the follow-ups («📇 پیگیری‌ها») side by side right
    under it.
    """
    return _inline(
        [
            [button(texts.BTN_ADMIN_CLASSES, cb.admin("classes"), STYLE_PRIMARY),
             button(texts.BTN_ADMIN_PLANS, cb.admin("plans"), STYLE_PRIMARY)],
            [button(texts.BTN_ADMIN_STUDENTS, cb.admin("students"), STYLE_SUCCESS)],
            [button(texts.BTN_ADMIN_WEEK, cb.admin("week"), STYLE_SUCCESS),
             button(texts.BTN_ADMIN_CRM, cb.admin("crm"), STYLE_SUCCESS)],
            [button(texts.BTN_ADMIN_ATTENDANCE, cb.admin("attend")),
             button(texts.BTN_ADMIN_PAYMENTS, cb.admin("pay"))],
            [button(texts.BTN_ADMIN_NOTIFY, cb.admin("notify")),
             button(texts.BTN_ADMIN_SETTINGS, cb.admin("settings"))],
            [button(texts.BTN_ADMIN_CONTACTS, cb.admin("contacts")),
             button(texts.BTN_ADMIN_START, cb.admin("start"))],
            [button(texts.BTN_ADMIN_EXIT, cb.HOME, STYLE_DANGER)],
        ]
    )
