"""Admin section: student management (search, create, profile, pause/activate).

Students are split into two tabs — حضوری (in-person: courses, the session grid)
and غیرحضوری (online: programs only). A search covers both.
"""

from __future__ import annotations

from app.admin import common
from app.admin.common import AdminReq
from app.copy import admin_texts as A
from app.copy import crm_texts, texts
from app.core.exceptions import ConflictError, ValidationError
from app.core.jalali import format_jalali
from app.models import CourseStatus, Role, StudentType
from app.services import courses as courses_service
from app.services import crm as crm_service
from app.services import notifications as notify_service
from app.services import packages as packages_service
from app.services import persons as persons_service
from app.services import plans as plans_service
from app.services import schedule as schedule_service

_EDIT_FIELDS = ("edit_name", "edit_phone", "edit_phone2")
_EDIT_PROMPTS = {
    "edit_name": A.ASK_EDIT_NAME,
    "edit_phone": A.ASK_EDIT_PHONE,
    "edit_phone2": A.ASK_EDIT_PHONE2,
}

_PER_PAGE = 6
_STYLE_SELECTED = "success"  # green on Telegram; Bale strips it (the ✅ stays)

# Tab codes in callback data (Telegram caps callback_data at 64 bytes).
_TYPE_CODES = {"I": StudentType.IN_PERSON, "O": StudentType.ONLINE}
_CODE_OF = {kind: code for code, kind in _TYPE_CODES.items()}
_PLATFORM_LABELS = {"TELEGRAM": "تلگرام", "BALE": "بله"}


def handle_callback(req: AdminReq, args: str) -> None:
    action, _, rest = (args or "").partition(":")
    if action in ("", "list"):
        _list(req, page=1)
    elif action == "page":
        _list(req, page=common.parse_count(rest) or 1)
    elif action == "tab":
        code, _, tail = rest.partition(":")
        _, _, page = tail.partition(":")  # the pager appends "page:<n>"
        kind = _TYPE_CODES.get(code, StudentType.IN_PERSON)
        _list(req, page=common.parse_count(page) or 1, kind=kind)
    elif action == "view" and rest.isdigit():
        _profile(req, int(rest))
    elif action == "new":
        # Created in the tab it was started from (in-person when none is given).
        code = rest if rest in _TYPE_CODES else "I"
        common.prompt(req, A.ASK_STUDENT_NAME, "students:new_name", {"type": code})
    elif action == "search":
        common.prompt(req, A.STUDENTS_HINT, "students:search", {})
    elif action == "new_phone_skip":
        state = req.store.get(req.ctx.platform, req.chat_id)
        data = state.data if state else {}
        _create(req, data.get("name"), None, data.get("type"))
    elif action == "del_confirm" and rest.isdigit():
        person = persons_service.get(req.db, int(rest))
        common.render(
            req,
            A.CONFIRM_DELETE_STUDENT.format(name=person.name),
            common.inline([[
                common.button(A.BTN_YES_DELETE, "students", "del", person.id),
                common.button(A.CANCEL, "students", "view", person.id),
            ]]),
        )
    elif action == "msg" and rest.isdigit():
        person = persons_service.get(req.db, int(rest))
        if not person.identities:
            _profile(req, person.id, flash=A.STUDENT_NO_ACCOUNT)
        else:
            common.prompt(req, A.ASK_STUDENT_MESSAGE, f"students:msg:{person.id}", {})
    elif action == "edit" and rest.isdigit():
        _edit_menu(req, int(rest))
    elif action == "type" and rest.isdigit():
        person = persons_service.get(req.db, int(rest))
        new_type = _other_type(person.student_type)
        persons_service.update(req.db, person.id, student_type=new_type)
        _profile(req, person.id, flash=A.TYPE_CHANGED.format(type=A.TYPE_LABELS[new_type.value]))
    elif action in _EDIT_FIELDS and rest.isdigit():
        common.prompt(req, _EDIT_PROMPTS[action], f"students:{action}", {"id": int(rest)},
                      keyboard=_edit_keyboard(action, int(rest)))
    elif action == "clear":
        field, _, id_str = rest.partition(":")
        if field in ("edit_phone", "edit_phone2") and id_str.isdigit():
            _apply_edit(req, field, int(id_str), A.CLEAR_WORD)
    elif action == "del" and rest.isdigit():
        kind = persons_service.get(req.db, int(rest)).student_type
        persons_service.delete(req.db, int(rest))
        _list(req, kind=kind)
    else:
        _list(req)


