from __future__ import annotations

from datetime import date

from todo_bot.ui import decode_task_callback, encode_task_callback


def test_encode_decode_task_callback_roundtrip() -> None:
    data = encode_task_callback(action="done", task_id=123, due=date(2026, 1, 15))
    parsed = decode_task_callback(data)
    assert parsed is not None
    assert parsed.action == "done"
    assert parsed.task_id == 123
    assert parsed.due == date(2026, 1, 15)


def test_decode_task_callback_invalid() -> None:
    assert decode_task_callback("") is None
    assert decode_task_callback("task:done:abc:2026-01-15") is None
    assert decode_task_callback("task:noop:1:2026-01-15") is None
    assert decode_task_callback("other:done:1:2026-01-15") is None
    assert decode_task_callback("task:done:1:not-a-date") is None
