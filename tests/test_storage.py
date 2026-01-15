from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from todo_bot.storage import (
    add_quick_note,
    add_task,
    delete_task,
    list_inbox_tasks,
    list_quick_notes,
    list_tasks_for_date,
    move_task,
    update_task_status,
)


class TestStorage(unittest.TestCase):
    def test_task_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            task = add_task(root, "hello", due=None)
            self.assertEqual(task.id, 1)

            inbox = list_inbox_tasks(root)
            self.assertEqual(len(inbox), 1)
            self.assertFalse(inbox[0].done)

            updated = update_task_status(root, task.id, done=True)
            self.assertIsNotNone(updated)
            self.assertTrue(updated.task.done)

            ok = move_task(root, task.id, new_due=date(2026, 1, 15))
            self.assertTrue(ok)

            inbox2 = list_inbox_tasks(root)
            self.assertEqual(len(inbox2), 0)

            scheduled = list_tasks_for_date(root, date(2026, 1, 15))
            self.assertEqual(len(scheduled), 1)
            self.assertTrue(scheduled[0].done)

            deleted = delete_task(root, task.id)
            self.assertTrue(deleted)
            scheduled2 = list_tasks_for_date(root, date(2026, 1, 15))
            self.assertEqual(len(scheduled2), 0)

    def test_quick_notes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            add_quick_note(root, "note 1", now=datetime(2026, 1, 15, 9, 30))
            add_quick_note(root, "note 2", now=datetime(2026, 1, 15, 9, 31))
            items = list_quick_notes(root, day=date(2026, 1, 15), limit=10)
            self.assertEqual(items, ["- 09:30 note 1", "- 09:31 note 2"])
