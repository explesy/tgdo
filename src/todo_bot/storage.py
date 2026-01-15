from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

TASK_LINE_RE = re.compile(r"^- \[(?P<done>[ xX])\] \((?P<id>\d+)\) (?P<text>.+?)\s*$")


@dataclass(frozen=True)
class Task:
    id: int
    text: str
    done: bool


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


def _read_meta(storage_root: Path) -> dict:
    path = _meta_path(storage_root)
    if not path.exists():
        return {"next_task_id": 1, "next_rule_id": 1}
    return json.loads(path.read_text(encoding="utf-8"))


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


def _write_json_atomic(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_path, path)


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


def add_quick_note(storage_root: Path, text: str, now: datetime | None = None) -> None:
    ensure_storage(storage_root)
    now = now or datetime.now()
    path = notes_for_date_path(storage_root, now.date())
    append_line(path, f"- {now.strftime('%H:%M')} {text}")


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
    updated_task = Task(id=task_id, text=found.task.text, done=done)
    return TaskLocation(path=found.path, line_index=found.line_index, task=updated_task)


def delete_task(storage_root: Path, task_id: int) -> bool:
    found = find_task(storage_root, task_id)
    if not found:
        return False
    lines = read_lines(found.path)
    del lines[found.line_index]
    write_lines_atomic(found.path, lines)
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


def list_quick_notes(storage_root: Path, day: date, limit: int = 20) -> list[str]:
    path = notes_for_date_path(storage_root, day)
    lines = read_lines(path)
    items = [line for line in lines if line.strip().startswith("- ")]
    return items[-limit:]
