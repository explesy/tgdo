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
        return {"next_task_id": 1}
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
