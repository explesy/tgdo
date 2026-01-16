from __future__ import annotations

import asyncio
from datetime import datetime

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from .config import Config
from .storage import find_task, pop_due_reminders


async def send_due_reminders(bot: Bot, config: Config, *, now: datetime) -> int:
    sent = 0
    due = pop_due_reminders(config.storage_root, now=now)
    for reminder in due:
        found = find_task(config.storage_root, reminder.task_id)
        if not found or found.task.done:
            continue
        due_str = reminder.due.isoformat()
        text = f"Reminder {due_str} {reminder.time}:\n- ({found.task.id}) {found.task.text}"
        try:
            await bot.send_message(reminder.chat_id, text)
        except TelegramAPIError:
            continue
        sent += 1
    return sent


async def reminder_loop(bot: Bot, config: Config, *, interval_seconds: int = 30) -> None:
    while True:
        await send_due_reminders(bot, config, now=datetime.now())
        await asyncio.sleep(interval_seconds)