def handle_message(req: AdminReq, message: dict, substep: str, state) -> None:
    text = (message.get("text") or "").strip()
    if substep == "new_name":
        if not text:  # keep the tab it was started from while asking again
            common.prompt(req, A.ASK_STUDENT_NAME, "students:new_name", state.data)
            return
        common.prompt(
            req, A.ASK_STUDENT_PHONE, "students:new_phone",
            {"name": text, "type": state.data.get("type")},
            keyboard=common.skip_keyboard(("students", "new_phone_skip")),
        )
    elif substep == "new_phone":
        _create(req, state.data.get("name"), text or None, state.data.get("type"))
    elif substep == "search":
        _list(req, page=1, query=text)
    elif substep.startswith("msg:"):
        _, _, id_str = substep.partition(":")
        if not id_str.isdigit():
            common.clear(req)
            _list(req)
            return
        if text:
            person = persons_service.get(req.db, int(id_str))
            notify_service.notify_person(req.db, person, A.COACH_MESSAGE.format(text=text))
            common.send(req, A.MESSAGE_SENT)
        common.clear(req)
        _profile(req, int(id_str))
    elif substep in _EDIT_FIELDS:
        _apply_edit(req, substep, state.data.get("id"), text)
    else:
        common.clear(req)
        _list(req)


def _other_type(kind: StudentType) -> StudentType:
    return StudentType.ONLINE if kind == StudentType.IN_PERSON else StudentType.IN_PERSON


def _create(
    req: AdminReq, name: str | None, phone: str | None, type_code: str | None = None
) -> None:
    if not name:
        common.render(req, A.CANCELLED)
        return
    person = persons_service.create(
        req.db, name=name, phone=phone, role=Role.CLIENT,
        student_type=_TYPE_CODES.get(type_code or "", StudentType.IN_PERSON),
    )
    common.clear(req)
    _profile(req, person.id)


def _edit_menu(req: AdminReq, person_id: int) -> None:
    """Pick which field of a student to edit."""
    person = persons_service.get(req.db, person_id)
    body = (
        f"{A.EDIT_STUDENT_TITLE}\n\n"
        f"👤 {person.name}\n"
        f"{A.LABEL_STUDENT_TYPE}: {A.TYPE_LABELS[person.student_type.value]}\n"
        f"{A.LABEL_PHONE}: {person.phone or '-'}\n"
        f"{A.LABEL_PHONE2}: {person.phone2 or '-'}"
    )
    rows = [
        [common.button(A.BTN_EDIT_NAME, "students", "edit_name", person.id)],
        [
            common.button(A.BTN_EDIT_PHONE, "students", "edit_phone", person.id),
            common.button(A.BTN_EDIT_PHONE2, "students", "edit_phone2", person.id),
        ],
        [common.button(
            A.BTN_MOVE_TO_TYPE.format(type=A.TYPE_LABELS[_other_type(person.student_type).value]),
            "students", "type", person.id,
        )],
    ]
    common.render(req, body, common.with_back(rows, ("students", "view", person.id)))


def _edit_keyboard(field: str, person_id: int) -> dict:
    """Under an edit prompt: a phone can be removed with a tap; a name cannot."""
    rows = []
    if field != "edit_name":
        rows.append([common.button(A.BTN_CLEAR_PHONE, "students", "clear", field, person_id)])
    rows.append([common.button(A.CANCEL, "students", "edit", person_id, style="danger")])
    return common.inline(rows)


