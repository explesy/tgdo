from __future__ import annotations

from datetime import date

from todo_bot.parsing import parse_date, split_date_suffix


def test_split_date_suffix_no_date() -> None:
    text, due = split_date_suffix("hello world")
    assert text == "hello world"
    assert due is None


def test_split_date_suffix_with_date() -> None:
    text, due = split_date_suffix("task @2026-01-15")
    assert text == "task"
    assert due == date(2026, 1, 15)


def test_parse_date_iso() -> None:
    assert parse_date("2026-01-15") == date(2026, 1, 15)


def test_parse_date_dot_current_year() -> None:
    current_year = date.today().year
    assert parse_date("15.01") == date(current_year, 1, 15)


def test_parse_date_dot_with_year() -> None:
    assert parse_date("15.01.2026") == date(2026, 1, 15)


def test_parse_date_invalid() -> None:
    assert parse_date("2026-99-99") is None
    assert parse_date("99.99") is None


def test_split_date_suffix_with_dot_date_current_year() -> None:
    current_year = date.today().year
    text, due = split_date_suffix("task @15.01")
    assert text == "task"
    assert due == date(current_year, 1, 15)


def test_split_date_suffix_with_dot_date_with_year() -> None:
    text, due = split_date_suffix("task @15.01.2026")
    assert text == "task"
    assert due == date(2026, 1, 15)


def test_split_date_suffix_invalid_date_kept() -> None:
    text, due = split_date_suffix("task @2026-99-99")
    assert text == "task @2026-99-99"
    assert due is None


def test_split_date_suffix_invalid_dot_date_kept() -> None:
    text, due = split_date_suffix("task @99.99")
    assert text == "task @99.99"
    assert due is None
