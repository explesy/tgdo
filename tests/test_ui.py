from __future__ import annotations

from datetime import date

from todo_bot.storage import Task
from todo_bot.ui import (
    FILTER_ALL,
    MENU_INBOX,
    MENU_NEXT_7,
    MENU_NOTES_TODAY,
    MENU_REPEATS,
    MENU_TODAY,
    VIEW_DATE,
    VIEW_RANGE,
    TaskEntry,
    ViewContext,
    calendar_keyboard,
    decode_calendar_callback,
    decode_task_callback,
    decode_today_page_callback,
    decode_ui_callback,
    encode_calendar_callback,
    encode_task_callback,
    encode_today_page_callback,
    encode_ui_callback,
    main_menu_keyboard,
    paginate_tasks,
    remind_menu_keyboard,
    task_menu_keyboard,
    today_inline_keyboard,
)


def test_encode_decode_task_callback_roundtrip() -> None:
    view = ViewContext(kind=VIEW_DATE, date=date(2026, 1, 15), days=0, offset=10, flt=FILTER_ALL)
    data = encode_task_callback(action="done", task_id=123, view=view)
    parsed = decode_task_callback(data)
    assert parsed is not None
    assert parsed.action == "done"
    assert parsed.task_id == 123
    assert parsed.view == view


def test_decode_task_callback_invalid() -> None:
    assert decode_task_callback("") is None
    assert decode_task_callback("task:done:abc:2026-01-15") is None
    assert decode_task_callback("task:noop:1:2026-01-15") is None
    assert decode_task_callback("other:done:1:2026-01-15") is None
    assert decode_task_callback("task:done:1:not-a-date") is None
    assert decode_task_callback("task:done:1:2026-01-15:not-a-number") is None
    assert decode_task_callback("other:done:1:2026-01-15:0") is None
    assert decode_task_callback("task:noop:1:2026-01-15:0") is None
    assert decode_task_callback("task:done:1:2026-01-15:0:bad") is None
    assert decode_task_callback("task:done:1:not-a-date:0:all") is None


def test_decode_task_callback_backward_compatible() -> None:
    parsed = decode_task_callback("task:done:1:2026-01-15:0")
    assert parsed is not None
    assert parsed.view.kind == VIEW_DATE
    assert parsed.view.flt == FILTER_ALL


def test_decode_task_callback_new_view_format() -> None:
    view = ViewContext(kind=VIEW_RANGE, date=date(2026, 1, 1), days=7, offset=10, flt=FILTER_ALL)
    data = encode_task_callback(action="menu", task_id=10, view=view)
    parsed = decode_task_callback(data)
    assert parsed is not None
    assert parsed.view == view


def test_encode_decode_today_page_callback_roundtrip() -> None:
    view = ViewContext(kind=VIEW_DATE, date=date(2026, 1, 15), days=0, offset=10, flt=FILTER_ALL)
    data = encode_today_page_callback(view=view)
    parsed = decode_today_page_callback(data)
    assert parsed is not None
    assert parsed.view == view


def test_decode_today_page_callback_invalid() -> None:
    assert decode_today_page_callback("") is None
    assert decode_today_page_callback("today:bad:2026-01-15:0") is None
    assert decode_today_page_callback("other:page:2026-01-15:0") is None
    assert decode_today_page_callback("today:page:not-a-date:0") is None
    assert decode_today_page_callback("today:page:2026-01-15:not-a-number") is None
    assert decode_today_page_callback("today:page:2026-01-15:0:bad") is None


def test_decode_today_page_callback_backward_compatible() -> None:
    parsed = decode_today_page_callback("today:page:2026-01-15:10")
    assert parsed is not None
    assert parsed.view.flt == FILTER_ALL


def test_decode_today_page_callback_new_view_format() -> None:
    view = ViewContext(kind=VIEW_RANGE, date=date(2026, 1, 1), days=14, offset=10, flt=FILTER_ALL)
    data = encode_today_page_callback(view=view)
    parsed = decode_today_page_callback(data)
    assert parsed is not None
    assert parsed.view == view


def test_paginate_tasks() -> None:
    tasks = [TaskEntry(task=Task(id=i, text=str(i), done=False), due=None) for i in range(25)]
    page0, prev0, next0 = paginate_tasks(tasks=tasks, offset=0)
    assert [t.task.id for t in page0] == list(range(10))
    assert prev0 is None
    assert next0 == 10

    page1, prev1, next1 = paginate_tasks(tasks=tasks, offset=10)
    assert [t.task.id for t in page1] == list(range(10, 20))
    assert prev1 == 0
    assert next1 == 20

    page2, prev2, next2 = paginate_tasks(tasks=tasks, offset=20)
    assert [t.task.id for t in page2] == list(range(20, 25))
    assert prev2 == 10
    assert next2 is None


