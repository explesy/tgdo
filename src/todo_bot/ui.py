from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from .storage import Task

CB_PREFIX = "task"


@dataclass(frozen=True)
class TaskCallback:
    action: str  # "done" | "undo"
    task_id: int
    due: date


def encode_task_callback(*, action: str, task_id: int, due: date) -> str:
    return f"{CB_PREFIX}:{action}:{task_id}:{due.isoformat()}"


def decode_task_callback(data: str) -> TaskCallback | None:
    parts = data.split(":")
    if len(parts) != 4:
        return None
    prefix, action, task_id_raw, due_raw = parts
    if prefix != CB_PREFIX:
        return None
    if action not in {"done", "undo"}:
        return None
    if not task_id_raw.isdigit():
        return None
    try:
        due = date.fromisoformat(due_raw)
    except ValueError:
        return None
    return TaskCallback(action=action, task_id=int(task_id_raw), due=due)


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Today"), KeyboardButton(text="Inbox")],
            [KeyboardButton(text="Next 7 days"), KeyboardButton(text="Notes today")],
            [KeyboardButton(text="Repeats")],
        ],
        resize_keyboard=True,
        selective=True,
    )


def today_inline_keyboard(*, due: date, tasks: list[Task]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for task in tasks:
        if task.done:
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"Undo ({task.id})",
                        callback_data=encode_task_callback(action="undo", task_id=task.id, due=due),
                    )
                ]
            )
        else:
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"Done ({task.id})",
                        callback_data=encode_task_callback(action="done", task_id=task.id, due=due),
                    )
                ]
            )
    return InlineKeyboardMarkup(inline_keyboard=rows)
