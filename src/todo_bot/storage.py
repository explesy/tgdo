from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from .parsing import parse_time

TASK_LINE_RE = re.compile(r"^- \[(?P<done>[ xX])\] \((?P<id>\d+)\) (?P<text>.+?)\s*$")
NOTE_LINE_RE = re.compile(r"^- \((?P<id>\d+)\) (?P<time>\d{2}:\d{2}) (?P<text>.+?)\s*$")
NOTE_LINE_OLD_RE = re.compile(r"^- (?P<time>\d{2}:\d{2}) (?P<text>.+?)\s*$")


@dataclass(frozen=True)
class Task:
    id: int
    text: str
    done: bool


@dataclass(frozen=True)
class Note:
    id: int
    text: str
    created_at: datetime


@dataclass(frozen=True)
class Reminder:
    task_id: int
    due: date
    time: str
    chat_id: int
    created_at: datetime


def ensure_storage(storage_root: Path) -> None:
    (storage_root / "tasks").mkdir(parents=True, exist_ok=True)
    (storage_root / "notes").mkdir(parents=True, exist_ok=True)


def inbox_path(storage_root: Path) -> Path:
    return storage_root / "tasks" / "inbox.md"


def tasks_for_date_path(storage_root: Path, due: date) -> Path:
    return storage_root / "tasks" / f"{due.isoformat()}.md"


def notes_for_date_path(storage_root: Path, day: date) -> Path:
    return storage_root / "notes" / f"{day.isoformat()}.md"


def _meta_path(storage_root: Path) -> Path:
    return storage_root / "meta.json"


def _reminders_path(storage_root: Path) -> Path:
    return storage_root / "reminders.json"


def _read_meta(storage_root: Path) -> dict:
    path = _meta_path(storage_root)
    if not path.exists():
        return {"next_task_id": 1, "next_rule_id": 1, "next_note_id": 1}
    data = json.loads(path.read_text(encoding="utf-8"))
    # Добавляем next_note_id для обратной совместимости
    if "next_note_id" not in data:
        data["next_note_id"] = 1
    return data


def _write_meta_atomic(storage_root: Path, meta: dict) -> None:
    path = _meta_path(storage_root)
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_path, path)


def next_task_id(storage_root: Path) -> int:
    meta = _read_meta(storage_root)
    next_id = int(meta.get("next_task_id", 1))
    meta["next_task_id"] = next_id + 1
    _write_meta_atomic(storage_root, meta)
    return next_id


def next_rule_id(storage_root: Path) -> int:
    meta = _read_meta(storage_root)
    next_id = int(meta.get("next_rule_id", 1))
    meta["next_rule_id"] = next_id + 1
    _write_meta_atomic(storage_root, meta)
    return next_id


def next_note_id(storage_root: Path) -> int:
    meta = _read_meta(storage_root)
    next_id = int(meta.get("next_note_id", 1))
    meta["next_note_id"] = next_id + 1
    _write_meta_atomic(storage_root, meta)
    return next_id


def _write_json_atomic(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_path, path)


def _read_reminders(storage_root: Path) -> list[object]:
    path = _reminders_path(storage_root)
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        return []
    return list(data)


def _write_reminders(storage_root: Path, reminders: list[object]) -> None:
    _write_json_atomic(_reminders_path(storage_root), reminders)


def _reminder_from_dict(data: dict) -> Reminder | None:
    task_id = data.get("task_id")
    due_raw = data.get("due")
    time_raw = data.get("time")
    chat_id = data.get("chat_id")
    created_at_raw = data.get("created_at")
    if not isinstance(task_id, int):
        return None
    if not isinstance(due_raw, str):
        return None
    if not isinstance(time_raw, str):
        return None
    if not isinstance(chat_id, int):
        return None
    if not isinstance(created_at_raw, str):
        return None
    try:
        due = date.fromisoformat(due_raw)
    except ValueError:
        return None
    if parse_time(time_raw) is None:
        return None
    try:
        created_at = datetime.fromisoformat(created_at_raw)
    except ValueError:
        return None
    return Reminder(
        task_id=task_id,
        due=due,
        time=time_raw,
        chat_id=chat_id,
        created_at=created_at,
    )


