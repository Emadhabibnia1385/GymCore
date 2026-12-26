"""The session grid: weekly pattern, numbering, and the extra-row rule.

The rules being pinned down here are the coach's, from the paper table:
حاضر and غیبت غیرمجاز burn a session and take the next number; غیبت مجاز /
لغو مربی / تعطیلی burn nothing and push one extra row onto the end.
"""

from datetime import date, timedelta

import pytest

from app.bots.common import callbacks as cb
from app.bots.common import grid
from app.bots.common.client import BotApiError
from app.copy import admin_texts as A
from app.copy import texts
from app.core import clock
from app.core.exceptions import ValidationError
from app.models import AttendanceEvent, AttendanceStatus, CourseStatus, Platform, Role
from app.services import attendance as attendance_service
from app.services import classes as classes_service
from app.services import courses as courses_service
from app.services import persons as persons_service
from app.services import schedule as schedule_service
from tests.fakes import (
    button_texts,
    callback_update,
    last_markup,
    last_text,
    make_dispatcher,
    message_update,
    register,
)

OWNER = 111
CHAT = 900

# 1405/05/03 = 2026-07-25, a Saturday (شنبه) — pattern شنبه/دوشنبه/چهارشنبه.
START = date(2026, 7, 25)
PATTERN = "0,2,4"


def _course(db, sessions_total=6, allowed=2, weekdays=PATTERN, name="ورزشکار جدول"):
    client = persons_service.create(db, name=name, role=Role.CLIENT)
    class_type = classes_service.list_class_types(db, only_active=True)[0]
    course = courses_service.create(
        db,
        client_id=client.id,
        class_type_id=class_type.id,
        sessions_total=sessions_total,
        allowed_absence=allowed,
        start_date=START,
        weekdays=weekdays,
    )
    return client, course


def _record(db, course_id, session_date, status, note=None):
    attendance_service.record(db, course_id, session_date, status, note=note, notify=False)


# --- weekday arithmetic ---


def test_persian_weekday_indexes():
    assert schedule_service.persian_weekday(START) == 0  # شنبه
    assert schedule_service.weekday_name(START) == "شنبه"
    assert schedule_service.weekday_name(date(2026, 7, 31)) == "جمعه"


def test_weekday_pattern_round_trips():
    assert schedule_service.parse_weekdays("4,0,2") == [0, 2, 4]
    assert schedule_service.format_weekdays({4, 0, 2}) == "0,2,4"
    assert schedule_service.parse_weekdays("9,x,-1") == []  # garbage is dropped
    assert schedule_service.weekdays_label(PATTERN) == "شنبه، دوشنبه، چهارشنبه"


def test_courses_without_a_pattern_fall_back_to_the_start_weekday(db):
    _, course = _course(db, weekdays=None)
    assert schedule_service.course_weekdays(course) == [0]
    slots = schedule_service.build(db, course)
    assert all(slot.date.weekday() == START.weekday() for slot in slots)


# --- grid shape ---


def test_grid_follows_the_weekly_pattern(db):
    _, course = _course(db, sessions_total=6)
    slots = schedule_service.build(db, course)
    assert len(slots) == 6
    assert [s.date for s in slots[:4]] == [
        date(2026, 7, 25),  # شنبه
        date(2026, 7, 27),  # دوشنبه
        date(2026, 7, 29),  # چهارشنبه
        date(2026, 8, 1),   # شنبه
    ]
    assert [s.weekday for s in slots[:3]] == ["شنبه", "دوشنبه", "چهارشنبه"]
    assert all(slot.status is None and not slot.recorded for slot in slots)


def test_pending_slots_render_as_waiting(db):
    _, course = _course(db)
    slots = schedule_service.build(db, course)
    assert grid.status_cell(slots[0]) == grid.PENDING_CELL


