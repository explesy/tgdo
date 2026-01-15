from __future__ import annotations

import unittest
from datetime import date

from todo_bot.parsing import split_date_suffix


class TestParsing(unittest.TestCase):
    def test_split_date_suffix_no_date(self) -> None:
        text, due = split_date_suffix("hello world")
        self.assertEqual(text, "hello world")
        self.assertIsNone(due)

    def test_split_date_suffix_with_date(self) -> None:
        text, due = split_date_suffix("task @2026-01-15")
        self.assertEqual(text, "task")
        self.assertEqual(due, date(2026, 1, 15))

    def test_split_date_suffix_invalid_date_kept(self) -> None:
        text, due = split_date_suffix("task @2026-99-99")
        self.assertEqual(text, "task @2026-99-99")
        self.assertIsNone(due)