def _remind_at(reminder: Reminder) -> datetime:
    parsed = parse_time(reminder.time)
    if parsed is None:
        return datetime.max
    return datetime.combine(reminder.due, parsed)


def list_reminders(storage_root: Path) -> list[Reminder]:
    ensure_storage(storage_root)
    raw = _read_reminders(storage_root)
    reminders: list[Reminder] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        reminder = _reminder_from_dict(item)
        if reminder:
            reminders.append(reminder)
    return sorted(reminders, key=_remind_at)


def add_reminder(
    storage_root: Path,
    task_id: int,
    *,
    due: date,
    time_str: str,
    chat_id: int,
    created_at: datetime | None = None,
) -> Reminder:
    ensure_storage(storage_root)
    if parse_time(time_str) is None:
        raise ValueError("Invalid reminder time")
    created = created_at or datetime.now()
    raw = _read_reminders(storage_root)
    updated: list[object] = []
    for item in raw:
        if isinstance(item, dict) and item.get("task_id") == task_id:
            continue
        updated.append(item)
    reminder = {
        "task_id": task_id,
        "due": due.isoformat(),
        "time": time_str,
        "chat_id": chat_id,
        "created_at": created.isoformat(),
    }
    updated.append(reminder)
    _write_reminders(storage_root, updated)
    created_reminder = _reminder_from_dict(reminder)
    if created_reminder is None:
        raise RuntimeError("Failed to create reminder")
    return created_reminder


def update_reminder_due(storage_root: Path, task_id: int, *, new_due: date) -> bool:
    ensure_storage(storage_root)
    raw = _read_reminders(storage_root)
    updated: list[object] = []
    changed = False
    for item in raw:
        if isinstance(item, dict) and item.get("task_id") == task_id:
            item2 = dict(item)
            item2["due"] = new_due.isoformat()
            updated.append(item2)
            changed = True
            continue
        updated.append(item)
    if changed:
        _write_reminders(storage_root, updated)
    return changed


def delete_reminder(storage_root: Path, task_id: int) -> bool:
    ensure_storage(storage_root)
    raw = _read_reminders(storage_root)
    updated: list[object] = []
    deleted = False
    for item in raw:
        if isinstance(item, dict) and item.get("task_id") == task_id:
            deleted = True
            continue
        updated.append(item)
    if deleted:
        _write_reminders(storage_root, updated)
    return deleted


def pop_due_reminders(storage_root: Path, *, now: datetime) -> list[Reminder]:
    ensure_storage(storage_root)
    raw = _read_reminders(storage_root)
    kept: list[object] = []
    due: list[Reminder] = []
    changed = False
    for item in raw:
        if not isinstance(item, dict):
            kept.append(item)
            continue
        reminder = _reminder_from_dict(item)
        if reminder is None:
            kept.append(item)
            continue
        if _remind_at(reminder) <= now:
            due.append(reminder)
            changed = True
            continue
        kept.append(item)
    if changed:
        _write_reminders(storage_root, kept)
    return sorted(due, key=_remind_at)


@dataclass(frozen=True)
class PendingInput:
    kind: str  # "add_task" | "add_note"
    due: date | None


def _ui_state_path(storage_root: Path) -> Path:
    return storage_root / "ui_state.json"


def get_pending_input(storage_root: Path, *, user_id: int) -> PendingInput | None:
    ensure_storage(storage_root)
    path = _ui_state_path(storage_root)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return None
    raw = data.get(str(user_id))
    if not isinstance(raw, dict):
        return None
    kind = raw.get("kind")
    due_raw = raw.get("due")
    if kind not in {"add_task", "add_note"}:
        return None
    if due_raw is None:
        return PendingInput(kind=str(kind), due=None)
    if not isinstance(due_raw, str):
        return None
    try:
        due = date.fromisoformat(due_raw)
    except ValueError:
        return None
    return PendingInput(kind=str(kind), due=due)


def set_pending_input(storage_root: Path, *, user_id: int, pending: PendingInput) -> None:
    ensure_storage(storage_root)
    path = _ui_state_path(storage_root)
    data: dict[str, object] = {}
    if path.exists():
        current = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(current, dict):
            data = dict(current)
    data[str(user_id)] = {
        "kind": pending.kind,
        "due": pending.due.isoformat() if pending.due else None,
    }
    _write_json_atomic(path, data)


