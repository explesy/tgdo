# Telegram TODO Bot (Python + uv)

Личный Telegram-бот для задач и быстрых заметок.

- Хранение: Markdown в `STORAGE_ROOT` (по умолчанию `./storage/`).
- Конфиг/секреты: через env и/или `.env` файл (по умолчанию `./.env`, можно указать `ENV_FILE`).

## Требования

- Python 3.12+
- `uv`

## Быстрый старт

1) Установить зависимости:

```bash
uv venv
uv sync
```

2) Создать `.env` (можно скопировать из `.env.example`) и заполнить:

```bash
cp .env.example .env
```

3) Запустить:

```bash
uv run todo-bot
```

## UX

- Любое сообщение без команды → задача в inbox.
- Сообщение `!текст` → быстрая заметка.
- Можно задать дату у задачи: `текст @YYYY-MM-DD`.

## Тесты

```bash
uv run python -m unittest discover -s tests
```

## Качество кода

```bash
uv run ruff check .
uv run ruff format .
uv run mypy src
```