def test_numbering_counts_only_consuming_outcomes(db):
    _, course = _course(db, sessions_total=6)
    _record(db, course.id, date(2026, 7, 25), AttendanceStatus.PRESENT)
    _record(db, course.id, date(2026, 7, 27), AttendanceStatus.ABSENT_ALLOWED)
    _record(db, course.id, date(2026, 7, 29), AttendanceStatus.PRESENT)
    _record(db, course.id, date(2026, 8, 1), AttendanceStatus.ABSENT_UNAUTHORIZED)

    slots = schedule_service.build(db, course)
    assert [s.session_no for s in slots[:4]] == [1, None, 2, 3]
    assert grid.status_cell(slots[0]) == "جلسه 1"
    assert grid.status_cell(slots[1]) == "غیبت مجاز"
    assert grid.status_cell(slots[3]) == "غایب 3"
    # Outcome is carried by the row colour now, not an emoji.
    assert grid.status_style(slots[0]) == "success"   # حاضر → green
    assert grid.status_style(slots[1]) == "primary"   # غیبت مجاز → blue
    assert grid.status_style(slots[3]) == "danger"    # غیبت غیرمجاز → red


def test_allowed_absence_adds_an_extra_row(db):
    """غیبت مجاز doesn't burn a session, so the client gets one more date."""
    _, course = _course(db, sessions_total=6)
    assert len(schedule_service.build(db, course)) == 6

    _record(db, course.id, date(2026, 7, 25), AttendanceStatus.ABSENT_ALLOWED)
    slots = schedule_service.build(db, course)
    assert len(slots) == 7  # one recorded + six still owed
    assert sum(1 for s in slots if not s.recorded) == 6
    assert courses_service.remaining_sessions(db, course) == 6


def test_unauthorized_absence_does_not_add_a_row(db):
    _, course = _course(db, sessions_total=6)
    _record(db, course.id, date(2026, 7, 25), AttendanceStatus.ABSENT_UNAUTHORIZED)
    slots = schedule_service.build(db, course)
    assert len(slots) == 6
    assert courses_service.remaining_sessions(db, course) == 5


def test_holiday_and_coach_cancellation_also_extend_the_grid(db):
    _, course = _course(db, sessions_total=4)
    _record(db, course.id, date(2026, 7, 25), AttendanceStatus.HOLIDAY)
    _record(db, course.id, date(2026, 7, 27), AttendanceStatus.COACH_CANCELLED)
    slots = schedule_service.build(db, course)
    assert len(slots) == 6
    assert courses_service.remaining_sessions(db, course) == 4


def test_off_schedule_session_is_merged_by_date(db):
    """A make-up session on a non-pattern day still shows up, merged by date."""
    _, course = _course(db, sessions_total=4)
    _record(db, course.id, date(2026, 7, 26), AttendanceStatus.PRESENT)  # یک‌شنبه (off-pattern)
    slots = schedule_service.build(db, course)
    dates = [s.date for s in slots]
    assert dates == sorted(dates)  # chronological order
    present = next(s for s in slots if s.date == date(2026, 7, 26))
    assert present.session_no == 1  # the off-schedule session is counted
    assert (dates.index(date(2026, 7, 25))
            < dates.index(date(2026, 7, 26))
            < dates.index(date(2026, 7, 27)))  # sits between the scheduled 25th and 27th


def test_skipped_middle_sessions_stay_in_the_grid(db):
    """Recording a later session must not erase the scheduled dates before it."""
    _, course = _course(db, sessions_total=6)  # شنبه/دوشنبه/چهارشنبه from 25 تیر
    _record(db, course.id, date(2026, 7, 25), AttendanceStatus.PRESENT)  # شنبه
    _record(db, course.id, date(2026, 8, 1), AttendanceStatus.PRESENT)   # a week ahead
    slots = schedule_service.build(db, course)
    dates = [s.date for s in slots]
    assert dates == sorted(dates)
    # The skipped scheduled dates between them are still shown, as pending.
    for gap in (date(2026, 7, 27), date(2026, 7, 29)):
        assert gap in dates
        assert not next(s for s in slots if s.date == gap).recorded