def _apply_edit(req: AdminReq, field: str, person_id: int | None, text: str) -> None:
    if not person_id:
        common.clear(req)
        _list(req)
        return
    value = "" if text == A.CLEAR_WORD else text
    try:
        if field == "edit_name":
            if not value:
                common.prompt(req, A.ASK_EDIT_NAME, "students:edit_name", {"id": person_id},
                              keyboard=_edit_keyboard("edit_name", person_id))
                return
            persons_service.update(req.db, person_id, name=value)
        elif field == "edit_phone":
            persons_service.update(req.db, person_id, phone=value)
        else:  # edit_phone2
            persons_service.update(req.db, person_id, phone2=value)
    except (ValidationError, ConflictError) as exc:
        common.prompt(
            req, f"⚠️ {exc}\n{_EDIT_PROMPTS[field]}", f"students:{field}", {"id": person_id},
            keyboard=_edit_keyboard(field, person_id),
        )
        return
    common.clear(req)
    _profile(req, person_id)


def _list(
    req: AdminReq,
    page: int = 1,
    query: str | None = None,
    kind: StudentType = StudentType.IN_PERSON,
) -> None:
    """One tab of the student list, or a search across both tabs.

    In-person students carry their active course's remaining sessions, sorted
    fewest first so whoever needs a renewal is on top. Online students carry how
    many programs they have.
    """
    searching = bool(query)
    stmt = persons_service.search_stmt(Role.CLIENT, query, None if searching else kind)
    enriched = []
    for person in req.db.scalars(stmt):
        if person.student_type == StudentType.ONLINE:
            count = len(plans_service.list_assignments(
                req.db, person_id=person.id, only_active=True
            ))
            bundles = len(packages_service.list_for_person(req.db, person.id))
            parts = [A.PROGRAM_COUNT.format(n=count)] if count else []
            if bundles:
                parts.append(A.PACKAGE_COUNT.format(n=bundles))
            label = " · ".join(parts) or A.NO_PROGRAM
            enriched.append((person, (2, 0), label))
            continue
        active = courses_service.active_course(req.db, person.id)
        if active is not None:
            if active.is_term:
                enriched.append((person, (1, 0), schedule_service.class_schedule_label(active)))
                continue
            remaining = courses_service.remaining_sessions(req.db, active)
            enriched.append((person, (0, remaining), A.SESSIONS_LEFT.format(n=remaining)))
        elif req.db.scalar(courses_service.list_stmt(person.id, CourseStatus.FINISHED).limit(1)):
            # Their course just ended: next in line for a renewal.
            enriched.append((person, (1, 0), A.COURSE_ENDED))
        else:
            enriched.append((person, (2, 0), A.NO_COURSE))
    enriched.sort(key=lambda row: row[1])

    pages = max((len(enriched) + _PER_PAGE - 1) // _PER_PAGE, 1)
    page = max(min(page, pages), 1)
    window = enriched[(page - 1) * _PER_PAGE: page * _PER_PAGE]

    counts = persons_service.count_by_type(req.db)
    tabs = []
    for tab in StudentType:
        label = f"{A.TYPE_LABELS[tab.value]} ({counts[tab]})"
        selected = tab == kind and not searching
        tabs.append(common.button(
            A.TAB_SELECTED.format(label=label) if selected else label,
            "students", "tab", _CODE_OF[tab],
            style=_STYLE_SELECTED if selected else None,
        ))
    top = [
        tabs,
        [
            common.button(A.BTN_NEW_STUDENT, "students", "new", _CODE_OF[kind]),
            common.button(A.BTN_SEARCH, "students", "search"),
        ],
    ]
    item_rows = []
    for person, _remaining, label in window:
        name = person.name
        if searching:  # a search mixes both tabs, so say which each one is in
            name = f"{A.TYPE_LABELS[person.student_type.value].split()[0]} {name}"
        item_rows.append([
            common.button(name, "students", "view", person.id),
            common.button(label, "students", "view", person.id),
        ])
    title = A.STUDENTS_TITLE if searching else f"{A.STUDENTS_TITLE} — {A.TYPE_LABELS[kind.value]}"
    if enriched:
        body = f"{title}\n{A.STUDENTS_HINT}"
    else:
        body = f"{title}\n\n{A.NOTHING if searching else A.NO_STUDENTS_OF_TYPE}"
    base = ("students",) if searching else ("students", "tab", _CODE_OF[kind])
    common.render(req, body, common.pager(top + item_rows, page, pages, base))


def _profile(req: AdminReq, person_id: int, flash: str | None = None) -> None:
    """That student's own menu — the hub every per-student action hangs off.

    The primary action is always on top: the session grid when the student has
    an active course; otherwise «ارسال برنامه» for an online student and
    «دوره جدید» for an in-person one.
    """
    person = persons_service.get(req.db, person_id)
    active = courses_service.active_course(req.db, person.id)

    lines = [
        f"👤 {person.name}",
        f"{A.LABEL_STUDENT_TYPE}: {A.TYPE_LABELS[person.student_type.value]}",
        f"{A.LABEL_PHONE}: {person.phone or '-'}",
    ]
    if flash:
        lines.insert(0, f"{flash}\n")
    if person.phone2:
        lines.append(f"{A.LABEL_PHONE2}: {person.phone2}")
    platforms = sorted({identity.platform.value for identity in person.identities})
    if platforms:
        linked = "، ".join(_PLATFORM_LABELS.get(p, p) for p in platforms)
        lines.append(f"{A.LABEL_LINKED}: {linked}")
    lines.append("")
    if active is not None:
        consumed = courses_service.consumed_sessions(req.db, active.id)
        lines.append(f"📚 {A.LABEL_ACTIVE_COURSE}: {active.class_type.title}")
        if not active.is_term:
            lines.append(f"🎟 {A.LABEL_SESSIONS}: {consumed}/{active.sessions_total}")
        label = texts.LABEL_END if active.is_term else texts.LABEL_TRAINING_DAYS
        lines.append(f"🗓 {label}: {schedule_service.class_schedule_label(active)}")
    else:
        lines.append(f"📚 {A.NO_ACTIVE_COURSE}")
    upcoming = crm_service.open_follow_ups(req.db, person.id)
    if upcoming:
        lines.append(f"⏰ {crm_texts.LABEL_NEXT_FOLLOW_UP}: {format_jalali(upcoming[0].due_on)}")
    lines.append("")
    lines.append(A.STUDENT_MENU_HINT)

    rows: list[list[dict]] = []
    if active is not None and not active.is_term:
        rows.append([common.button(A.BTN_STUDENT_GRID, "attend", "course", active.id)])
    elif person.student_type == StudentType.ONLINE:
        rows.append([common.button(A.BTN_ASSIGN_PLAN, "plans", "assign", person.id)])
    else:
        rows.append([common.button(A.BTN_NEW_COURSE_FOR, "courses", "new", person.id)])
    rows.append([
        common.button(A.BTN_COURSES, "courses", "client", person.id),
        common.button(A.BTN_PROGRAMS, "plans", "client", person.id),
    ])
    rows.append([
        common.button(A.BTN_PAYMENTS, "pay", "client", person.id),
        common.button(A.BTN_SEND_MESSAGE, "students", "msg", person.id),
    ])
    # «📇 پیگیری‌ها» for this student: what was said, and when to call next.
    notes = crm_service.count_notes(req.db, person.id)
    rows.append([
        common.button(
            crm_texts.BTN_NOTES_COUNT.format(n=notes) if notes else crm_texts.BTN_NOTES,
            "crm", "notes", person.id, "p",
        ),
        common.button(crm_texts.BTN_FOLLOW_UP, "crm", "pfu", person.id, "p"),
    ])
    rows.append([
        common.button(A.BTN_EDIT_STUDENT, "students", "edit", person.id),
        common.button(A.BTN_DELETE_STUDENT, "students", "del_confirm", person.id),
    ])
    rows.append([common.button(A.BACK, "students", "tab", _CODE_OF[person.student_type])])
    common.render(req, "\n".join(lines), common.inline(rows))
