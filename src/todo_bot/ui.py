from __future__ import annotations

import calendar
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
CAL_CB_PREFIX = "cal"

TODAY_PAGE_SIZE = 10

FILTER_ALL = "all"
FILTER_OPEN = "open"
FILTER_DONE = "done"

FILTERS: set[str] = {FILTER_ALL, FILTER_OPEN, FILTER_DONE}

VIEW_DATE = "d"
VIEW_INBOX = "i"
VIEW_RANGE = "r"

VIEW_KINDS: set[str] = {VIEW_DATE, VIEW_INBOX, VIEW_RANGE}

CAL_ACTIONS: set[str] = {"pick", "prev", "next", "noop"}
CAL_MODES: set[str] = {"mv", "view"}


@dataclass(frozen=True)
class ViewContext:
    kind: str
    date: date | None
    days: int
    offset: int
    flt: str


@dataclass(frozen=True)
class TaskEntry:
    task: Task
    due: date | None


@dataclass(frozen=True)
class TaskCallback:
    action: str
    task_id: int
    view: ViewContext


@dataclass(frozen=True)
class TodayPageCallback:
    view: ViewContext


@dataclass(frozen=True)
class UiCallback:
    action: str
    view: ViewContext


@dataclass(frozen=True)
class CalendarCallback:
    action: str
    mode: str
    task_id: int
    view: ViewContext
    year: int
    month: int
    day: int


def _encode_view_fields(view: ViewContext) -> list[str]:
    date_part = view.date.isoformat() if view.date else "0"
    return [view.kind, date_part, str(view.days), str(view.offset), view.flt]


def _decode_view_fields(parts: list[str]) -> ViewContext | None:
    if len(parts) != 5:
        return None
    kind, date_raw, days_raw, offset_raw, flt = parts
    if kind not in VIEW_KINDS:
        return None
    if not days_raw.isdigit() or not offset_raw.isdigit():
        return None
    if flt not in FILTERS:
        return None
    days = int(days_raw)
    offset = int(offset_raw)
    due: date | None = None
    if kind != VIEW_INBOX:
        try:
            due = date.fromisoformat(date_raw)
        except ValueError:
            return None
    return ViewContext(kind=kind, date=due, days=days, offset=offset, flt=flt)


def encode_task_callback(*, action: str, task_id: int, view: ViewContext) -> str:
    return ":".join([TASK_CB_PREFIX, action, str(task_id)] + _encode_view_fields(view))


def decode_task_callback(data: str) -> TaskCallback | None:
    parts = data.split(":")
    if len(parts) == 5:
        prefix, action, task_id_raw, due_raw, offset_raw = parts
        flt = FILTER_ALL
        view = _decode_view_fields([VIEW_DATE, due_raw, "0", offset_raw, flt])
    elif len(parts) == 6:
        prefix, action, task_id_raw, due_raw, offset_raw, flt = parts
        view = _decode_view_fields([VIEW_DATE, due_raw, "0", offset_raw, flt])
    elif len(parts) == 8:
        prefix, action, task_id_raw, kind, date_raw, days_raw, offset_raw, flt = parts
        view = _decode_view_fields([kind, date_raw, days_raw, offset_raw, flt])
    else:
        return None
    if prefix != TASK_CB_PREFIX:
        return None
    if action not in {
        "done",
        "undo",
        "del",
        "copy",
        "move_today",
        "move_tomorrow",
        "move_inbox",
        "move_pick",
        "menu",
        "back",
        "remind_menu",
        "remind_0900",
        "remind_1200",
        "remind_1800",
        "remind_clear",
    }:
        return None
    if not task_id_raw.isdigit():
        return None
    if view is None:
        return None
    return TaskCallback(action=action, task_id=int(task_id_raw), view=view)


def encode_today_page_callback(*, view: ViewContext) -> str:
    return ":".join([TODAY_CB_PREFIX, "page"] + _encode_view_fields(view))


