from __future__ import annotations

import asyncio
from contextlib import suppress

from aiogram import Bot, Dispatcher

from .config import load_config
from .handlers import make_router
from .reminders import reminder_loop


async def _amain() -> None:
    config = load_config()
    bot = Bot(token=config.bot_token)
    dispatcher = Dispatcher()
    dispatcher.include_router(make_router(config))
    reminder_task = asyncio.create_task(reminder_loop(bot, config))
    try:
        await dispatcher.start_polling(bot)
    finally:
        reminder_task.cancel()
        with suppress(asyncio.CancelledError):
            await reminder_task


def main() -> None:
    asyncio.run(_amain())
