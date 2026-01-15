# Telegram TODO Bot (Python + uv)

Личный Telegram-бот для задач и быстрых заметок. Данные хранятся в Markdown в `./storage/` (на старте), позже можно вынести `STORAGE_ROOT` в общий репозиторий заметок.

## Требования

- Python 3.12+
- `uv`

## Быстрый старт

1) Создать окружение и поставить зависимости:

```bash
uv venv
uv sync
```

2) Запустить:

```bash
export BOT_TOKEN="..."
export OWNER_TELEGRAM_ID="123456789"
uv run todo-bot
```

По умолчанию данные пишутся в `./storage`. Можно переопределить:

```bash
export STORAGE_ROOT="./storage"
```

## UX

- Любое сообщение без команды → задача в inbox.
- Сообщение `!текст` → быстрая заметка.
- Можно задать дату у задачи: `текст @YYYY-MM-DD`.