def clear_pending_input(storage_root: Path, *, user_id: int) -> None:
    ensure_storage(storage_root)
    path = _ui_state_path(storage_root)
    if not path.exists():
        return
    current = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(current, dict):
        _write_json_atomic(path, {})
        return
    if str(user_id) not in current:
        return
    current2 = dict(current)
    del current2[str(user_id)]
    _write_json_atomic(path, current2)


def append_line(path: Path, line: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(line.rstrip("\n") + "\n")


def read_lines(path: Path) -> list[str]:
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8").splitlines()


def write_lines_atomic(path: Path, lines: Iterable[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    os.replace(tmp_path, path)


def parse_tasks(lines: Iterable[str]) -> list[Task]:
    tasks: list[Task] = []
    for line in lines:
        match = TASK_LINE_RE.match(line)
        if not match:
            continue
        tasks.append(
            Task(
                id=int(match.group("id")),
                text=match.group("text"),
                done=(match.group("done").strip().lower() == "x"),
            )
        )
    return tasks


@dataclass(frozen=True)
class RecurringRule:
    id: int
    kind: str  # "daily" | "dow"
    text: str
    dows: list[int]
    active: bool


def _recurring_rules_path(storage_root: Path) -> Path:
    return storage_root / "recurring_rules.json"


def _recurring_instances_path(storage_root: Path) -> Path:
    return storage_root / "recurring_instances.json"


def _read_recurring_rules(storage_root: Path) -> list[object]:
    path = _recurring_rules_path(storage_root)
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        return []
    return list(data)


def _write_recurring_rules(storage_root: Path, rules: list[object]) -> None:
    _write_json_atomic(_recurring_rules_path(storage_root), rules)


def _read_recurring_instances(storage_root: Path) -> dict[str, int]:
    path = _recurring_instances_path(storage_root)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return {}
    result: dict[str, int] = {}
    for key, value in data.items():
        if isinstance(key, str) and isinstance(value, int):
            result[key] = value
    return result


def _write_recurring_instances(storage_root: Path, instances: dict[str, int]) -> None:
    _write_json_atomic(_recurring_instances_path(storage_root), instances)


def _rule_from_dict(data: dict) -> RecurringRule | None:
    if not isinstance(data.get("id"), int):
        return None
    kind = data.get("kind")
    text = data.get("text")
    dows = data.get("dows", [])
    active = data.get("active", True)
    if kind not in {"daily", "dow"}:
        return None
    if not isinstance(text, str) or not text.strip():
        return None
    if not isinstance(dows, list) or any(not isinstance(d, int) for d in dows):
        return None
    if not isinstance(active, bool):
        return None
    return RecurringRule(
        id=int(data["id"]), kind=str(kind), text=text.strip(), dows=dows, active=active
    )


def list_recurring_rules(storage_root: Path) -> list[RecurringRule]:
    ensure_storage(storage_root)
    rules_raw = _read_recurring_rules(storage_root)
    rules: list[RecurringRule] = []
    for item in rules_raw:
        if not isinstance(item, dict):
            continue
        rule = _rule_from_dict(item)
        if rule:
            rules.append(rule)
    return sorted(rules, key=lambda r: r.id)


def add_recurring_daily(storage_root: Path, text: str) -> RecurringRule:
    ensure_storage(storage_root)
    rule_id = next_rule_id(storage_root)
    rule = {"id": rule_id, "kind": "daily", "text": text.strip(), "dows": [], "active": True}
    rules = _read_recurring_rules(storage_root)
    rules.append(rule)
    _write_recurring_rules(storage_root, rules)
    created = _rule_from_dict(rule)
    if created is None:
        raise RuntimeError("Failed to create recurring rule")
    return created


def add_recurring_dow(storage_root: Path, text: str, dows: list[int]) -> RecurringRule:
    ensure_storage(storage_root)
    rule_id = next_rule_id(storage_root)
    unique_dows = sorted({d for d in dows if 0 <= d <= 6})
    rule = {"id": rule_id, "kind": "dow", "text": text.strip(), "dows": unique_dows, "active": True}
    rules = _read_recurring_rules(storage_root)
    rules.append(rule)
    _write_recurring_rules(storage_root, rules)
    created = _rule_from_dict(rule)
    if created is None:
        raise RuntimeError("Failed to create recurring rule")
    return created


def delete_recurring_rule(storage_root: Path, rule_id: int) -> bool:
    ensure_storage(storage_root)
    rules = _read_recurring_rules(storage_root)
    kept: list[object] = []
    deleted = False
    for rule in rules:
        if isinstance(rule, dict) and rule.get("id") == rule_id:
            deleted = True
            continue
        kept.append(rule)
    if deleted:
        _write_recurring_rules(storage_root, kept)
    return deleted


def _matches_rule(rule: RecurringRule, day: date) -> bool:
    if not rule.active:
        return False
    if rule.kind == "daily":
        return True
    if rule.kind == "dow":
        return day.weekday() in set(rule.dows)
    return False


def generate_recurring_tasks_for_date(storage_root: Path, day: date) -> list[Task]:
    ensure_storage(storage_root)
    rules = list_recurring_rules(storage_root)
    if not rules:
        return []

    instances = _read_recurring_instances(storage_root)
    created: list[Task] = []

    for rule in rules:
        if not _matches_rule(rule, day):
            continue
        key = f"{rule.id}:{day.isoformat()}"
        if key in instances:
            continue
        task = add_task(storage_root, rule.text, due=day)
        instances[key] = task.id
        created.append(task)

    if created:
        _write_recurring_instances(storage_root, instances)

    return created


def add_task(storage_root: Path, text: str, due: date | None) -> Task:
    ensure_storage(storage_root)
    task_id = next_task_id(storage_root)
    path = tasks_for_date_path(storage_root, due) if due else inbox_path(storage_root)
    append_line(path, f"- [ ] ({task_id}) {text}")
    return Task(id=task_id, text=text, done=False)


@dataclass(frozen=True)
class NoteContext:
    chat_id: int | None
    message_id: int | None


def _notes_meta_path(storage_root: Path) -> Path:
    return storage_root / "notes_meta.json"


def _read_notes_meta(storage_root: Path) -> dict[str, dict]:
    path = _notes_meta_path(storage_root)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return {}
    return {str(k): v for k, v in data.items() if isinstance(v, dict)}


def _write_notes_meta(storage_root: Path, meta: dict[str, dict]) -> None:
    _write_json_atomic(_notes_meta_path(storage_root), meta)


def add_quick_note(
    storage_root: Path,
    text: str,
    now: datetime | None = None,
    context: NoteContext | None = None,
) -> Note:
    ensure_storage(storage_root)
    now = now or datetime.now()
    note_id = next_note_id(storage_root)
    path = notes_for_date_path(storage_root, now.date())
    append_line(path, f"- ({note_id}) {now.strftime('%H:%M')} {text}")

    # Сохраняем контекст, если есть
    if context and (context.chat_id is not None or context.message_id is not None):
        meta = _read_notes_meta(storage_root)
        meta[str(note_id)] = {
            "chat_id": context.chat_id,
            "message_id": context.message_id,
        }
        _write_notes_meta(storage_root, meta)

    return Note(id=note_id, text=text, created_at=now)


def _all_task_files(storage_root: Path) -> list[Path]:
    ensure_storage(storage_root)
    task_dir = storage_root / "tasks"
    files = [inbox_path(storage_root)]
    files.extend(sorted(p for p in task_dir.glob("*.md") if p.name != "inbox.md"))
    return [p for p in files if p.exists()]


@dataclass(frozen=True)
class TaskLocation:
    path: Path
    line_index: int
    task: Task


def find_task(storage_root: Path, task_id: int) -> TaskLocation | None:
    for path in _all_task_files(storage_root):
        lines = read_lines(path)
        for index, line in enumerate(lines):
            match = TASK_LINE_RE.match(line)
            if not match:
                continue
            if int(match.group("id")) != task_id:
                continue
            task = Task(
                id=task_id,
                text=match.group("text"),
                done=(match.group("done").strip().lower() == "x"),
            )
            return TaskLocation(path=path, line_index=index, task=task)
    return None


def update_task_status(storage_root: Path, task_id: int, done: bool) -> TaskLocation | None:
    found = find_task(storage_root, task_id)
    if not found:
        return None
    lines = read_lines(found.path)
    prefix = "- [x]" if done else "- [ ]"
    lines[found.line_index] = f"{prefix} ({task_id}) {found.task.text}"
    write_lines_atomic(found.path, lines)
    if done:
        delete_reminder(storage_root, task_id)
    updated_task = Task(id=task_id, text=found.task.text, done=done)
    return TaskLocation(path=found.path, line_index=found.line_index, task=updated_task)


def delete_task(storage_root: Path, task_id: int) -> bool:
    found = find_task(storage_root, task_id)
    if not found:
        return False
    lines = read_lines(found.path)
    del lines[found.line_index]
    write_lines_atomic(found.path, lines)
    delete_reminder(storage_root, task_id)
    return True


def move_task(storage_root: Path, task_id: int, new_due: date | None) -> bool:
    found = find_task(storage_root, task_id)
    if not found:
        return False
    old_lines = read_lines(found.path)
    del old_lines[found.line_index]
    write_lines_atomic(found.path, old_lines)
    new_path = tasks_for_date_path(storage_root, new_due) if new_due else inbox_path(storage_root)
    prefix = "- [x]" if found.task.done else "- [ ]"
    append_line(new_path, f"{prefix} ({task_id}) {found.task.text}")
    if new_due is None:
        delete_reminder(storage_root, task_id)
    else:
        update_reminder_due(storage_root, task_id, new_due=new_due)
    return True


def list_tasks_for_date(storage_root: Path, due: date) -> list[Task]:
    path = tasks_for_date_path(storage_root, due)
    return parse_tasks(read_lines(path))


def list_inbox_tasks(storage_root: Path) -> list[Task]:
    path = inbox_path(storage_root)
    return parse_tasks(read_lines(path))


def list_tasks_next_days(
    storage_root: Path, *, start: date, days: int
) -> list[tuple[date, list[Task]]]:
    if days <= 0:
        return []
    result: list[tuple[date, list[Task]]] = []
    for offset in range(days):
        day = date.fromordinal(start.toordinal() + offset)
        result.append((day, list_tasks_for_date(storage_root, day)))
    return result


@dataclass(frozen=True)
class NoteLocation:
    path: Path
    line_index: int
    note: Note


def parse_notes(lines: Iterable[str]) -> list[Note]:
    notes: list[Note] = []
    for line in lines:
        # Пробуем новый формат с ID
        match = NOTE_LINE_RE.match(line)
        if match:
            try:
                note_id = int(match.group("id"))
                time_str = match.group("time")
                text = match.group("text")
                # Парсим время для создания datetime
                hour, minute = map(int, time_str.split(":"))
                # Используем сегодняшнюю дату (точная дата не важна для парсинга)
                created_at = datetime.now().replace(
                    hour=hour, minute=minute, second=0, microsecond=0
                )
                notes.append(Note(id=note_id, text=text, created_at=created_at))
            except (ValueError, IndexError):
                continue
            continue
        # Старый формат без ID (для обратной совместимости)
        match_old = NOTE_LINE_OLD_RE.match(line)
        if match_old:
            try:
                time_str = match_old.group("time")
                text = match_old.group("text")
                hour, minute = map(int, time_str.split(":"))
                created_at = datetime.now().replace(
                    hour=hour, minute=minute, second=0, microsecond=0
                )
                # Присваиваем временный ID для старых заметок
                notes.append(Note(id=-1, text=text, created_at=created_at))
            except (ValueError, IndexError):
                continue
    return notes


def find_note(storage_root: Path, note_id: int) -> NoteLocation | None:
    ensure_storage(storage_root)
    # Ищем во всех файлах заметок
    notes_dir = storage_root / "notes"
    if not notes_dir.exists():
        return None

    for note_file in sorted(notes_dir.glob("*.md")):
        lines = read_lines(note_file)
        for index, line in enumerate(lines):
            match = NOTE_LINE_RE.match(line)
            if not match:
                continue
            if int(match.group("id")) != note_id:
                continue
            try:
                time_str = match.group("time")
                text = match.group("text")
                hour, minute = map(int, time_str.split(":"))
                created_at = datetime.now().replace(
                    hour=hour, minute=minute, second=0, microsecond=0
                )
                note = Note(id=note_id, text=text, created_at=created_at)
                return NoteLocation(path=note_file, line_index=index, note=note)
            except (ValueError, IndexError):
                continue
    return None


def edit_note(storage_root: Path, note_id: int, new_text: str) -> Note | None:
    found = find_note(storage_root, note_id)
    if not found:
        return None
    lines = read_lines(found.path)
    # Обновляем строку с новым текстом
    time_str = found.note.created_at.strftime("%H:%M")
    lines[found.line_index] = f"- ({note_id}) {time_str} {new_text}"
    write_lines_atomic(found.path, lines)
    updated_note = Note(id=note_id, text=new_text, created_at=found.note.created_at)
    return updated_note


def delete_note(storage_root: Path, note_id: int) -> bool:
    found = find_note(storage_root, note_id)
    if not found:
        return False
    lines = read_lines(found.path)
    del lines[found.line_index]
    write_lines_atomic(found.path, lines)

    # Удаляем контекст из метаданных
    meta = _read_notes_meta(storage_root)
    if str(note_id) in meta:
        del meta[str(note_id)]
        _write_notes_meta(storage_root, meta)

    return True


def get_note_context(storage_root: Path, note_id: int) -> NoteContext | None:
    meta = _read_notes_meta(storage_root)
    note_meta = meta.get(str(note_id))
    if not note_meta:
        return None
    return NoteContext(
        chat_id=note_meta.get("chat_id"),
        message_id=note_meta.get("message_id"),
    )


def list_quick_notes(storage_root: Path, day: date, limit: int = 20) -> list[str]:
    path = notes_for_date_path(storage_root, day)
    lines = read_lines(path)
    # Поддерживаем оба формата для обратной совместимости
    items: list[str] = []
    for line in lines:
        if NOTE_LINE_RE.match(line) or NOTE_LINE_OLD_RE.match(line):
            items.append(line)
    return items[-limit:]


def list_notes_for_date(storage_root: Path, day: date) -> list[Note]:
    path = notes_for_date_path(storage_root, day)
    return parse_notes(read_lines(path))


def list_done_tasks_for_date(storage_root: Path, due: date) -> list[Task]:
    """Возвращает только выполненные задачи на дату."""
    tasks = list_tasks_for_date(storage_root, due)
    return [t for t in tasks if t.done]


def list_done_tasks_range(
    storage_root: Path, *, start: date, end: date
) -> list[tuple[date, list[Task]]]:
    """Возвращает выполненные задачи в диапазоне дат."""
    result: list[tuple[date, list[Task]]] = []
    current = start
    while current <= end:
        done_tasks = list_done_tasks_for_date(storage_root, current)
        if done_tasks:
            result.append((current, done_tasks))
        current = date.fromordinal(current.toordinal() + 1)
    return result


def cleanup_done_tasks(storage_root: Path, older_than_days: int = 30) -> int:
    """Удаляет выполненные задачи старше указанного количества дней."""
    cutoff_date = date.today() - timedelta(days=older_than_days)
    deleted_count = 0

    for path in _all_task_files(storage_root):
        lines = read_lines(path)
        new_lines: list[str] = []
        changed = False

        for line in lines:
            match = TASK_LINE_RE.match(line)
            if not match:
                new_lines.append(line)
                continue

            done = match.group("done").strip().lower() == "x"

            # Если задача выполнена, проверяем дату файла
            if done:
                # Пытаемся определить дату из имени файла
                if path.name == "inbox.md":
                    # Задачи в inbox не удаляем по дате
                    new_lines.append(line)
                else:
                    try:
                        file_date = date.fromisoformat(path.stem)
                        if file_date < cutoff_date:
                            changed = True
                            deleted_count += 1
                            continue
                    except ValueError:
                        pass

            new_lines.append(line)

        if changed:
            write_lines_atomic(path, new_lines)

    return deleted_count
