from __future__ import annotations

from datetime import date

from todo_bot.parsing import split_date_suffix


def test_split_date_suffix_no_date() -> None:
    text, due = split_date_suffix("hello world")
    assert text == "hello world"
    assert due is None


def test_split_date_suffix_with_date() -> None:
    text, due = split_date_suffix("task @2026-01-15")
    assert text == "task"
    assert due == date(2026, 1, 15)


def test_split_date_suffix_invalid_date_kept() -> None:
    text, due = split_date_suffix("task @2026-99-99")
    assert text == "task @2026-99-99"
    assert due is None
