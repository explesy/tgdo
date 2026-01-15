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
