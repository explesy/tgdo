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
UI_CB_PREFIX = "ui"

TODAY_PAGE_SIZE = 10

FILTER_ALL = "all"
FILTER_OPEN = "open"
FILTER_DONE = "done"

FILTERS: set[str] = {FILTER_ALL, FILTER_OPEN, FILTER_DONE}


@dataclass(frozen=True)
class TaskCallback:
    action: str  # "done" | "undo" | "del" | "copy" | "move_today" | "move_tomorrow" | "move_inbox"
    task_id: int
    due: date
    offset: int
    flt: str


@dataclass(frozen=True)
class TodayPageCallback:
    due: date
    offset: int
    flt: str


@dataclass(frozen=True)
class UiCallback:
    action: str  # "refresh" | "stats" | "add_task" | "add_note" | "filter_all" | "filter_open" | "filter_done"
    due: date
    offset: int
    flt: str


def encode_task_callback(*, action: str, task_id: int, due: date, offset: int, flt: str) -> str:
    return f"{TASK_CB_PREFIX}:{action}:{task_id}:{due.isoformat()}:{offset}:{flt}"


def decode_task_callback(data: str) -> TaskCallback | None:
    parts = data.split(":")
    if len(parts) == 5:
        # Backward compatible: task:<action>:<id>:<due>:<offset>
        prefix, action, task_id_raw, due_raw, offset_raw = parts
        flt = FILTER_ALL
    elif len(parts) == 6:
        prefix, action, task_id_raw, due_raw, offset_raw, flt = parts
    else:
        return None
    if prefix != TASK_CB_PREFIX:
        return None
    if action not in {"done", "undo", "del", "copy", "move_today", "move_tomorrow", "move_inbox"}:
        return None
    if not task_id_raw.isdigit() or not offset_raw.isdigit():
        return None
    if flt not in FILTERS:
        return None
    try:
        due = date.fromisoformat(due_raw)
    except ValueError:
        return None
    return TaskCallback(
        action=action, task_id=int(task_id_raw), due=due, offset=int(offset_raw), flt=flt
    )


def encode_today_page_callback(*, due: date, offset: int, flt: str) -> str:
    return f"{TODAY_CB_PREFIX}:page:{due.isoformat()}:{offset}:{flt}"


def decode_today_page_callback(data: str) -> TodayPageCallback | None:
    parts = data.split(":")
    if len(parts) == 4:
        # Backward compatible: today:page:<due>:<offset>
        prefix, kind, due_raw, offset_raw = parts
        flt = FILTER_ALL
    elif len(parts) == 5:
        prefix, kind, due_raw, offset_raw, flt = parts
    else:
        return None
    if prefix != TODAY_CB_PREFIX or kind != "page":
        return None
    if not offset_raw.isdigit():
        return None
    if flt not in FILTERS:
        return None
    try:
        due = date.fromisoformat(due_raw)
    except ValueError:
        return None
    return TodayPageCallback(due=due, offset=int(offset_raw), flt=flt)


def encode_ui_callback(*, action: str, due: date, offset: int, flt: str) -> str:
    return f"{UI_CB_PREFIX}:{action}:{due.isoformat()}:{offset}:{flt}"


def decode_ui_callback(data: str) -> UiCallback | None:
    parts = data.split(":")
    if len(parts) != 5:
        return None
    prefix, action, due_raw, offset_raw, flt = parts
    if prefix != UI_CB_PREFIX:
        return None
    if action not in {
        "refresh",
        "stats",
        "add_task",
        "add_note",
        "filter_all",
        "filter_open",
        "filter_done",
    }:
        return None
    if not offset_raw.isdigit():
        return None
    if flt not in FILTERS:
        return None
    try:
        due = date.fromisoformat(due_raw)
    except ValueError:
        return None
    return UiCallback(action=action, due=due, offset=int(offset_raw), flt=flt)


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
    if not tasks:
        return [], None, None
    offset = max(0, min(offset, max(0, len(tasks) - 1)))
    page = tasks[offset : offset + TODAY_PAGE_SIZE]
    prev_offset = offset - TODAY_PAGE_SIZE if offset - TODAY_PAGE_SIZE >= 0 else None
    next_offset = offset + TODAY_PAGE_SIZE if offset + TODAY_PAGE_SIZE < len(tasks) else None
    return page, prev_offset, next_offset


def today_inline_keyboard(
    *, due: date, tasks: list[Task], offset: int, flt: str
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    page, prev_offset, next_offset = paginate_tasks(tasks=tasks, offset=offset)

    rows.append(
        [
            InlineKeyboardButton(
                text="All",
                callback_data=encode_ui_callback(
                    action="filter_all", due=due, offset=0, flt=FILTER_ALL
                ),
            ),
            InlineKeyboardButton(
                text="Open",
                callback_data=encode_ui_callback(
                    action="filter_open", due=due, offset=0, flt=FILTER_OPEN
                ),
            ),
            InlineKeyboardButton(
                text="Done",
                callback_data=encode_ui_callback(
                    action="filter_done", due=due, offset=0, flt=FILTER_DONE
                ),
            ),
        ]
    )

    for task in page:
        status_action = "undo" if task.done else "done"
        status_label = "Undo" if task.done else "Done"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{status_label} ({task.id})",
                    callback_data=encode_task_callback(
                        action=status_action, task_id=task.id, due=due, offset=offset, flt=flt
                    ),
                ),
                InlineKeyboardButton(
                    text="Copy",
                    callback_data=encode_task_callback(
                        action="copy", task_id=task.id, due=due, offset=offset, flt=flt
                    ),
                ),
                InlineKeyboardButton(
                    text="Del",
                    callback_data=encode_task_callback(
                        action="del", task_id=task.id, due=due, offset=offset, flt=flt
                    ),
                ),
            ]
        )
        rows.append(
            [
                InlineKeyboardButton(
                    text="→Today",
                    callback_data=encode_task_callback(
                        action="move_today", task_id=task.id, due=due, offset=offset, flt=flt
                    ),
                ),
                InlineKeyboardButton(
                    text="→Tomorrow",
                    callback_data=encode_task_callback(
                        action="move_tomorrow", task_id=task.id, due=due, offset=offset, flt=flt
                    ),
                ),
                InlineKeyboardButton(
                    text="→Inbox",
                    callback_data=encode_task_callback(
                        action="move_inbox", task_id=task.id, due=due, offset=offset, flt=flt
                    ),
                ),
            ]
        )
    nav_row: list[InlineKeyboardButton] = []
    if prev_offset is not None:
        nav_row.append(
            InlineKeyboardButton(
                text="Prev",
                callback_data=encode_today_page_callback(due=due, offset=prev_offset, flt=flt),
            )
        )
    if next_offset is not None:
        nav_row.append(
            InlineKeyboardButton(
                text="More",
                callback_data=encode_today_page_callback(due=due, offset=next_offset, flt=flt),
            )
        )
    if nav_row:
        rows.append(nav_row)

    rows.append(
        [
            InlineKeyboardButton(
                text="Add task",
                callback_data=encode_ui_callback(
                    action="add_task", due=due, offset=offset, flt=flt
                ),
            ),
            InlineKeyboardButton(
                text="Add note",
                callback_data=encode_ui_callback(
                    action="add_note", due=due, offset=offset, flt=flt
                ),
            ),
            InlineKeyboardButton(
                text="Refresh",
                callback_data=encode_ui_callback(action="refresh", due=due, offset=offset, flt=flt),
            ),
            InlineKeyboardButton(
                text="Stats",
                callback_data=encode_ui_callback(action="stats", due=due, offset=offset, flt=flt),
            ),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
