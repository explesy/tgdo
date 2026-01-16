from __future__ import annotations

from datetime import date, timedelta

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from .config import Config
from .parsing import parse_date, split_date_suffix, split_remind_token
from .storage import (
    NoteContext,
    PendingInput,
    RecurringRule,
    TaskLocation,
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
    find_note,
    find_task,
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
    set_pending_input,
    update_task_status,
)
from .ui import (
    FILTER_ALL,
    FILTER_DONE,
    FILTER_OPEN,
    MENU_INBOX,
    MENU_NEXT_7,
    MENU_NOTES_TODAY,
    MENU_REPEATS,
    MENU_TODAY,
    VIEW_DATE,
    VIEW_INBOX,
    VIEW_RANGE,
    TaskEntry,
    ViewContext,
    calendar_keyboard,
    decode_calendar_callback,
    decode_task_callback,
    decode_today_page_callback,
    decode_ui_callback,
    main_menu_keyboard,
    paginate_tasks,
    remind_menu_keyboard,
    task_menu_keyboard,
    today_inline_keyboard,
)

DOW_ALIASES: dict[str, int] = {
    "mon": 0,
    "tue": 1,
    "wed": 2,
    "thu": 3,
    "fri": 4,
    "sat": 5,
    "sun": 6,
}


def _is_owner(message: Message, config: Config) -> bool:
    return bool(message.from_user and message.from_user.id == config.owner_telegram_id)


def _fmt_task_line(task_id: int, done: bool, text: str) -> str:
    box = "x" if done else " "
    return f"- [{box}] ({task_id}) {text}"


def _fmt_task_entry(entry: TaskEntry, *, show_due: bool) -> str:
    line = _fmt_task_line(entry.task.id, entry.task.done, entry.task.text)
    if show_due and entry.due:
        return f"{line} @{entry.due.isoformat()}"
    return line


def _fmt_rule(rule: RecurringRule) -> str:
    if rule.kind == "daily":
        return f"- ({rule.id}) daily — {rule.text}"
    if rule.kind == "dow":
        dows = ",".join(str(d) for d in rule.dows)
        return f"- ({rule.id}) dow[{dows}] — {rule.text}"
    return f"- ({rule.id}) {rule.kind} — {rule.text}"


def _parse_dow_list(raw: str) -> list[int] | None:
    items = [part.strip().lower() for part in raw.split(",") if part.strip()]
    if not items:
        return None
    dows: list[int] = []
    for item in items:
        if item not in DOW_ALIASES:
            return None
        dows.append(DOW_ALIASES[item])
    return dows


