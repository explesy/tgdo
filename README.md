# Telegram TODO Bot (Python + uv)

Личный Telegram-бот для задач и быстрых заметок.

- Хранение: Markdown в `STORAGE_ROOT` (по умолчанию `./storage/`).
- Конфиг/секреты: через env и/или `.env` файл (по умолчанию `./.env`, можно указать `ENV_FILE`).

## Быстрый старт

```bash
uv venv
uv sync
cp .env.example .env
uv run todo-bot
```

## Возможности

- Задачи: inbox, задачи на дату, ближайшие дни; `/add`, `/tomorrow`, `/today`, `/on`, `/next`, `/inbox`.
- Статусы: `/done`, `/undo`, `/move`, `/del`.
- Регулярные правила: `/repeat daily|dow`, `/repeats`, `/repeat_del`.
- Архив выполненных: `/archive`, очистка `/cleanup`.
- Напоминания: `/task ... remind:HH:MM`, `/reminders`, `/remind_del`.
- Заметки: `!text` или `/note`, список `/notes`, редактирование/удаление/контекст.
- UI: меню, inline‑кнопки, фильтры и пагинация для `/today` и `/on`.
- Приватный режим: доступ только для `OWNER_TELEGRAM_ID`.

Полный список команд: `docs/03_commands.md`. Общая справка: `docs/README.md`.

## Переменные окружения

- `BOT_TOKEN` — токен Telegram бота.
- `OWNER_TELEGRAM_ID` — ID владельца (whitelist).
- `STORAGE_ROOT` — путь к хранилищу (по умолчанию `./storage`).
- `ENV_FILE` — путь к `.env` (по умолчанию `./.env`).

## Тесты

```bash
uv run pytest
```

## Качество кода

```bash
uv run ruff format .
uv run ruff check .
uv run mypy src
uv run bandit -q -r src
```