def test_moved_session_replaces_its_original_date(db):
    """«جایگزین»: the original date leaves the grid, the new date takes its place."""
    _, course = _course(db, sessions_total=6)  # شنبه/دوشنبه/چهارشنبه from 25 تیر
    monday, tuesday = date(2026, 7, 27), date(2026, 7, 28)

    attendance_service.move_session(db, course.id, monday, tuesday, notify=False)
    slots = schedule_service.build(db, course)
    dates = [s.date for s in slots]

    assert monday not in dates          # the original slot is gone
    assert tuesday in dates             # replaced by the arranged date
    assert dates == sorted(dates)
    assert len(slots) == 6              # the move neither adds nor drops a session
    assert not schedule_service.find_slot(slots, tuesday).recorded  # awaiting an outcome
    assert courses_service.remaining_sessions(db, course) == 6  # nothing consumed

    # The student then attends on the new date and it counts normally.
    _record(db, course.id, tuesday, AttendanceStatus.PRESENT)
    assert courses_service.remaining_sessions(db, course) == 5
    assert schedule_service.find_slot(schedule_service.build(db, course), tuesday).session_no == 1


def test_moved_session_rejects_an_occupied_target(db):
    _, course = _course(db, sessions_total=6)
    _record(db, course.id, date(2026, 7, 29), AttendanceStatus.PRESENT)
    with pytest.raises(ValidationError):
        attendance_service.move_session(
            db, course.id, date(2026, 7, 27), date(2026, 7, 29), notify=False
        )


def test_a_session_moved_twice_is_expected_only_at_the_end(db):
    """Moved to Tuesday, then on to Thursday: Tuesday must not linger as «در انتظار»."""
    _, course = _course(db, sessions_total=6)
    monday, tuesday, thursday = date(2026, 7, 27), date(2026, 7, 28), date(2026, 7, 30)

    attendance_service.move_session(db, course.id, monday, tuesday, notify=False)
    attendance_service.move_session(db, course.id, tuesday, thursday, notify=False)
    slots = schedule_service.build(db, course)
    dates = [s.date for s in slots]

    assert monday not in dates and tuesday not in dates  # both vacated
    assert thursday in dates                             # only the end of the chain
    assert dates == sorted(dates)
    assert len(slots) == 6  # still exactly one row per paid session


def test_moved_session_rejects_a_date_outside_the_course(db):
    """A mistyped Jalali year must not park a session a year away from the course."""
    _, course = _course(db, sessions_total=6)
    monday = date(2026, 7, 27)
    # 1405/07/07 typed as 1404/07/07 — a year early, so it would sort to the top
    # of the grid as «جلسه ۱» and burn a paid session on a date the course never had.
    with pytest.raises(ValidationError):
        attendance_service.move_session(db, course.id, monday, date(2025, 9, 29), notify=False)
    with pytest.raises(ValidationError):  # and the same typo the other way
        attendance_service.move_session(
            db, course.id, monday, START + timedelta(days=365), notify=False
        )
    dates = [s.date for s in schedule_service.build(db, course)]
    assert dates == sorted(dates) and min(dates) == START  # grid untouched, still in order


def test_attendance_outside_the_course_window_is_refused(db):
    """The same guard on «جلسهٔ خارج از برنامه», where the date is typed too."""
    _, course = _course(db, sessions_total=6)
    for stray in (START - timedelta(days=91), START + timedelta(days=365)):
        with pytest.raises(ValidationError):
            _record(db, course.id, stray, AttendanceStatus.PRESENT)
    # A course registered after its first session: that session is still recorded.
    _record(db, course.id, START - timedelta(days=1), AttendanceStatus.PRESENT)
    # And so is a make-up session late in the window, off-pattern or not.
    _record(db, course.id, START + timedelta(days=364), AttendanceStatus.PRESENT)
    assert courses_service.remaining_sessions(db, course) == 4


