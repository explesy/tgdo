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
    decode_task_callback,
    decode_today_page_callback,
    decode_ui_callback,
    encode_task_callback,
    encode_today_page_callback,
    encode_ui_callback,
    main_menu_keyboard,
    paginate_tasks,
    today_inline_keyboard,
)


def test_encode_decode_task_callback_roundtrip() -> None:
    data = encode_task_callback(
        action="done", task_id=123, due=date(2026, 1, 15), offset=10, flt=FILTER_ALL
    )
    parsed = decode_task_callback(data)
    assert parsed is not None
    assert parsed.action == "done"
    assert parsed.task_id == 123
    assert parsed.due == date(2026, 1, 15)
    assert parsed.offset == 10
    assert parsed.flt == FILTER_ALL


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
    assert parsed.flt == FILTER_ALL


def test_encode_decode_today_page_callback_roundtrip() -> None:
    data = encode_today_page_callback(due=date(2026, 1, 15), offset=10, flt=FILTER_ALL)
    parsed = decode_today_page_callback(data)
    assert parsed is not None
    assert parsed.due == date(2026, 1, 15)
    assert parsed.offset == 10
    assert parsed.flt == FILTER_ALL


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
    assert parsed.flt == FILTER_ALL


def test_paginate_tasks() -> None:
    tasks = [Task(id=i, text=str(i), done=False) for i in range(25)]
    page0, prev0, next0 = paginate_tasks(tasks=tasks, offset=0)
    assert [t.id for t in page0] == list(range(10))
    assert prev0 is None
    assert next0 == 10

    page1, prev1, next1 = paginate_tasks(tasks=tasks, offset=10)
    assert [t.id for t in page1] == list(range(10, 20))
    assert prev1 == 0
    assert next1 == 20

    page2, prev2, next2 = paginate_tasks(tasks=tasks, offset=20)
    assert [t.id for t in page2] == list(range(20, 25))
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
    tasks = [Task(id=i, text=str(i), done=(i % 2 == 0)) for i in range(12)]

    kb0 = today_inline_keyboard(due=due, tasks=tasks, offset=0, flt=FILTER_ALL)
    nav0 = kb0.inline_keyboard[-2]
    assert any(btn.text == "More" for btn in nav0)

    kb1 = today_inline_keyboard(due=due, tasks=tasks, offset=10, flt=FILTER_ALL)
    nav1 = kb1.inline_keyboard[-2]
    assert any(btn.text == "Prev" for btn in nav1)


def test_encode_decode_ui_callback_roundtrip() -> None:
    data = encode_ui_callback(action="refresh", due=date(2026, 1, 15), offset=10, flt=FILTER_ALL)
    parsed = decode_ui_callback(data)
    assert parsed is not None
    assert parsed.action == "refresh"
    assert parsed.due == date(2026, 1, 15)
    assert parsed.offset == 10
    assert parsed.flt == FILTER_ALL
