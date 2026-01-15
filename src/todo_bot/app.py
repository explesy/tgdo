from __future__ import annotations

import asyncio
from aiogram import Bot, Dispatcher

from .config import load_config
from .handlers import make_router


async def _amain() -> None:
    config = load_config()
    bot = Bot(token=config.bot_token)
    dispatcher = Dispatcher()
    dispatcher.include_router(make_router(config))
    await dispatcher.start_polling(bot)


def main() -> None:
    asyncio.run(_amain())