def test_a_stray_row_can_be_moved_away_but_never_marked_again(db):
    """A row recorded before the guard existed stays fixable, and stays fixed."""
    _, course = _course(db, sessions_total=6)
    stray = date(2025, 9, 29)  # written straight to history, as the old code allowed
    db.add(
        AttendanceEvent(
            course_id=course.id, session_date=stray, status=AttendanceStatus.PRESENT
        )
    )
    db.commit()
    assert schedule_service.find_slot(schedule_service.build(db, course), stray) is not None

    # The coach taps that row and moves it where it belonged all along.
    attendance_service.move_session(db, course.id, stray, date(2026, 7, 28), notify=False)
    dates = [s.date for s in schedule_service.build(db, course)]
    assert stray not in dates
    assert date(2026, 7, 28) in dates

    # A tap on an old keyboard still showing the stray row can't bring it back.
    for status in (AttendanceStatus.PRESENT, AttendanceStatus.ABSENT_ALLOWED):
        with pytest.raises(ValidationError):
            _record(db, course.id, stray, status)
    assert stray not in [s.date for s in schedule_service.build(db, course)]


def test_correction_renumbers_the_grid(db):
    _, course = _course(db, sessions_total=6)
    _record(db, course.id, date(2026, 7, 25), AttendanceStatus.PRESENT)
    _record(db, course.id, date(2026, 7, 27), AttendanceStatus.PRESENT)
    # The coach re-taps the first row and marks it مجاز instead.
    attendance_service.correct(
        db, course.id, date(2026, 7, 25), AttendanceStatus.ABSENT_ALLOWED, created_by="111"
    )
    slots = schedule_service.build(db, course)
    assert [s.session_no for s in slots[:2]] == [None, 1]
    assert len(attendance_service.list_for_course(db, course.id)) == 3  # history intact


def test_summary_counts_every_outcome(db):
    _, course = _course(db, sessions_total=5)
    _record(db, course.id, date(2026, 7, 25), AttendanceStatus.PRESENT)
    _record(db, course.id, date(2026, 7, 27), AttendanceStatus.ABSENT_ALLOWED)
    _record(db, course.id, date(2026, 7, 29), AttendanceStatus.ABSENT_UNAUTHORIZED)
    stats = schedule_service.summary(db, course)
    assert stats["consumed"] == 2
    assert stats["remaining"] == 3
    assert stats["present"] == 1
    assert stats["absent_allowed"] == 1
    assert stats["absent_unauthorized"] == 1


# --- rendering ---


def test_grid_rows_have_three_cells_sharing_one_callback(db):
    _, course = _course(db, sessions_total=3)
    slots = schedule_service.build(db, course)
    rows = grid.rows(slots, lambda slot: f"a:attend:slot:{course.id}:{grid.date_token(slot.date)}")
    assert all(len(row) == 3 for row in rows)
    first = rows[0]
    assert first[0]["text"] == "شنبه"
    assert first[2]["text"] == grid.PENDING_CELL
    assert len({cell["callback_data"] for cell in first}) == 1  # whole row = one target


def test_client_grid_cells_are_inert(db):
    _, course = _course(db, sessions_total=3)
    rows = grid.client_rows(schedule_service.build(db, course))
    assert all(cell["callback_data"] == cb.NOOP for row in rows for cell in row)


def test_grid_paginates_long_courses(db):
    _, course = _course(db, sessions_total=20)
    slots = schedule_service.build(db, course)
    visible, page, pages = grid.page_slice(slots, 2)
    assert pages == 3 and page == 2
    assert len(visible) == grid.ROWS_PER_PAGE


