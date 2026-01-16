from __future__ import annotations

import asyncio
from contextlib import suppress
from datetime import date, datetime
from pathlib import Path

from aiogram.exceptions import TelegramAPIError
from aiogram.methods.base import TelegramMethod

from todo_bot.config import Config
from todo_bot.reminders import reminder_loop, send_due_reminders
from todo_bot.storage import (
    add_reminder,
    add_task,
    list_reminders,
    read_lines,
    tasks_for_date_path,
    write_lines_atomic,
)


class FakeBot:
    def __init__(self) -> None:
        self.sent: list[tuple[int, str]] = []

    async def send_message(self, chat_id: int, text: str) -> None:
        self.sent.append((chat_id, text))


class FailingBot(FakeBot):
    async def send_message(self, chat_id: int, text: str) -> None:
        raise TelegramAPIError(DummyMethod(), "boom")


class DummyMethod(TelegramMethod[None]):
    __api_method__ = "dummy"
    __returning__ = type(None)


def _config(tmp_path: Path) -> Config:
    return Config(bot_token="token", owner_telegram_id=1, storage_root=tmp_path)


def test_send_due_reminders(tmp_path: Path) -> None:
    task = add_task(tmp_path, "hello", due=date(2026, 1, 15))
    add_reminder(
        tmp_path,
        task.id,
        due=date(2026, 1, 15),
        time_str="09:30",
        chat_id=123,
        created_at=datetime(2026, 1, 10, 8, 0),
    )
    assert list_reminders(tmp_path)

    bot = FakeBot()
    sent = asyncio_run(send_due_reminders(bot, _config(tmp_path), now=datetime(2026, 1, 15, 9, 31)))

    assert sent == 1
    assert bot.sent
    assert list_reminders(tmp_path) == []


def test_send_due_reminders_skips_done(tmp_path: Path) -> None:
    task = add_task(tmp_path, "hello", due=date(2026, 1, 15))
    add_reminder(
        tmp_path,
        task.id,
        due=date(2026, 1, 15),
        time_str="09:30",
        chat_id=123,
    )
    path = tasks_for_date_path(tmp_path, date(2026, 1, 15))
    lines = read_lines(path)
    lines[0] = lines[0].replace("- [ ]", "- [x]")
    write_lines_atomic(path, lines)

    bot = FakeBot()
    sent = asyncio_run(send_due_reminders(bot, _config(tmp_path), now=datetime(2026, 1, 15, 9, 31)))

    assert sent == 0
    assert bot.sent == []


def test_send_due_reminders_handles_error(tmp_path: Path) -> None:
    task = add_task(tmp_path, "hello", due=date(2026, 1, 15))
    add_reminder(
        tmp_path,
        task.id,
        due=date(2026, 1, 15),
        time_str="09:30",
        chat_id=123,
    )
    bot = FailingBot()
    sent = asyncio_run(send_due_reminders(bot, _config(tmp_path), now=datetime(2026, 1, 15, 9, 31)))
    assert sent == 0


def test_reminder_loop_starts_and_cancels(tmp_path: Path) -> None:
    async def runner() -> None:
        task = asyncio.create_task(
            reminder_loop(FakeBot(), _config(tmp_path), interval_seconds=0.01)
        )
        await asyncio.sleep(0.02)
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

    asyncio_run(runner())


def asyncio_run(coro):
    import asyncio

    return asyncio.run(coro)
