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

MENU_TODAY = "📅 Today"
MENU_INBOX = "📥 Inbox"
MENU_NEXT_7 = "🗓️ Next 7 days"
MENU_NOTES_TODAY = "🗒️ Notes today"
MENU_REPEATS = "🔁 Repeats"

TASK_CB_PREFIX = "task"
TODAY_CB_PREFIX = "today"

TODAY_PAGE_SIZE = 10


@dataclass(frozen=True)
class TaskCallback:
    action: str  # "done" | "undo"
    task_id: int
    due: date
    offset: int


@dataclass(frozen=True)
class TodayPageCallback:
    due: date
    offset: int


def encode_task_callback(*, action: str, task_id: int, due: date, offset: int) -> str:
    return f"{TASK_CB_PREFIX}:{action}:{task_id}:{due.isoformat()}:{offset}"


def decode_task_callback(data: str) -> TaskCallback | None:
    parts = data.split(":")
    if len(parts) != 5:
        return None
    prefix, action, task_id_raw, due_raw, offset_raw = parts
    if prefix != TASK_CB_PREFIX:
        return None
    if action not in {"done", "undo"}:
        return None
    if not task_id_raw.isdigit() or not offset_raw.isdigit():
        return None
    try:
        due = date.fromisoformat(due_raw)
    except ValueError:
        return None
    return TaskCallback(action=action, task_id=int(task_id_raw), due=due, offset=int(offset_raw))


def encode_today_page_callback(*, due: date, offset: int) -> str:
    return f"{TODAY_CB_PREFIX}:page:{due.isoformat()}:{offset}"


def decode_today_page_callback(data: str) -> TodayPageCallback | None:
    parts = data.split(":")
    if len(parts) != 4:
        return None
    prefix, kind, due_raw, offset_raw = parts
    if prefix != TODAY_CB_PREFIX or kind != "page":
        return None
    if not offset_raw.isdigit():
        return None
    try:
        due = date.fromisoformat(due_raw)
    except ValueError:
        return None
    return TodayPageCallback(due=due, offset=int(offset_raw))


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=MENU_TODAY), KeyboardButton(text=MENU_INBOX)],
            [KeyboardButton(text=MENU_NEXT_7), KeyboardButton(text=MENU_NOTES_TODAY)],
            [KeyboardButton(text=MENU_REPEATS)],
        ],
        resize_keyboard=True,
        selective=True,
    )


def paginate_tasks(*, tasks: list[Task], offset: int) -> tuple[list[Task], int | None, int | None]:
    offset = max(0, min(offset, max(0, len(tasks) - 1)))
    page = tasks[offset : offset + TODAY_PAGE_SIZE]
    prev_offset = offset - TODAY_PAGE_SIZE if offset - TODAY_PAGE_SIZE >= 0 else None
    next_offset = offset + TODAY_PAGE_SIZE if offset + TODAY_PAGE_SIZE < len(tasks) else None
    return page, prev_offset, next_offset


def today_inline_keyboard(*, due: date, tasks: list[Task], offset: int) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    page, prev_offset, next_offset = paginate_tasks(tasks=tasks, offset=offset)
    for task in page:
        if task.done:
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"Undo ({task.id})",
                        callback_data=encode_task_callback(
                            action="undo", task_id=task.id, due=due, offset=offset
                        ),
                    )
                ]
            )
        else:
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"Done ({task.id})",
                        callback_data=encode_task_callback(
                            action="done", task_id=task.id, due=due, offset=offset
                        ),
                    )
                ]
            )
    nav_row: list[InlineKeyboardButton] = []
    if prev_offset is not None:
        nav_row.append(
            InlineKeyboardButton(
                text="Prev", callback_data=encode_today_page_callback(due=due, offset=prev_offset)
            )
        )
    if next_offset is not None:
        nav_row.append(
            InlineKeyboardButton(
                text="More", callback_data=encode_today_page_callback(due=due, offset=next_offset)
            )
        )
    if nav_row:
        rows.append(nav_row)
    return InlineKeyboardMarkup(inline_keyboard=rows)