def test_default_page_lands_on_the_next_pending_session(db):
    _, course = _course(db, sessions_total=20)
    for offset in range(0, 20, 2):  # fill the first 10 scheduled dates
        slot = schedule_service.build(db, course)[offset // 2]
        if slot.recorded:
            continue
        _record(db, course.id, slot.date, AttendanceStatus.PRESENT)
    slots = schedule_service.build(db, course)
    pending = schedule_service.next_pending(slots)
    assert grid.default_page(slots) == grid.page_of(slots, pending.date)


def _finish_course(db, course, excused=0):
    """Record `excused` excused absences, then attend every paid session."""
    marked = 0
    while True:
        course = courses_service.get(db, course.id)
        if course.status == CourseStatus.FINISHED:
            return course
        pending = schedule_service.next_pending(schedule_service.build(db, course))
        status = AttendanceStatus.ABSENT_ALLOWED if marked < excused else AttendanceStatus.PRESENT
        _record(db, course.id, pending.date, status)
        marked += 1


def _grid_rows(markup):
    return [row for row in markup["inline_keyboard"] if len(row) == 3]


def test_finished_course_shows_its_whole_grid_on_one_screen(db):
    disp, client = make_dispatcher()
    _, course = _course(db, sessions_total=12, allowed=2, name="ورزشکار تمام‌شده")
    course = _finish_course(db, course, excused=2)
    assert len(schedule_service.build(db, course)) == 14  # two pages of 8 before

    disp.handle_update(callback_update(1, CHAT, OWNER, f"a:attend:course:{course.id}"))
    body, markup = last_text(client), last_markup(client)
    assert len(_grid_rows(markup)) == 14
    assert sum(len(row) for row in markup["inline_keyboard"]) <= 100
    labels = button_texts(markup)
    assert A.PREV not in labels and A.NEXT not in labels
    assert A.BTN_EXTRA_SESSION not in labels  # a finished course takes no new sessions
    # Screenshot-ready: no page counter, no tap hint, no balance — and it says it ended.
    assert texts.GRID_PAGE.format(page=1, pages=2) not in body
    assert A.GRID_HINT not in body
    assert "💳" not in body
    assert texts.COURSE_STATUS_LABELS["FINISHED"] in body


def test_active_course_grid_still_pages(db):
    disp, client = make_dispatcher()
    _, course = _course(db, sessions_total=12, name="ورزشکار فعال")
    disp.handle_update(callback_update(1, CHAT, OWNER, f"a:attend:course:{course.id}"))
    markup = last_markup(client)
    assert len(_grid_rows(markup)) == grid.ROWS_PER_PAGE
    assert A.NEXT in button_texts(markup)
    assert A.BTN_EXTRA_SESSION in button_texts(markup)
    assert A.GRID_HINT in last_text(client)


def test_finished_course_longer_than_one_screen_pages_at_the_screen_size(db):
    _, course = _course(db, sessions_total=grid.MAX_ROWS_PER_SCREEN + 7, allowed=0)
    course = courses_service.set_status(db, course.id, CourseStatus.FINISHED)
    slots = schedule_service.build(db, course)
    per_page = grid.rows_per_page(course)
    assert per_page == grid.MAX_ROWS_PER_SCREEN
    visible, _, pages = grid.page_slice(slots, 1, per_page)
    assert (len(visible), pages) == (grid.MAX_ROWS_PER_SCREEN, 2)


def test_finished_grid_falls_back_to_pages_when_the_platform_refuses_it(db):
    disp, client = make_dispatcher()
    _, course = _course(db, sessions_total=12, allowed=2, name="ورزشکار محدود")
    course = _finish_course(db, course, excused=2)

    # A platform whose (undocumented) keyboard ceiling is lower than ours.
    def refuse_big(send):
        def wrapper(chat_id, *args, reply_markup=None, **kwargs):
            buttons = sum(len(row) for row in (reply_markup or {}).get("inline_keyboard", []))
            if buttons > 30:
                raise BotApiError("reply markup is too long")
            return send(chat_id, *args, reply_markup=reply_markup, **kwargs)
        return wrapper

    client.send_message = refuse_big(client.send_message)
    client.edit_message_text = refuse_big(client.edit_message_text)

    disp.handle_update(callback_update(1, CHAT, OWNER, f"a:attend:course:{course.id}"))
    body, markup = last_text(client), last_markup(client)
    assert texts.GRID_TITLE in body  # the grid, not the generic error
    assert 0 < len(_grid_rows(markup)) <= grid.ROWS_PER_PAGE
    labels = button_texts(markup)
    assert A.PREV in labels or A.NEXT in labels


def test_callback_data_stays_within_telegram_limit(db):
    _, course = _course(db, sessions_total=3)
    slot = schedule_service.build(db, course)[0]
    token = grid.date_token(slot.date)
    for data in (
        f"a:attend:slot:{course.id}:{token}",
        f"a:attend:set:{course.id}:{token}:U",
        f"a:attend:note:{course.id}:{token}",
        cb.schedule(course.id, 9),
    ):
        assert len(data.encode()) <= 64


def test_date_token_rejects_tampered_values():
    assert grid.parse_date_token("20260725") == date(2026, 7, 25)
    for bad in ("", "2026072", "abcdefgh", "20261345", "-2026072"):
        assert grid.parse_date_token(bad) is None


# --- admin panel wiring ---


def test_admin_menu_has_plans_not_courses(db):
    disp, client = make_dispatcher()
    disp.handle_update(callback_update(1, CHAT, OWNER, cb.ADMIN))
    labels = [b["text"] for row in last_markup(client)["inline_keyboard"] for b in row]
    assert labels[0] == texts.BTN_ADMIN_CLASSES
    assert texts.BTN_ADMIN_PLANS in labels
    assert texts.BTN_ADMIN_STUDENTS in labels
    assert texts.BTN_ADMIN_COURSES not in labels  # «مدیریت دوره‌ها» removed (empty)


def test_student_profile_is_that_students_menu(db):
    disp, client = make_dispatcher()
    student, course = _course(db, name="ورزشکار منو")
    disp.handle_update(callback_update(1, CHAT, OWNER, f"a:students:view:{student.id}"))
    labels = button_texts(last_markup(client))
    assert A.BTN_STUDENT_GRID in labels  # active course → grid is the primary action
    for expected in (A.BTN_COURSES, A.BTN_PROGRAMS, A.BTN_PAYMENTS):
        assert expected in labels
    # «حضور و غیاب» is the same screen as «جدول جلسات» — only the grid stays.
    assert A.BTN_ATTENDANCE not in labels
    assert A.BTN_PAUSE not in labels  # student deactivation removed
    assert "ورزشکار منو" in last_text(client)


def test_student_without_a_course_is_offered_one(db):
    disp, client = make_dispatcher()
    student = persons_service.create(db, name="بدون دوره", role=Role.CLIENT)
    disp.handle_update(callback_update(1, CHAT, OWNER, f"a:students:view:{student.id}"))
    labels = button_texts(last_markup(client))
    assert A.BTN_NEW_COURSE_FOR in labels
    assert A.NO_ACTIVE_COURSE in last_text(client)


def test_admin_records_an_allowed_absence_from_the_grid(db):
    disp, client = make_dispatcher()
    _, course = _course(db, sessions_total=6, name="ورزشکار ثبت")
    slot = schedule_service.build(db, course)[0]
    token = grid.date_token(slot.date)

    disp.handle_update(callback_update(1, CHAT, OWNER, f"a:attend:course:{course.id}"))
    assert A.GRID_HINT in last_text(client)

    disp.handle_update(callback_update(2, CHAT, OWNER, f"a:attend:slot:{course.id}:{token}"))
    assert grid.PICKER_LABELS[AttendanceStatus.PRESENT] in button_texts(last_markup(client))

    disp.handle_update(callback_update(3, CHAT, OWNER, f"a:attend:set:{course.id}:{token}:A"))
    db.expire_all()
    assert courses_service.allowed_absence_used(db, course.id) == 1
    assert courses_service.remaining_sessions(db, courses_service.get(db, course.id)) == 6
    assert len(schedule_service.build(db, courses_service.get(db, course.id))) == 7


def test_admin_note_is_staged_then_saved_with_the_outcome(db):
    disp, client = make_dispatcher()
    _, course = _course(db, sessions_total=4, name="ورزشکار یادداشت")
    token = grid.date_token(schedule_service.build(db, course)[0].date)

    disp.handle_update(callback_update(1, CHAT, OWNER, f"a:attend:note:{course.id}:{token}"))
    disp.handle_update(message_update(2, CHAT, OWNER, "مسافرت"))
    assert "مسافرت" in last_text(client)  # staged, shown back before the outcome
    disp.handle_update(callback_update(3, CHAT, OWNER, f"a:attend:set:{course.id}:{token}:A"))
    db.expire_all()

    events = attendance_service.list_for_course(db, course.id)
    assert [e.note for e in events] == ["مسافرت"]
    assert events[0].created_by == str(OWNER)


def test_admin_can_record_an_off_schedule_session(db):
    disp, client = make_dispatcher()
    _, course = _course(db, sessions_total=4, name="ورزشکار جبرانی")
    disp.handle_update(callback_update(1, CHAT, OWNER, f"a:attend:extra:{course.id}"))
    disp.handle_update(message_update(2, CHAT, OWNER, "1405/05/04"))  # 2026-07-26, یک‌شنبه
    token = grid.date_token(date(2026, 7, 26))
    disp.handle_update(callback_update(3, CHAT, OWNER, f"a:attend:set:{course.id}:{token}:P"))
    db.expire_all()
    assert courses_service.consumed_sessions(db, course.id) == 1


def test_exhausted_course_reports_on_the_grid_instead_of_erroring(db):
    disp, client = make_dispatcher()
    _, course = _course(db, sessions_total=1, name="ورزشکار پایان")
    slots = schedule_service.build(db, course)
    _record(db, course.id, slots[0].date, AttendanceStatus.PRESENT)  # auto-finishes

    # A non-future date so the guard passes and the finished-course notice shows.
    token = grid.date_token(clock.today())
    disp.handle_update(callback_update(1, CHAT, OWNER, f"a:attend:set:{course.id}:{token}:P"))
    body = last_text(client)
    assert "⚠️" in body
    assert texts.GRID_TITLE in body  # the grid is still on screen


def test_tampered_grid_callbacks_do_not_crash(db):
    disp, client = make_dispatcher()
    _, course = _course(db, sessions_total=4, name="ورزشکار دستکاری")
    for data in (
        "a:attend:slot:abc:20260725",
        f"a:attend:slot:{course.id}:99999999",
        f"a:attend:set:{course.id}:20260725:ZZ",
        "a:attend:set:::",
    ):
        disp.handle_update(callback_update(1, CHAT, OWNER, data))
    assert client.sent  # every one produced a screen, none raised


# --- day view (attendance by day, across all courses) ---


def test_day_view_lists_students_with_a_session_that_day(db):
    disp, client = make_dispatcher()
    today = clock.today()
    # A course training on today's weekday, started a while back.
    on_day = persons_service.create(db, name="ورزشکار امروز", role=Role.CLIENT)
    class_type = classes_service.list_class_types(db, only_active=True)[0]
    courses_service.create(
        db, client_id=on_day.id, class_type_id=class_type.id, sessions_total=8,
        start_date=today - timedelta(days=30),
        weekdays=str(schedule_service.persian_weekday(today)),
    )
    # ...and one that trains only on a different weekday.
    off_day = persons_service.create(db, name="ورزشکار روز دیگر", role=Role.CLIENT)
    courses_service.create(
        db, client_id=off_day.id, class_type_id=class_type.id, sessions_total=8,
        start_date=today - timedelta(days=30),
        weekdays=str((schedule_service.persian_weekday(today) + 1) % 7),
    )

    disp.handle_update(callback_update(1, CHAT, OWNER, "a:attend:today"))
    markup = last_markup(client)
    labels = button_texts(markup)
    assert "ورزشکار امروز" in labels
    assert "ورزشکار روز دیگر" not in labels  # not scheduled today
    assert A.TODAY in labels  # day navigation is present
    # The student's row is two glass buttons: name + that session's outcome,
    # sharing one target and one colour.
    row = next(r for r in markup["inline_keyboard"] if r[0]["text"] == "ورزشکار امروز")
    assert len(row) == 2
    assert row[1]["text"] == grid.PENDING_CELL  # nothing recorded yet
    assert row[0]["callback_data"] == row[1]["callback_data"]
    assert "style" not in row[0] and "style" not in row[1]  # pending stays glass

    # Once marked حاضر, both cells turn green and the label follows the outcome.
    course = courses_service.active_course(db, on_day.id)
    _record(db, course.id, today, AttendanceStatus.PRESENT)
    disp.handle_update(callback_update(2, CHAT, OWNER, "a:attend:today"))
    row = next(
        r for r in last_markup(client)["inline_keyboard"] if r[0]["text"] == "ورزشکار امروز"
    )
    assert row[1]["text"] == grid.outcome_label(AttendanceStatus.PRESENT)
    assert row[0]["style"] == row[1]["style"] == "success"


def test_day_view_records_attendance_in_two_taps(db):
    disp, client = make_dispatcher()
    today = clock.today()
    student = persons_service.create(db, name="ثبت روزانه", role=Role.CLIENT)
    class_type = classes_service.list_class_types(db, only_active=True)[0]
    course = courses_service.create(
        db, client_id=student.id, class_type_id=class_type.id, sessions_total=8,
        start_date=today - timedelta(days=30),
        weekdays=str(schedule_service.persian_weekday(today)),
    )
    token = grid.date_token(today)
    disp.handle_update(callback_update(1, CHAT, OWNER, f"a:attend:day:{course.id}:{token}"))
    disp.handle_update(callback_update(2, CHAT, OWNER, f"a:attend:dset:{course.id}:{token}:P"))
    db.expire_all()

    assert courses_service.consumed_sessions(db, course.id) == 1


# --- client side ---


def test_client_sees_the_same_grid_read_only(db):
    disp, client = make_dispatcher()
    register(disp, 902, 707)
    student = persons_service.find_by_platform_id(db, Platform.TELEGRAM, "707")
    class_type = classes_service.list_class_types(db, only_active=True)[0]
    course = courses_service.create(
        db, client_id=student.id, class_type_id=class_type.id, sessions_total=4,
        start_date=START, weekdays=PATTERN,
    )
    _record(db, course.id, date(2026, 7, 25), AttendanceStatus.PRESENT)

    # The client's course card embeds the read-only grid directly under the text.
    disp.handle_update(callback_update(1, 902, 707, cb.course(course.id)))
    markup = last_markup(client)
    assert "جلسه 1" in button_texts(markup)
    assert any(cell["callback_data"] == cb.NOOP for row in markup["inline_keyboard"]
               for cell in row)


def test_client_cannot_open_another_clients_grid(db):
    disp, client = make_dispatcher()
    _, course = _course(db, sessions_total=4, name="ورزشکار دیگر")
    register(disp, 903, 708)
    disp.handle_update(callback_update(1, 903, 708, cb.schedule(course.id)))
    assert texts.NOT_FOUND in last_text(client)


@pytest.mark.parametrize("platform", [Platform.TELEGRAM, Platform.BALE])
def test_grid_renders_on_both_platforms(db, platform):
    disp, client = make_dispatcher(platform)
    owner = OWNER if platform == Platform.TELEGRAM else 333
    _, course = _course(db, sessions_total=4, name=f"ورزشکار {platform.value}")
    disp.handle_update(callback_update(1, CHAT, owner, f"a:attend:course:{course.id}"))
    rows = last_markup(client)["inline_keyboard"]
    assert texts.GRID_TITLE in last_text(client)
    # Four session rows of three cells each, then the extra/back controls.
    assert [len(row) for row in rows[:4]] == [3, 3, 3, 3]
    assert all(cell["callback_data"].startswith("a:attend:slot:")
               for row in rows[:4] for cell in row)