def test_main_menu_keyboard_labels() -> None:
    kb = main_menu_keyboard()
    texts = [btn.text for row in kb.keyboard for btn in row]
    assert MENU_TODAY in texts
    assert MENU_INBOX in texts
    assert MENU_NEXT_7 in texts
    assert MENU_NOTES_TODAY in texts
    assert MENU_REPEATS in texts


def test_today_inline_keyboard_has_navigation() -> None:
    due = date(2026, 1, 15)
    tasks = [TaskEntry(task=Task(id=i, text=str(i), done=(i % 2 == 0)), due=due) for i in range(12)]
    view = ViewContext(kind=VIEW_DATE, date=due, days=0, offset=0, flt=FILTER_ALL)

    kb0 = today_inline_keyboard(tasks=tasks, view=view)
    assert any(btn.text == "More" for row in kb0.inline_keyboard for btn in row)

    view2 = ViewContext(kind=VIEW_DATE, date=due, days=0, offset=10, flt=FILTER_ALL)
    kb1 = today_inline_keyboard(tasks=tasks, view=view2)
    assert any(btn.text == "Prev" for row in kb1.inline_keyboard for btn in row)


def test_encode_decode_ui_callback_roundtrip() -> None:
    view = ViewContext(kind=VIEW_DATE, date=date(2026, 1, 15), days=0, offset=10, flt=FILTER_ALL)
    data = encode_ui_callback(action="refresh", view=view)
    parsed = decode_ui_callback(data)
    assert parsed is not None
    assert parsed.action == "refresh"
    assert parsed.view == view


def test_decode_ui_callback_new_view_format() -> None:
    view = ViewContext(kind=VIEW_RANGE, date=date(2026, 1, 1), days=7, offset=3, flt=FILTER_ALL)
    data = encode_ui_callback(action="refresh", view=view)
    parsed = decode_ui_callback(data)
    assert parsed is not None
    assert parsed.view == view


def test_encode_decode_calendar_callback_roundtrip() -> None:
    view = ViewContext(kind=VIEW_RANGE, date=date(2026, 1, 1), days=7, offset=0, flt=FILTER_ALL)
    data = encode_calendar_callback(
        action="pick",
        mode="view",
        task_id=0,
        view=view,
        year=2026,
        month=1,
        day=15,
    )
    parsed = decode_calendar_callback(data)
    assert parsed is not None
    assert parsed.action == "pick"
    assert parsed.mode == "view"
    assert parsed.task_id == 0
    assert parsed.view == view
    assert parsed.year == 2026
    assert parsed.month == 1
    assert parsed.day == 15


def test_task_menu_keyboard_buttons() -> None:
    view = ViewContext(kind=VIEW_DATE, date=date(2026, 1, 15), days=0, offset=0, flt=FILTER_ALL)
    kb = task_menu_keyboard(task_id=7, view=view)
    texts = [btn.text for row in kb.inline_keyboard for btn in row]
    assert "📅 Today" in texts
    assert "📅 Tomorrow" in texts
    assert "📥 Inbox" in texts
    assert "📆 Pick date" in texts
    assert "📋 Copy" in texts
    assert "🗑️ Delete" in texts
    assert "↩️ Back" in texts


def test_remind_menu_keyboard_buttons() -> None:
    view = ViewContext(kind=VIEW_DATE, date=date(2026, 1, 15), days=0, offset=0, flt=FILTER_ALL)
    kb = remind_menu_keyboard(task_id=7, view=view)
    texts = [btn.text for row in kb.inline_keyboard for btn in row]
    assert "09:00" in texts
    assert "12:00" in texts
    assert "18:00" in texts
    assert "Clear" in texts
    assert "↩️ Back" in texts


def test_calendar_keyboard_buttons() -> None:
    view = ViewContext(kind=VIEW_DATE, date=date(2026, 1, 15), days=0, offset=0, flt=FILTER_ALL)
    kb = calendar_keyboard(mode="view", task_id=0, view=view, year=2026, month=1)
    texts = [btn.text for row in kb.inline_keyboard for btn in row]
    assert "◀️" in texts
    assert "▶️" in texts
    day_button = next(btn for row in kb.inline_keyboard for btn in row if btn.text == "1")
    parsed = decode_calendar_callback(day_button.callback_data or "")
    assert parsed is not None
    assert parsed.action == "pick"
    assert parsed.day == 1
