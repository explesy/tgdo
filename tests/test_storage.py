from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

from todo_bot.storage import (
    NoteContext,
    PendingInput,
    add_quick_note,
    add_recurring_daily,
    add_recurring_dow,
    add_reminder,
    add_task,
    cleanup_done_tasks,
    clear_pending_input,
    delete_note,
    delete_recurring_rule,
    delete_reminder,
    delete_task,
    edit_note,
    generate_recurring_tasks_for_date,
    get_note_context,
    get_pending_input,
    list_done_tasks_range,
    list_inbox_tasks,
    list_quick_notes,
    list_recurring_rules,
    list_reminders,
    list_tasks_for_date,
    list_tasks_next_days,
    move_task,
    pop_due_reminders,
    set_pending_input,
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
    note1 = add_quick_note(tmp_path, "note 1", now=datetime(2026, 1, 15, 9, 30))
    note2 = add_quick_note(tmp_path, "note 2", now=datetime(2026, 1, 15, 9, 31))
    assert note1.id == 1
    assert note2.id == 2
    items = list_quick_notes(tmp_path, day=date(2026, 1, 15), limit=10)
    assert len(items) == 2
    assert f"- ({note1.id}) 09:30 note 1" in items
    assert f"- ({note2.id}) 09:31 note 2" in items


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


def test_note_edit_delete(tmp_path: Path) -> None:
    note = add_quick_note(tmp_path, "original text", now=datetime(2026, 1, 15, 10, 0))
    assert note.id == 1

    updated = edit_note(tmp_path, note.id, "updated text")
    assert updated is not None
    assert updated.text == "updated text"
    assert updated.id == note.id

    items = list_quick_notes(tmp_path, day=date(2026, 1, 15), limit=10)
    assert any("updated text" in item for item in items)

    ok = delete_note(tmp_path, note.id)
    assert ok is True

    items2 = list_quick_notes(tmp_path, day=date(2026, 1, 15), limit=10)
    assert not any("updated text" in item for item in items2)


def test_note_context(tmp_path: Path) -> None:
    context = NoteContext(chat_id=12345, message_id=67890)
    note = add_quick_note(tmp_path, "note with context", context=context)

    retrieved_context = get_note_context(tmp_path, note.id)
    assert retrieved_context is not None
    assert retrieved_context.chat_id == 12345
    assert retrieved_context.message_id == 67890

    # Удаляем заметку и проверяем, что контекст тоже удален
    delete_note(tmp_path, note.id)
    retrieved_context2 = get_note_context(tmp_path, note.id)
    assert retrieved_context2 is None


def test_archive_done_tasks(tmp_path: Path) -> None:
    task1 = add_task(tmp_path, "task 1", due=date(2026, 1, 15))
    task2 = add_task(tmp_path, "task 2", due=date(2026, 1, 15))
    add_task(tmp_path, "task 3", due=date(2026, 1, 16))  # Не выполненная задача

    # Отмечаем первые две как выполненные
    update_task_status(tmp_path, task1.id, done=True)
    update_task_status(tmp_path, task2.id, done=True)

    # Проверяем архив за один день
    archive = list_done_tasks_range(tmp_path, start=date(2026, 1, 15), end=date(2026, 1, 15))
    assert len(archive) == 1
    assert archive[0][0] == date(2026, 1, 15)
    assert len(archive[0][1]) == 2
    assert {t.id for t in archive[0][1]} == {task1.id, task2.id}

    # Проверяем архив за диапазон
    archive_range = list_done_tasks_range(tmp_path, start=date(2026, 1, 15), end=date(2026, 1, 16))
    assert len(archive_range) == 1  # Только один день с выполненными задачами


def test_cleanup_done_tasks(tmp_path: Path) -> None:
    # Используем дату, которая точно старше 30 дней
    old_date = date.today() - timedelta(days=60)
    recent_date = date.today()

    # Создаем задачи на старую и новую даты
    old_task = add_task(tmp_path, "old task", due=old_date)
    recent_task = add_task(tmp_path, "recent task", due=recent_date)

    # Отмечаем обе как выполненные
    update_task_status(tmp_path, old_task.id, done=True)
    update_task_status(tmp_path, recent_task.id, done=True)

    # Cleanup с порогом 30 дней (старая задача должна удалиться)
    deleted = cleanup_done_tasks(tmp_path, older_than_days=30)
    assert deleted >= 1

    # Проверяем, что старая задача удалена, а новая осталась
    tasks_old = list_tasks_for_date(tmp_path, old_date)
    tasks_recent = list_tasks_for_date(tmp_path, recent_date)

    assert old_task.id not in {t.id for t in tasks_old}
    assert recent_task.id in {t.id for t in tasks_recent}


def test_reminders_lifecycle(tmp_path: Path) -> None:
    task = add_task(tmp_path, "hello", due=date(2026, 1, 15))
    reminder = add_reminder(tmp_path, task.id, due=date(2026, 1, 15), time_str="09:30", chat_id=123)
    assert reminder.task_id == task.id

    items = list_reminders(tmp_path)
    assert len(items) == 1
    assert items[0].time == "09:30"

    due = pop_due_reminders(tmp_path, now=datetime(2026, 1, 15, 9, 30))
    assert [r.task_id for r in due] == [task.id]
    assert list_reminders(tmp_path) == []


def test_reminder_removed_on_done_and_delete(tmp_path: Path) -> None:
    task = add_task(tmp_path, "hello", due=date(2026, 1, 15))
    add_reminder(tmp_path, task.id, due=date(2026, 1, 15), time_str="09:30", chat_id=123)

    update_task_status(tmp_path, task.id, done=True)
    assert list_reminders(tmp_path) == []

    task2 = add_task(tmp_path, "bye", due=date(2026, 1, 16))
    add_reminder(tmp_path, task2.id, due=date(2026, 1, 16), time_str="10:00", chat_id=123)
    delete_task(tmp_path, task2.id)
    assert list_reminders(tmp_path) == []


def test_reminder_updates_on_move(tmp_path: Path) -> None:
    task = add_task(tmp_path, "hello", due=date(2026, 1, 15))
    add_reminder(tmp_path, task.id, due=date(2026, 1, 15), time_str="09:30", chat_id=123)

    move_task(tmp_path, task.id, new_due=date(2026, 1, 20))
    reminders = list_reminders(tmp_path)
    assert len(reminders) == 1
    assert reminders[0].due == date(2026, 1, 20)

    move_task(tmp_path, task.id, new_due=None)
    assert list_reminders(tmp_path) == []


def test_remind_del_removes_entry(tmp_path: Path) -> None:
    task = add_task(tmp_path, "hello", due=date(2026, 1, 15))
    add_reminder(tmp_path, task.id, due=date(2026, 1, 15), time_str="09:30", chat_id=123)

    ok = delete_reminder(tmp_path, task.id)
    assert ok is True
    assert list_reminders(tmp_path) == []


def test_note_without_context(tmp_path: Path) -> None:
    """Тест создания заметки без контекста."""
    note = add_quick_note(tmp_path, "note without context")
    assert note.id >= 1
    context = get_note_context(tmp_path, note.id)
    assert context is None


def test_archive_empty_range(tmp_path: Path) -> None:
    """Тест архива с пустым диапазоном."""
    archive = list_done_tasks_range(tmp_path, start=date(2026, 1, 1), end=date(2026, 1, 1))
    assert archive == []


def test_cleanup_no_old_tasks(tmp_path: Path) -> None:
    """Тест cleanup когда нет старых задач."""
    recent_date = date.today()
    task = add_task(tmp_path, "recent task", due=recent_date)
    update_task_status(tmp_path, task.id, done=True)

    deleted = cleanup_done_tasks(tmp_path, older_than_days=30)
    assert deleted == 0


def test_pending_input_roundtrip(tmp_path: Path) -> None:
    assert get_pending_input(tmp_path, user_id=1) is None

    set_pending_input(
        tmp_path, user_id=1, pending=PendingInput(kind="add_task", due=date(2026, 1, 15))
    )
    pending = get_pending_input(tmp_path, user_id=1)
    assert pending is not None
    assert pending.kind == "add_task"
    assert pending.due == date(2026, 1, 15)

    clear_pending_input(tmp_path, user_id=1)
    assert get_pending_input(tmp_path, user_id=1) is None

    set_pending_input(tmp_path, user_id=1, pending=PendingInput(kind="add_task", due=None))
    pending2 = get_pending_input(tmp_path, user_id=1)
    assert pending2 is not None
    assert pending2.kind == "add_task"
    assert pending2.due is None


def test_quick_notes_old_format_supported(tmp_path: Path) -> None:
    path = tmp_path / "notes" / "2026-01-15.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("- 09:30 legacy note\n", encoding="utf-8")

    items = list_quick_notes(tmp_path, day=date(2026, 1, 15), limit=10)
    assert items == ["- 09:30 legacy note"]