def make_router(config: Config) -> Router:
    router = Router()

    def _parse_filter_flag(tokens: list[str]) -> str:
        for token in tokens:
            if token in {"--open", "open"}:
                return FILTER_OPEN
            if token in {"--done", "done"}:
                return FILTER_DONE
            if token in {"--all", "all"}:
                return FILTER_ALL
        return FILTER_ALL

    def _apply_filter(entries: list[TaskEntry], flt: str) -> list[TaskEntry]:
        if flt == FILTER_OPEN:
            return [e for e in entries if not e.task.done]
        if flt == FILTER_DONE:
            return [e for e in entries if e.task.done]
        return entries

    def _task_due_from_location(found: TaskLocation) -> date | None:
        if found.path.name == "inbox.md":
            return None
        try:
            return date.fromisoformat(found.path.stem)
        except ValueError:
            return None

    def _collect_entries(view: ViewContext) -> tuple[list[TaskEntry], list]:
        entries: list[TaskEntry] = []
        tasks_all: list = []
        if view.kind == VIEW_DATE:
            if view.date is None:
                return [], []
            if view.date == date.today():
                generate_recurring_tasks_for_date(config.storage_root, view.date)
            tasks = list_tasks_for_date(config.storage_root, view.date)
            entries = [TaskEntry(task=t, due=view.date) for t in tasks]
            tasks_all = tasks
        elif view.kind == VIEW_INBOX:
            tasks = list_inbox_tasks(config.storage_root)
            entries = [TaskEntry(task=t, due=None) for t in tasks]
            tasks_all = tasks
        elif view.kind == VIEW_RANGE:
            start = view.date or date.today()
            for offset in range(max(0, view.days)):
                day = date.fromordinal(start.toordinal() + offset)
                generate_recurring_tasks_for_date(config.storage_root, day)
            items = list_tasks_next_days(config.storage_root, start=start, days=view.days)
            for day, tasks in items:
                for task in tasks:
                    entries.append(TaskEntry(task=task, due=day))
                    tasks_all.append(task)
        return entries, tasks_all

    def _view_header(view: ViewContext, total: int, open_count: int, done_count: int) -> str:
        if view.kind == VIEW_DATE and view.date:
            title = "Today" if view.date == date.today() else view.date.isoformat()
            header = f"Tasks ({title}) — {total} total ({open_count} open, {done_count} done)"
        elif view.kind == VIEW_INBOX:
            header = f"Inbox — {total} total ({open_count} open, {done_count} done)"
        else:
            start = view.date or date.today()
            header = (
                f"Next {view.days} days (from {start.isoformat()}) — "
                f"{total} total ({open_count} open, {done_count} done)"
            )
        if view.flt != FILTER_ALL:
            header += f" — view: {view.flt}"
        return header

    def _render_tasks_view(view: ViewContext) -> tuple[str, InlineKeyboardMarkup, int, int, int]:
        entries_all, tasks_all = _collect_entries(view)
        open_count = sum(1 for t in tasks_all if not t.done)
        done_count = sum(1 for t in tasks_all if t.done)
        filtered = _apply_filter(entries_all, view.flt)
        page, _, _ = paginate_tasks(tasks=filtered, offset=view.offset)
        if view.kind == VIEW_RANGE:
            body = "\n".join(_fmt_task_entry(e, show_due=True) for e in page) if page else "(empty)"
        else:
            body = (
                "\n".join(_fmt_task_entry(e, show_due=False) for e in page) if page else "(empty)"
            )
        header = _view_header(view, len(tasks_all), open_count, done_count)
        markup = today_inline_keyboard(tasks=filtered, view=view)
        return f"{header}\n{body}", markup, len(tasks_all), open_count, done_count

    async def show_tasks_view(message: Message, view: ViewContext) -> None:
        text, markup, _, _, _ = _render_tasks_view(view)
        await message.answer(text, reply_markup=markup)

    async def edit_tasks_view(message: Message, view: ViewContext) -> None:
        text, markup, _, _, _ = _render_tasks_view(view)
        try:
            await message.edit_text(text, reply_markup=markup)
        except TelegramBadRequest as exc:
            if "message is not modified" not in str(exc):
                raise

    @router.message(Command("start"))
    async def start(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        await message.answer(
            "TODO bot is ready.\n"
            "Send a message to add a task to inbox.\n"
            "Use `!text` for a quick note.\n"
            "Use `/help` for commands.",
            reply_markup=main_menu_keyboard(),
        )

    @router.message(Command("menu"))
    async def menu(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        await message.answer("Menu:", reply_markup=main_menu_keyboard())

    @router.message(Command("cancel"))
    async def cancel(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        if not message.from_user:
            await message.answer("OK")
            return
        clear_pending_input(config.storage_root, user_id=message.from_user.id)
        await message.answer("Canceled.")

    @router.message(Command("help"))
    async def help_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        await message.answer(
            "/today — tasks for today\n"
            "/today --open|--done — filtered view\n"
            "/tomorrow <text> — add task for tomorrow\n"
            "/add <text> — add task to inbox\n"
            "/task <text> @YYYY-MM-DD|DD.MM[.YYYY] [remind:HH:MM] — add dated task\n"
            "/on YYYY-MM-DD|DD.MM[.YYYY] [--open|--done] — tasks for date\n"
            "/next [n] [--open|--done] — tasks for next n days\n"
            "/inbox [--open|--done] — tasks without date\n"
            "/done <id> — mark done\n"
            "/undo <id> — mark open\n"
            "/move <id> YYYY-MM-DD|DD.MM[.YYYY] — move task\n"
            "/del <id> — delete task\n"
            "/archive [today|week|month|YYYY-MM-DD|DD.MM[.YYYY]] — completed tasks\n"
            "/cleanup [days] — delete old completed tasks (default: 30)\n"
            "/reminders — list active reminders\n"
            "/remind_del <task_id> — delete reminder\n"
            "/repeat daily <text> — add daily recurring task\n"
            "/repeat dow mon,wed,fri <text> — add weekly recurring task\n"
            "/repeats — list recurring rules\n"
            "/repeat_del <id> — delete recurring rule\n"
            "/note <text> — quick note\n"
            "/notes [n] — last quick notes today\n"
            "/note_edit <id> <text> — edit note\n"
            "/note_del <id> — delete note\n"
            "/note_show <id> — show note\n"
            "/note_context <id> — show note context\n"
            "/menu — show menu buttons\n"
            "/cancel — cancel pending input\n"
            "\n"
            "Plain message → add task to inbox (supports `@YYYY-MM-DD` or `@DD.MM[.YYYY]`).\n"
            "`!text` → quick note."
        )

    @router.message(Command("today"))
    async def today(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        due = date.today()
        tokens = (message.text or "").split()
        flt = _parse_filter_flag(tokens[1:])
        view = ViewContext(kind=VIEW_DATE, date=due, days=0, offset=0, flt=flt)
        await show_tasks_view(message, view)

    @router.message(Command("tomorrow"))
    async def tomorrow_add(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) < 2 or not parts[1].strip():
            await message.answer("Usage: /tomorrow <text>")
            return
        due = date.fromordinal(date.today().toordinal() + 1)
        task = add_task(config.storage_root, parts[1].strip(), due=due)
        await message.answer(f"Added ({due.isoformat()}): {task.id}")

    @router.message(Command("add"))
    async def add_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) < 2 or not parts[1].strip():
            await message.answer("Usage: /add <text>")
            return
        task = add_task(config.storage_root, parts[1].strip(), due=None)
        await message.answer(f"Added (inbox): {task.id}")

    @router.message(Command("task"))
    async def task_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) < 2 or not parts[1].strip():
            await message.answer("Usage: /task <text> @YYYY-MM-DD|DD.MM[.YYYY] [remind:HH:MM]")
            return
        raw = parts[1].strip()
        cleaned, remind_time, invalid_remind = split_remind_token(raw)
        if invalid_remind:
            await message.answer("Invalid reminder time. Use remind:HH:MM (24h).")
            return
        cleaned, due = split_date_suffix(cleaned)
        if due is None or not cleaned:
            await message.answer("Usage: /task <text> @YYYY-MM-DD|DD.MM[.YYYY] [remind:HH:MM]")
            return
        task = add_task(config.storage_root, cleaned, due=due)
        if remind_time:
            add_reminder(
                config.storage_root,
                task.id,
                due=due,
                time_str=remind_time,
                chat_id=message.chat.id,
            )
            await message.answer(f"Added ({due.isoformat()}): {task.id} with reminder.")
            return
        await message.answer(f"Added ({due.isoformat()}): {task.id}")

    @router.message(Command("on"))
    async def on_date(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        tokens = (message.text or "").split()
        if len(tokens) < 2:
            await message.answer("Usage: /on YYYY-MM-DD|DD.MM[.YYYY] [--open|--done]")
            return
        due = parse_date(tokens[1])
        if not due:
            await message.answer("Invalid date. Use YYYY-MM-DD or DD.MM[.YYYY].")
            return
        flt = _parse_filter_flag(tokens[2:])
        view = ViewContext(kind=VIEW_DATE, date=due, days=0, offset=0, flt=flt)
        await show_tasks_view(message, view)

    @router.message(Command("next"))
    async def next_days(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        tokens = (message.text or "").split()
        days = 7
        if len(tokens) >= 2 and tokens[1].isdigit():
            days = max(1, min(31, int(tokens[1])))
            flt = _parse_filter_flag(tokens[2:])
        else:
            flt = _parse_filter_flag(tokens[1:])
        view = ViewContext(kind=VIEW_RANGE, date=date.today(), days=days, offset=0, flt=flt)
        await show_tasks_view(message, view)

    @router.message(Command("repeat"))
    async def repeat(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=2)
        if len(parts) < 3:
            await message.answer("Usage: /repeat daily <text> OR /repeat dow mon,wed,fri <text>")
            return
        kind = parts[1].strip().lower()
        rest = parts[2].strip()
        if kind == "daily":
            rule = add_recurring_daily(config.storage_root, rest)
            await message.answer(f"Repeat rule added: {rule.id}")
            return
        if kind == "dow":
            dow_parts = rest.split(maxsplit=1)
            if len(dow_parts) < 2:
                await message.answer("Usage: /repeat dow mon,wed,fri <text>")
                return
            dows = _parse_dow_list(dow_parts[0])
            if dows is None:
                await message.answer("Invalid days list. Use: mon,tue,wed,thu,fri,sat,sun")
                return
            rule = add_recurring_dow(config.storage_root, dow_parts[1].strip(), dows)
            await message.answer(f"Repeat rule added: {rule.id}")
            return
        await message.answer("Unknown repeat kind. Use: daily or dow")

    @router.message(Command("repeats"))
    async def repeats(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        rules = list_recurring_rules(config.storage_root)
        if not rules:
            await message.answer("No recurring rules.")
            return
        await message.answer("Recurring rules:\n" + "\n".join(_fmt_rule(r) for r in rules))

    @router.message(Command("repeat_del"))
    async def repeat_del(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) < 2 or not parts[1].isdigit():
            await message.answer("Usage: /repeat_del <id>")
            return
        ok = delete_recurring_rule(config.storage_root, int(parts[1]))
        await message.answer("Deleted." if ok else "Rule not found.")

    @router.message(Command("inbox"))
    async def inbox(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        tokens = (message.text or "").split()
        flt = _parse_filter_flag(tokens[1:])
        view = ViewContext(kind=VIEW_INBOX, date=None, days=0, offset=0, flt=flt)
        await show_tasks_view(message, view)

    @router.message(Command("done"))
    async def done(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) < 2 or not parts[1].isdigit():
            await message.answer("Usage: /done <id>")
            return
        updated = update_task_status(config.storage_root, int(parts[1]), done=True)
        if not updated:
            await message.answer("Task not found.")
            return
        await message.answer(f"Done: {updated.task.id}")

    @router.message(Command("undo"))
    async def undo(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) < 2 or not parts[1].isdigit():
            await message.answer("Usage: /undo <id>")
            return
        updated = update_task_status(config.storage_root, int(parts[1]), done=False)
        if not updated:
            await message.answer("Task not found.")
            return
        await message.answer(f"Undone: {updated.task.id}")

    @router.message(Command("del"))
    async def delete(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) < 2 or not parts[1].isdigit():
            await message.answer("Usage: /del <id>")
            return
        ok = delete_task(config.storage_root, int(parts[1]))
        await message.answer("Deleted." if ok else "Task not found.")

    @router.message(Command("move"))
    async def move(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=2)
        if len(parts) < 3 or not parts[1].isdigit():
            await message.answer("Usage: /move <id> YYYY-MM-DD")
            return
        new_due = parse_date(parts[2])
        if not new_due:
            await message.answer("Invalid date. Use YYYY-MM-DD or DD.MM[.YYYY].")
            return
        ok = move_task(config.storage_root, int(parts[1]), new_due=new_due)
        await message.answer("Moved." if ok else "Task not found.")

    @router.message(Command("archive"))
    async def archive_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        period = parts[1].strip() if len(parts) > 1 else "week"

        end_date = date.today()
        if period == "today":
            start_date = date.today()
        elif period == "week":
            start_date = date.today() - timedelta(days=7)
        elif period == "month":
            start_date = date.today() - timedelta(days=30)
        else:
            # Пробуем распарсить как дату
            parsed = parse_date(period)
            if parsed:
                start_date = parsed
                end_date = parsed
            else:
                await message.answer("Invalid period. Use: today, week, month, or YYYY-MM-DD")
                return

        items = list_done_tasks_range(config.storage_root, start=start_date, end=end_date)
        if not items:
            await message.answer(f"No completed tasks in archive ({period}).")
            return

        lines: list[str] = [f"Archive ({period}):"]
        for day, tasks in items:
            lines.append(f"\n{day.isoformat()}:")
            lines.extend(_fmt_task_line(t.id, t.done, t.text) for t in tasks)

        await message.answer("\n".join(lines))

    @router.message(Command("cleanup"))
    async def cleanup_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        days = 30
        if len(parts) > 1 and parts[1].isdigit():
            days = max(1, int(parts[1]))

        deleted_count = cleanup_done_tasks(config.storage_root, older_than_days=days)
        await message.answer(f"Cleaned up {deleted_count} completed tasks older than {days} days.")

    @router.message(Command("reminders"))
    async def reminders_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        reminders = list_reminders(config.storage_root)
        if not reminders:
            await message.answer("No active reminders.")
            return
        lines: list[str] = ["Reminders:"]
        for reminder in reminders:
            found = find_task(config.storage_root, reminder.task_id)
            text = found.task.text if found else "Task not found"
            due_str = reminder.due.isoformat()
            lines.append(f"- {due_str} {reminder.time} ({reminder.task_id}) {text}")
        await message.answer("\n".join(lines))

    @router.message(Command("remind_del"))
    async def remind_del_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) < 2 or not parts[1].isdigit():
            await message.answer("Usage: /remind_del <task_id>")
            return
        ok = delete_reminder(config.storage_root, int(parts[1]))
        await message.answer("Deleted." if ok else "Reminder not found.")

    @router.message(Command("note"))
    async def note_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        text = (message.text or "").split(maxsplit=1)
        if len(text) < 2 or not text[1].strip():
            await message.answer("Usage: /note <text>")
            return

        # Сохраняем контекст, если есть reply
        context = None
        if message.reply_to_message:
            context = NoteContext(
                chat_id=message.reply_to_message.chat.id if message.reply_to_message.chat else None,
                message_id=message.reply_to_message.message_id,
            )

        note = add_quick_note(config.storage_root, text[1].strip(), context=context)
        await message.answer(f"Noted. (ID: {note.id})")

    @router.message(Command("notes"))
    async def notes_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        limit = 20
        if len(parts) == 2 and parts[1].isdigit():
            limit = max(1, min(200, int(parts[1])))
        items = list_quick_notes(config.storage_root, day=date.today(), limit=limit)
        if not items:
            await message.answer("No quick notes today.")
            return
        await message.answer("Notes (today):\n" + "\n".join(items))

    @router.message(Command("note_edit"))
    async def note_edit_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=2)
        if len(parts) < 3 or not parts[1].isdigit():
            await message.answer("Usage: /note_edit <id> <new_text>")
            return
        note_id = int(parts[1])
        new_text = parts[2].strip()
        updated = edit_note(config.storage_root, note_id, new_text)
        if not updated:
            await message.answer("Note not found.")
            return
        await message.answer(f"Note {note_id} updated.")

    @router.message(Command("note_del"))
    async def note_del_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) < 2 or not parts[1].isdigit():
            await message.answer("Usage: /note_del <id>")
            return
        note_id = int(parts[1])
        ok = delete_note(config.storage_root, note_id)
        await message.answer("Deleted." if ok else "Note not found.")

    @router.message(Command("note_show"))
    async def note_show_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) < 2 or not parts[1].isdigit():
            await message.answer("Usage: /note_show <id>")
            return
        note_id = int(parts[1])
        found = find_note(config.storage_root, note_id)
        if not found:
            await message.answer("Note not found.")
            return
        time_str = found.note.created_at.strftime("%H:%M")
        await message.answer(f"Note {note_id} ({time_str}):\n{found.note.text}")

    @router.message(Command("note_context"))
    async def note_context_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) < 2 or not parts[1].isdigit():
            await message.answer("Usage: /note_context <id>")
            return
        note_id = int(parts[1])
        context = get_note_context(config.storage_root, note_id)
        if not context:
            await message.answer(f"Note {note_id} has no context.")
            return
        parts_list: list[str] = [f"Note {note_id} context:"]
        if context.chat_id:
            parts_list.append(f"Chat ID: {context.chat_id}")
        if context.message_id:
            parts_list.append(f"Message ID: {context.message_id}")
            # Формируем ссылку на сообщение
            if context.chat_id:
                parts_list.append(
                    f"Link: https://t.me/c/{str(context.chat_id)[4:]}/{context.message_id}"
                )
        await message.answer("\n".join(parts_list))

    @router.message()
    async def fallback_text(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        text = (message.text or "").strip()
        if not text:
            await message.answer("Send text.")
            return
        if message.from_user:
            pending = get_pending_input(config.storage_root, user_id=message.from_user.id)
            if pending:
                clear_pending_input(config.storage_root, user_id=message.from_user.id)
                if pending.kind == "add_task":
                    cleaned, due_override = split_date_suffix(text)
                    due = due_override if due_override is not None else pending.due
                    task = add_task(config.storage_root, cleaned, due=due)
                    where = due.isoformat() if due else "inbox"
                    await message.answer(f"Added ({where}): {task.id}")
                    return
                if pending.kind == "add_note":
                    context = None
                    if message.reply_to_message:
                        context = NoteContext(
                            chat_id=message.reply_to_message.chat.id
                            if message.reply_to_message.chat
                            else None,
                            message_id=message.reply_to_message.message_id,
                        )
                    note = add_quick_note(config.storage_root, text, context=context)
                    await message.answer(f"Noted. (ID: {note.id})")
                    return
        if text == MENU_TODAY:
            await today(message)
            return
        if text == MENU_INBOX:
            await inbox(message)
            return
        if text == MENU_NEXT_7:
            view = ViewContext(kind=VIEW_RANGE, date=date.today(), days=7, offset=0, flt=FILTER_ALL)
            await show_tasks_view(message, view)
            return
        if text == MENU_NOTES_TODAY:
            await notes_cmd(message)
            return
        if text == MENU_REPEATS:
            await repeats(message)
            return
        if text.startswith("!"):
            # Сохраняем контекст, если есть reply
            context = None
            if message.reply_to_message:
                context = NoteContext(
                    chat_id=message.reply_to_message.chat.id
                    if message.reply_to_message.chat
                    else None,
                    message_id=message.reply_to_message.message_id,
                )
            note = add_quick_note(config.storage_root, text[1:].strip() or "…", context=context)
            await message.answer(f"Noted. (ID: {note.id})")
            return
        cleaned, due_from_suffix = split_date_suffix(text)
        task = add_task(config.storage_root, cleaned, due=due_from_suffix)
        where = due_from_suffix.isoformat() if due_from_suffix else "inbox"
        await message.answer(f"Added ({where}): {task.id}")

    @router.callback_query(F.data.startswith("task:"))
    async def task_callback(query: CallbackQuery) -> None:
        if query.from_user.id != config.owner_telegram_id:
            await query.answer("Access denied.", show_alert=True)
            return
        data = query.data or ""
        parsed = decode_task_callback(data)
        if not parsed:
            await query.answer("Invalid action.", show_alert=True)
            return

        message = query.message
        view = parsed.view

        def _task_menu_text(found: TaskLocation, due: date | None) -> str:
            base = f"Task ({found.task.id}) — {found.task.text}"
            if due:
                return f"{base}\nDue: {due.isoformat()}"
            return base

        if parsed.action == "menu":
            found = find_task(config.storage_root, parsed.task_id)
            if not found:
                await query.answer("Task not found.", show_alert=True)
                return
            due = _task_due_from_location(found)
            if isinstance(message, Message):
                await message.edit_text(
                    _task_menu_text(found, due),
                    reply_markup=task_menu_keyboard(task_id=parsed.task_id, view=view),
                )
            await query.answer("OK")
            return

        if parsed.action == "remind_menu":
            found = find_task(config.storage_root, parsed.task_id)
            if not found:
                await query.answer("Task not found.", show_alert=True)
                return
            due = _task_due_from_location(found)
            if due is None:
                await query.answer("Task has no date. Move it to a date first.", show_alert=True)
                return
            if isinstance(message, Message):
                await message.edit_text(
                    f"Reminder for task ({found.task.id}): {found.task.text}\nDue: {due.isoformat()}",
                    reply_markup=remind_menu_keyboard(task_id=parsed.task_id, view=view),
                )
            await query.answer("OK")
            return

        if parsed.action == "back":
            if isinstance(message, Message):
                await edit_tasks_view(message, view)
            await query.answer("OK")
            return

        if parsed.action == "move_pick":
            found = find_task(config.storage_root, parsed.task_id)
            if not found:
                await query.answer("Task not found.", show_alert=True)
                return
            due = _task_due_from_location(found) or date.today()
            if isinstance(message, Message):
                await message.edit_text(
                    f"Pick date for task ({found.task.id}): {found.task.text}",
                    reply_markup=calendar_keyboard(
                        mode="mv",
                        task_id=parsed.task_id,
                        view=view,
                        year=due.year,
                        month=due.month,
                    ),
                )
            await query.answer("OK")
            return

        if parsed.action.startswith("remind_") or parsed.action == "remind_clear":
            found = find_task(config.storage_root, parsed.task_id)
            if not found:
                await query.answer("Task not found.", show_alert=True)
                return
            due = _task_due_from_location(found)
            if due is None:
                await query.answer("Task has no date. Move it to a date first.", show_alert=True)
                return
            if parsed.action == "remind_clear":
                delete_reminder(config.storage_root, parsed.task_id)
            else:
                time_map = {
                    "remind_0900": "09:00",
                    "remind_1200": "12:00",
                    "remind_1800": "18:00",
                }
                time_str = time_map.get(parsed.action)
                if time_str and isinstance(message, Message):
                    add_reminder(
                        config.storage_root,
                        parsed.task_id,
                        due=due,
                        time_str=time_str,
                        chat_id=message.chat.id,
                    )
            if isinstance(message, Message):
                await edit_tasks_view(message, view)
            await query.answer("OK")
            return

        ok = True
        if parsed.action in {"done", "undo"}:
            updated = update_task_status(
                config.storage_root,
                parsed.task_id,
                done=(parsed.action == "done"),
            )
            ok = updated is not None
        elif parsed.action == "del":
            ok = delete_task(config.storage_root, parsed.task_id)
        elif parsed.action == "copy":
            found = find_task(config.storage_root, parsed.task_id)
            if not found:
                ok = False
            else:
                due = _task_due_from_location(found)
                add_task(config.storage_root, found.task.text, due=due)
        elif parsed.action == "move_today":
            ok = move_task(config.storage_root, parsed.task_id, new_due=date.today())
        elif parsed.action == "move_tomorrow":
            ok = move_task(
                config.storage_root,
                parsed.task_id,
                new_due=date.fromordinal(date.today().toordinal() + 1),
            )
        elif parsed.action == "move_inbox":
            ok = move_task(config.storage_root, parsed.task_id, new_due=None)
        else:
            ok = False

        if not ok:
            await query.answer("Task not found.", show_alert=True)
            return

        if isinstance(message, Message):
            await edit_tasks_view(message, view)
        await query.answer("OK")

    @router.callback_query(F.data.startswith("today:"))
    async def today_page_callback(query: CallbackQuery) -> None:
        if query.from_user.id != config.owner_telegram_id:
            await query.answer("Access denied.", show_alert=True)
            return
        parsed = decode_today_page_callback(query.data or "")
        if not parsed:
            await query.answer("Invalid action.", show_alert=True)
            return
        message = query.message
        if isinstance(message, Message):
            await edit_tasks_view(message, parsed.view)
        await query.answer("OK")

    @router.callback_query(F.data.startswith("cal:"))
    async def calendar_callback(query: CallbackQuery) -> None:
        if query.from_user.id != config.owner_telegram_id:
            await query.answer("Access denied.", show_alert=True)
            return
        parsed = decode_calendar_callback(query.data or "")
        if not parsed:
            await query.answer("Invalid action.", show_alert=True)
            return
        message = query.message
        if parsed.action == "noop":
            await query.answer("OK")
            return
        if parsed.action in {"prev", "next"}:
            month = parsed.month - 1 if parsed.action == "prev" else parsed.month + 1
            year = parsed.year
            if month < 1:
                month = 12
                year -= 1
            if month > 12:
                month = 1
                year += 1
            if isinstance(message, Message):
                text = "Pick date" if parsed.mode == "view" else "Pick date to move task"
                await message.edit_text(
                    text,
                    reply_markup=calendar_keyboard(
                        mode=parsed.mode,
                        task_id=parsed.task_id,
                        view=parsed.view,
                        year=year,
                        month=month,
                    ),
                )
            await query.answer("OK")
            return
        if parsed.action == "pick":
            try:
                picked = date(parsed.year, parsed.month, parsed.day)
            except ValueError:
                await query.answer("Invalid date.", show_alert=True)
                return
            if parsed.mode == "view":
                new_view = ViewContext(
                    kind=VIEW_DATE, date=picked, days=0, offset=0, flt=parsed.view.flt
                )
                if isinstance(message, Message):
                    await edit_tasks_view(message, new_view)
                await query.answer("OK")
                return
            found = find_task(config.storage_root, parsed.task_id)
            if not found:
                await query.answer("Task not found.", show_alert=True)
                return
            ok = move_task(config.storage_root, parsed.task_id, new_due=picked)
            if not ok:
                await query.answer("Task not found.", show_alert=True)
                return
            if isinstance(message, Message):
                await edit_tasks_view(message, parsed.view)
            await query.answer("OK")
            return

    @router.callback_query(F.data.startswith("ui:"))
    async def ui_callback(query: CallbackQuery) -> None:
        if query.from_user.id != config.owner_telegram_id:
            await query.answer("Access denied.", show_alert=True)
            return
        parsed = decode_ui_callback(query.data or "")
        if not parsed:
            await query.answer("Invalid action.", show_alert=True)
            return
        message = query.message
        view = parsed.view

        if parsed.action == "stats":
            _, tasks_all = _collect_entries(view)
            open_count = sum(1 for t in tasks_all if not t.done)
            done_count = sum(1 for t in tasks_all if t.done)
            await query.answer(
                f"{len(tasks_all)} total ({open_count} open, {done_count} done)", show_alert=True
            )
            return

        if parsed.action == "add_task":
            due = view.date if view.kind == VIEW_DATE else None
            set_pending_input(
                config.storage_root,
                user_id=query.from_user.id,
                pending=PendingInput(kind="add_task", due=due),
            )
            await query.answer("Send task text (you can add @date).", show_alert=True)
            return

        if parsed.action == "add_note":
            set_pending_input(
                config.storage_root,
                user_id=query.from_user.id,
                pending=PendingInput(kind="add_note", due=view.date),
            )
            await query.answer("Send note text.", show_alert=True)
            return

        if parsed.action.startswith("filter_"):
            new_flt = view.flt
            if parsed.action == "filter_all":
                new_flt = FILTER_ALL
            elif parsed.action == "filter_open":
                new_flt = FILTER_OPEN
            elif parsed.action == "filter_done":
                new_flt = FILTER_DONE
            if isinstance(message, Message):
                await edit_tasks_view(
                    message,
                    ViewContext(
                        kind=view.kind,
                        date=view.date,
                        days=view.days,
                        offset=0,
                        flt=new_flt,
                    ),
                )
            await query.answer("OK")
            return

        if parsed.action == "refresh":
            if isinstance(message, Message):
                await edit_tasks_view(message, view)
            await query.answer("OK")
            return

        if parsed.action == "pick_date":
            if isinstance(message, Message):
                base = view.date or date.today()
                await message.edit_text(
                    "Pick date",
                    reply_markup=calendar_keyboard(
                        mode="view",
                        task_id=0,
                        view=view,
                        year=base.year,
                        month=base.month,
                    ),
                )
            await query.answer("OK")
            return

    return router