def decode_today_page_callback(data: str) -> TodayPageCallback | None:
    parts = data.split(":")
    if len(parts) == 4:
        prefix, kind, due_raw, offset_raw = parts
        flt = FILTER_ALL
        view = _decode_view_fields([VIEW_DATE, due_raw, "0", offset_raw, flt])
    elif len(parts) == 5:
        prefix, kind, due_raw, offset_raw, flt = parts
        view = _decode_view_fields([VIEW_DATE, due_raw, "0", offset_raw, flt])
    elif len(parts) == 7:
        prefix, kind, view_kind, date_raw, days_raw, offset_raw, flt = parts
        view = _decode_view_fields([view_kind, date_raw, days_raw, offset_raw, flt])
    else:
        return None
    if prefix != TODAY_CB_PREFIX or kind != "page":
        return None
    if view is None:
        return None
    return TodayPageCallback(view=view)


def encode_ui_callback(*, action: str, view: ViewContext) -> str:
    return ":".join([UI_CB_PREFIX, action] + _encode_view_fields(view))


def decode_ui_callback(data: str) -> UiCallback | None:
    parts = data.split(":")
    if len(parts) == 5:
        prefix, action, due_raw, offset_raw, flt = parts
        view = _decode_view_fields([VIEW_DATE, due_raw, "0", offset_raw, flt])
    elif len(parts) == 7:
        prefix, action, kind, date_raw, days_raw, offset_raw, flt = parts
        view = _decode_view_fields([kind, date_raw, days_raw, offset_raw, flt])
    else:
        return None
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
        "pick_date",
    }:
        return None
    if view is None:
        return None
    return UiCallback(action=action, view=view)


def encode_calendar_callback(
    *,
    action: str,
    mode: str,
    task_id: int,
    view: ViewContext,
    year: int,
    month: int,
    day: int,
) -> str:
    return ":".join(
        [
            CAL_CB_PREFIX,
            action,
            mode,
            str(task_id),
            view.kind,
            view.date.isoformat() if view.date else "0",
            str(view.days),
            str(year),
            str(month),
            str(day),
            str(view.offset),
            view.flt,
        ]
    )


def decode_calendar_callback(data: str) -> CalendarCallback | None:
    parts = data.split(":")
    if len(parts) != 12:
        return None
    (
        prefix,
        action,
        mode,
        task_id_raw,
        kind,
        date_raw,
        days_raw,
        year_raw,
        month_raw,
        day_raw,
        offset_raw,
        flt,
    ) = parts
    if prefix != CAL_CB_PREFIX:
        return None
    if action not in CAL_ACTIONS:
        return None
    if mode not in CAL_MODES:
        return None
    if not task_id_raw.isdigit():
        return None
    if not (
        days_raw.isdigit() and year_raw.isdigit() and month_raw.isdigit() and day_raw.isdigit()
    ):
        return None
    view = _decode_view_fields([kind, date_raw, days_raw, offset_raw, flt])
    if view is None:
        return None
    year = int(year_raw)
    month = int(month_raw)
    day = int(day_raw)
    return CalendarCallback(
        action=action,
        mode=mode,
        task_id=int(task_id_raw),
        view=view,
        year=year,
        month=month,
        day=day,
    )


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


def paginate_tasks(
    *, tasks: list[TaskEntry], offset: int
) -> tuple[list[TaskEntry], int | None, int | None]:
    if not tasks:
        return [], None, None
    offset = max(0, min(offset, max(0, len(tasks) - 1)))
    page = tasks[offset : offset + TODAY_PAGE_SIZE]
    prev_offset = offset - TODAY_PAGE_SIZE if offset - TODAY_PAGE_SIZE >= 0 else None
    next_offset = offset + TODAY_PAGE_SIZE if offset + TODAY_PAGE_SIZE < len(tasks) else None
    return page, prev_offset, next_offset


