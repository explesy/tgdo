from __future__ import annotations

from datetime import date
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from .config import Config
from .parsing import split_date_suffix
from .storage import (
    add_quick_note,
    add_task,
    delete_task,
    list_inbox_tasks,
    list_quick_notes,
    list_tasks_for_date,
    move_task,
    update_task_status,
)


def _is_owner(message: Message, config: Config) -> bool:
    return bool(message.from_user and message.from_user.id == config.owner_telegram_id)


def _fmt_task_line(task_id: int, done: bool, text: str) -> str:
    box = "x" if done else " "
    return f"- [{box}] ({task_id}) {text}"


def make_router(config: Config) -> Router:
    router = Router()

    @router.message(Command("start"))
    async def start(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        await message.answer(
            "TODO bot is ready.\n"
            "Send a message to add a task to inbox.\n"
            "Use `!text` for a quick note.\n"
            "Use `/help` for commands."
        )

    @router.message(Command("help"))
    async def help_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        await message.answer(
            "/today — tasks for today\n"
            "/on YYYY-MM-DD — tasks for date\n"
            "/inbox — tasks without date\n"
            "/done <id> — mark done\n"
            "/undo <id> — mark open\n"
            "/move <id> YYYY-MM-DD — move task\n"
            "/del <id> — delete task\n"
            "/note <text> — quick note\n"
            "/notes [n] — last quick notes today\n"
            "\n"
            "Plain message → add task to inbox (supports `@YYYY-MM-DD`).\n"
            "`!text` → quick note."
        )

    @router.message(Command("today"))
    async def today(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        due = date.today()
        tasks = list_tasks_for_date(config.storage_root, due)
        if not tasks:
            await message.answer("No tasks for today.")
            return
        body = "\n".join(_fmt_task_line(t.id, t.done, t.text) for t in tasks)
        await message.answer(f"Today ({due.isoformat()}):\n{body}")

    @router.message(Command("on"))
    async def on_date(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        parts = (message.text or "").split(maxsplit=2)
        if len(parts) < 2:
            await message.answer("Usage: /on YYYY-MM-DD")
            return
        try:
            due = date.fromisoformat(parts[1])
        except ValueError:
            await message.answer("Invalid date. Use YYYY-MM-DD.")
            return
        tasks = list_tasks_for_date(config.storage_root, due)
        if not tasks:
            await message.answer(f"No tasks for {due.isoformat()}.")
            return
        body = "\n".join(_fmt_task_line(t.id, t.done, t.text) for t in tasks)
        await message.answer(f"{due.isoformat()}:\n{body}")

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
        try:
            new_due = date.fromisoformat(parts[2])
        except ValueError:
            await message.answer("Invalid date. Use YYYY-MM-DD.")
            return
        ok = move_task(config.storage_root, int(parts[1]), new_due=new_due)
        await message.answer("Moved." if ok else "Task not found.")

    @router.message(Command("note"))
    async def note_cmd(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        text = (message.text or "").split(maxsplit=1)
        if len(text) < 2 or not text[1].strip():
            await message.answer("Usage: /note <text>")
            return
        add_quick_note(config.storage_root, text[1].strip())
        await message.answer("Noted.")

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

    @router.message()
    async def fallback_text(message: Message) -> None:
        if not _is_owner(message, config):
            await message.answer("Access denied.")
            return
        text = (message.text or "").strip()
        if not text:
            await message.answer("Send text.")
            return
        if text.startswith("!"):
            add_quick_note(config.storage_root, text[1:].strip() or "…")
            await message.answer("Noted.")
            return
        cleaned, due = split_date_suffix(text)
        task = add_task(config.storage_root, cleaned, due=due)
        where = due.isoformat() if due else "inbox"
        await message.answer(f"Added ({where}): {task.id}")

    return router

