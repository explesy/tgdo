from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

from todo_bot.storage import (
    add_quick_note,
    add_recurring_daily,
    add_recurring_dow,
    add_task,
    delete_recurring_rule,
    delete_task,
    generate_recurring_tasks_for_date,
    list_inbox_tasks,
    list_quick_notes,
    list_recurring_rules,
    list_tasks_for_date,
    list_tasks_next_days,
    move_task,
    update_task_status,
)


def test_task_lifecycle(tmp_path: Path) -> None:
    task = add_task(tmp_path, "hello", due=None)
    assert task.id == 1

    inbox = list_inbox_tasks(tmp_path)
    assert len(inbox) == 1
    assert inbox[0].done is False

    updated = update_task_status(tmp_path, task.id, done=True)
    assert updated is not None
    assert updated.task.done is True

    ok = move_task(tmp_path, task.id, new_due=date(2026, 1, 15))
    assert ok is True

    inbox2 = list_inbox_tasks(tmp_path)
    assert len(inbox2) == 0

    scheduled = list_tasks_for_date(tmp_path, date(2026, 1, 15))
    assert len(scheduled) == 1
    assert scheduled[0].done is True

    deleted = delete_task(tmp_path, task.id)
    assert deleted is True
    scheduled2 = list_tasks_for_date(tmp_path, date(2026, 1, 15))
    assert len(scheduled2) == 0


def test_quick_notes(tmp_path: Path) -> None:
    add_quick_note(tmp_path, "note 1", now=datetime(2026, 1, 15, 9, 30))
    add_quick_note(tmp_path, "note 2", now=datetime(2026, 1, 15, 9, 31))
    items = list_quick_notes(tmp_path, day=date(2026, 1, 15), limit=10)
    assert items == ["- 09:30 note 1", "- 09:31 note 2"]


def test_list_tasks_next_days(tmp_path: Path) -> None:
    add_task(tmp_path, "d0", due=date(2026, 1, 15))
    add_task(tmp_path, "d2", due=date(2026, 1, 17))

    items = list_tasks_next_days(tmp_path, start=date(2026, 1, 15), days=3)
    assert [day for day, _ in items] == [date(2026, 1, 15), date(2026, 1, 16), date(2026, 1, 17)]
    assert [t.text for t in items[0][1]] == ["d0"]
    assert items[1][1] == []
    assert [t.text for t in items[2][1]] == ["d2"]


def test_recurring_daily_generation_is_idempotent(tmp_path: Path) -> None:
    rule = add_recurring_daily(tmp_path, "daily task")
    day = date(2026, 1, 15)

    created1 = generate_recurring_tasks_for_date(tmp_path, day)
    created2 = generate_recurring_tasks_for_date(tmp_path, day)

    assert [t.text for t in created1] == ["daily task"]
    assert created2 == []

    tasks = list_tasks_for_date(tmp_path, day)
    assert [t.text for t in tasks] == ["daily task"]

    rules = list_recurring_rules(tmp_path)
    assert [r.id for r in rules] == [rule.id]


def test_recurring_dow_generation(tmp_path: Path) -> None:
    base = date(2026, 1, 15)
    monday = base - timedelta(days=base.weekday())
    tuesday = monday + timedelta(days=1)

    add_recurring_dow(tmp_path, "mon only", [0])
    created_mon = generate_recurring_tasks_for_date(tmp_path, monday)
    created_tue = generate_recurring_tasks_for_date(tmp_path, tuesday)

    assert [t.text for t in created_mon] == ["mon only"]
    assert created_tue == []


def test_delete_recurring_rule(tmp_path: Path) -> None:
    rule = add_recurring_daily(tmp_path, "to delete")
    ok = delete_recurring_rule(tmp_path, rule.id)
    assert ok is True
    ok2 = delete_recurring_rule(tmp_path, rule.id)
    assert ok2 is False
    assert list_recurring_rules(tmp_path) == []