def today_inline_keyboard(*, tasks: list[TaskEntry], view: ViewContext) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    page, prev_offset, next_offset = paginate_tasks(tasks=tasks, offset=view.offset)

    rows.append(
        [
            InlineKeyboardButton(
                text="All",
                callback_data=encode_ui_callback(
                    action="filter_all",
                    view=ViewContext(
                        kind=view.kind,
                        date=view.date,
                        days=view.days,
                        offset=0,
                        flt=FILTER_ALL,
                    ),
                ),
            ),
            InlineKeyboardButton(
                text="Open",
                callback_data=encode_ui_callback(
                    action="filter_open",
                    view=ViewContext(
                        kind=view.kind,
                        date=view.date,
                        days=view.days,
                        offset=0,
                        flt=FILTER_OPEN,
                    ),
                ),
            ),
            InlineKeyboardButton(
                text="Done",
                callback_data=encode_ui_callback(
                    action="filter_done",
                    view=ViewContext(
                        kind=view.kind,
                        date=view.date,
                        days=view.days,
                        offset=0,
                        flt=FILTER_DONE,
                    ),
                ),
            ),
        ]
    )

    for entry in page:
        task = entry.task
        status_action = "undo" if task.done else "done"
        status_label = "↩️" if task.done else "✅"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{status_label} {task.id}",
                    callback_data=encode_task_callback(
                        action=status_action,
                        task_id=task.id,
                        view=view,
                    ),
                ),
                InlineKeyboardButton(
                    text="⏰",
                    callback_data=encode_task_callback(
                        action="remind_menu",
                        task_id=task.id,
                        view=view,
                    ),
                ),
                InlineKeyboardButton(
                    text="⋯",
                    callback_data=encode_task_callback(
                        action="menu",
                        task_id=task.id,
                        view=view,
                    ),
                ),
            ]
        )

    nav_row: list[InlineKeyboardButton] = []
    if prev_offset is not None:
        nav_row.append(
            InlineKeyboardButton(
                text="Prev",
                callback_data=encode_today_page_callback(
                    view=ViewContext(
                        kind=view.kind,
                        date=view.date,
                        days=view.days,
                        offset=prev_offset,
                        flt=view.flt,
                    )
                ),
            )
        )
    if next_offset is not None:
        nav_row.append(
            InlineKeyboardButton(
                text="More",
                callback_data=encode_today_page_callback(
                    view=ViewContext(
                        kind=view.kind,
                        date=view.date,
                        days=view.days,
                        offset=next_offset,
                        flt=view.flt,
                    )
                ),
            )
        )
    if nav_row:
        rows.append(nav_row)

    rows.append(
        [
            InlineKeyboardButton(
                text="➕ Task",
                callback_data=encode_ui_callback(action="add_task", view=view),
            ),
            InlineKeyboardButton(
                text="📝 Note",
                callback_data=encode_ui_callback(action="add_note", view=view),
            ),
            InlineKeyboardButton(
                text="🔄 Refresh",
                callback_data=encode_ui_callback(action="refresh", view=view),
            ),
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(
                text="📊 Stats",
                callback_data=encode_ui_callback(action="stats", view=view),
            ),
            InlineKeyboardButton(
                text="📆 Date",
                callback_data=encode_ui_callback(action="pick_date", view=view),
            ),
        ]
    )

    return InlineKeyboardMarkup(inline_keyboard=rows)


