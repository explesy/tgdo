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
    decode_task_callback,
    decode_today_page_callback,
    decode_ui_callback,
    main_menu_keyboard,
    paginate_tasks,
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

    def _apply_filter(tasks: list, flt: str) -> list:
        if flt == FILTER_OPEN:
            return [t for t in tasks if not t.done]
        if flt == FILTER_DONE:
            return [t for t in tasks if t.done]
        return tasks

    def _render_tasks_view(*, due: date, flt: str, offset: int) -> tuple[str, InlineKeyboardMarkup]:
        tasks_all = list_tasks_for_date(config.storage_root, due)
        tasks_filtered = _apply_filter(tasks_all, flt)

        open_count = sum(1 for t in tasks_all if not t.done)
        done_count = sum(1 for t in tasks_all if t.done)
        header = f"Tasks ({due.isoformat()}) — {len(tasks_all)} total ({open_count} open, {done_count} done)"
        if flt != FILTER_ALL:
            header += f" — view: {flt}"

        page, _, _ = paginate_tasks(tasks=tasks_filtered, offset=offset)
        body = "\n".join(_fmt_task_line(t.id, t.done, t.text) for t in page) if page else "(empty)"

        markup = today_inline_keyboard(due=due, tasks=tasks_filtered, offset=offset, flt=flt)
        return f"{header}\n{body}", markup

    async def show_tasks_for_date(
        message: Message, due: date, *, flt: str = FILTER_ALL, offset: int = 0
    ) -> None:
        text, markup = _render_tasks_view(due=due, flt=flt, offset=offset)
        await message.answer(text, reply_markup=markup)

    async def edit_tasks_for_date(
        message: Message, due: date, *, flt: str = FILTER_ALL, offset: int = 0
    ) -> None:
        text, markup = _render_tasks_view(due=due, flt=flt, offset=offset)
        try:
            await message.edit_text(text, reply_markup=markup)
        except TelegramBadRequest as exc:
            if "message is not modified" not in str(exc):
                raise

    async def show_next_days(message: Message, days: int) -> None:
        start = date.today()
        for offset in range(days):
            day = date.fromordinal(start.toordinal() + offset)
            generate_recurring_tasks_for_date(config.storage_root, day)
        items = list_tasks_next_days(config.storage_root, start=start, days=days)
        lines: list[str] = [f"Next {days} days (from {start.isoformat()}):"]
        for day, tasks in items:
            if not tasks:
                continue
            lines.append(f"\n{day.isoformat()}:")
            lines.extend(_fmt_task_line(t.id, t.done, t.text) for t in tasks)
        if len(lines) == 1:
            await message.answer("No scheduled tasks in that range.")
            return
        await message.answer("\n".join(lines))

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
            "/next [n] — tasks for next n days\n"
            "/inbox — tasks without date\n"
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
        generate_recurring_tasks_for_date(config.storage_root, due)
        tokens = (message.text or "").split()
        flt = _parse_filter_flag(tokens[1:])
        await show_tasks_for_date(message, due, flt=flt, offset=0)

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
        await show_tasks_for_date(message, due, flt=flt, offset=0)

    @router.message(Command("next"))
    async def next_days(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=1)
        days = 7
        if len(parts) == 2 and parts[1].isdigit():
            days = max(1, min(31, int(parts[1])))
        await show_next_days(message, days)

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
        tasks = list_inbox_tasks(config.storage_root)
        if not tasks:
            await message.answer("Inbox is empty.")
            return
        body = "\n".join(_fmt_task_line(t.id, t.done, t.text) for t in tasks)
        await message.answer(f"Inbox:\n{body}")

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
                    if due_override is not None:
                        due = due_override
                    else:
                        due = pending.due
                    task = add_task(config.storage_root, cleaned, due=due)
                    await message.answer(f"Added ({due.isoformat()}): {task.id}")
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
            await show_next_days(message, 7)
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
                add_task(config.storage_root, found.task.text, due=parsed.due)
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
            await edit_tasks_for_date(message, parsed.due, flt=parsed.flt, offset=parsed.offset)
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
            await edit_tasks_for_date(message, parsed.due, flt=parsed.flt, offset=parsed.offset)
        await query.answer("OK")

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

        if parsed.action == "stats":
            tasks_all = list_tasks_for_date(config.storage_root, parsed.due)
            open_count = sum(1 for t in tasks_all if not t.done)
            done_count = sum(1 for t in tasks_all if t.done)
            await query.answer(
                f"{len(tasks_all)} total ({open_count} open, {done_count} done)", show_alert=True
            )
            return

        if parsed.action == "add_task":
            set_pending_input(
                config.storage_root,
                user_id=query.from_user.id,
                pending=PendingInput(kind="add_task", due=parsed.due),
            )
            await query.answer("Send task text (you can add @date).", show_alert=True)
            return

        if parsed.action == "add_note":
            set_pending_input(
                config.storage_root,
                user_id=query.from_user.id,
                pending=PendingInput(kind="add_note", due=parsed.due),
            )
            await query.answer("Send note text.", show_alert=True)
            return

        if parsed.action.startswith("filter_"):
            new_flt = parsed.flt
            if parsed.action == "filter_all":
                new_flt = FILTER_ALL
            elif parsed.action == "filter_open":
                new_flt = FILTER_OPEN
            elif parsed.action == "filter_done":
                new_flt = FILTER_DONE
            if isinstance(message, Message):
                await edit_tasks_for_date(message, parsed.due, flt=new_flt, offset=0)
            await query.answer("OK")
            return

        if parsed.action == "refresh":
            if isinstance(message, Message):
                await edit_tasks_for_date(message, parsed.due, flt=parsed.flt, offset=parsed.offset)
            await query.answer("OK")
            return

    return router