def task_menu_keyboard(*, task_id: int, view: ViewContext) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="📅 Today",
                callback_data=encode_task_callback(
                    action="move_today",
                    task_id=task_id,
                    view=view,
                ),
            ),
            InlineKeyboardButton(
                text="📅 Tomorrow",
                callback_data=encode_task_callback(
                    action="move_tomorrow",
                    task_id=task_id,
                    view=view,
                ),
            ),
            InlineKeyboardButton(
                text="📥 Inbox",
                callback_data=encode_task_callback(
                    action="move_inbox",
                    task_id=task_id,
                    view=view,
                ),
            ),
        ],
        [
            InlineKeyboardButton(
                text="📆 Pick date",
                callback_data=encode_task_callback(
                    action="move_pick",
                    task_id=task_id,
                    view=view,
                ),
            )
        ],
        [
            InlineKeyboardButton(
                text="📋 Copy",
                callback_data=encode_task_callback(
                    action="copy",
                    task_id=task_id,
                    view=view,
                ),
            ),
            InlineKeyboardButton(
                text="🗑️ Delete",
                callback_data=encode_task_callback(
                    action="del",
                    task_id=task_id,
                    view=view,
                ),
            ),
        ],
        [
            InlineKeyboardButton(
                text="↩️ Back",
                callback_data=encode_task_callback(
                    action="back",
                    task_id=task_id,
                    view=view,
                ),
            )
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def remind_menu_keyboard(*, task_id: int, view: ViewContext) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="09:00",
                callback_data=encode_task_callback(
                    action="remind_0900",
                    task_id=task_id,
                    view=view,
                ),
            ),
            InlineKeyboardButton(
                text="12:00",
                callback_data=encode_task_callback(
                    action="remind_1200",
                    task_id=task_id,
                    view=view,
                ),
            ),
            InlineKeyboardButton(
                text="18:00",
                callback_data=encode_task_callback(
                    action="remind_1800",
                    task_id=task_id,
                    view=view,
                ),
            ),
        ],
        [
            InlineKeyboardButton(
                text="Clear",
                callback_data=encode_task_callback(
                    action="remind_clear",
                    task_id=task_id,
                    view=view,
                ),
            ),
            InlineKeyboardButton(
                text="↩️ Back",
                callback_data=encode_task_callback(
                    action="back",
                    task_id=task_id,
                    view=view,
                ),
            ),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def calendar_keyboard(
    *,
    mode: str,
    task_id: int,
    view: ViewContext,
    year: int,
    month: int,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    month_name = calendar.month_name[month]
    rows.append(
        [
            InlineKeyboardButton(
                text="◀️",
                callback_data=encode_calendar_callback(
                    action="prev",
                    mode=mode,
                    task_id=task_id,
                    view=view,
                    year=year,
                    month=month,
                    day=0,
                ),
            ),
            InlineKeyboardButton(
                text=f"{month_name} {year}",
                callback_data=encode_calendar_callback(
                    action="noop",
                    mode=mode,
                    task_id=task_id,
                    view=view,
                    year=year,
                    month=month,
                    day=0,
                ),
            ),
            InlineKeyboardButton(
                text="▶️",
                callback_data=encode_calendar_callback(
                    action="next",
                    mode=mode,
                    task_id=task_id,
                    view=view,
                    year=year,
                    month=month,
                    day=0,
                ),
            ),
        ]
    )

    rows.append(
        [
            InlineKeyboardButton(
                text=day,
                callback_data=encode_calendar_callback(
                    action="noop",
                    mode=mode,
                    task_id=task_id,
                    view=view,
                    year=year,
                    month=month,
                    day=0,
                ),
            )
            for day in ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
        ]
    )

    for week in calendar.monthcalendar(year, month):
        week_row: list[InlineKeyboardButton] = []
        for day in week:
            if day == 0:
                week_row.append(
                    InlineKeyboardButton(
                        text=".",
                        callback_data=encode_calendar_callback(
                            action="noop",
                            mode=mode,
                            task_id=task_id,
                            view=view,
                            year=year,
                            month=month,
                            day=0,
                        ),
                    )
                )
            else:
                week_row.append(
                    InlineKeyboardButton(
                        text=str(day),
                        callback_data=encode_calendar_callback(
                            action="pick",
                            mode=mode,
                            task_id=task_id,
                            view=view,
                            year=year,
                            month=month,
                            day=day,
                        ),
                    )
                )
        rows.append(week_row)

    rows.append(
        [
            InlineKeyboardButton(
                text="↩️ Back",
                callback_data=(
                    encode_task_callback(action="menu", task_id=task_id, view=view)
                    if mode == "mv"
                    else encode_ui_callback(action="refresh", view=view)
                ),
            )
        ]
    )

    return InlineKeyboardMarkup(inline_keyboard=rows)
