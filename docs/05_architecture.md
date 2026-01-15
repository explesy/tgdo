# Architecture (Python)

## Стек (факт)

- Python
- Telegram framework: `aiogram` (async)
- Запуск: long polling
- Хранилище: Markdown-файлы в `STORAGE_ROOT` (по умолчанию `./storage`)

## Модули (факт)

- `src/todo_bot/app.py` — точка входа, запуск polling
- `src/todo_bot/config.py` — env-конфиг (`BOT_TOKEN`, `OWNER_TELEGRAM_ID`, `STORAGE_ROOT`)
- `src/todo_bot/handlers.py` — команды/обработка сообщений
- `src/todo_bot/storage.py` — чтение/запись Markdown + `meta.json` для выдачи id
- `src/todo_bot/parsing.py` — разбор суффикса даты `@YYYY-MM-DD`

## Данные на диске

- `storage/meta.json` — счётчик `next_task_id`
- `storage/tasks/inbox.md` — задачи без даты
- `storage/tasks/YYYY-MM-DD.md` — задачи на дату
- `storage/notes/YYYY-MM-DD.md` — быстрые заметки за день

## Долги/риски

- Запись в файлы сейчас без явных блокировок; при параллельных апдейтах возможны гонки.
- Идемпотентность по `update_id` Telegram пока не реализована.
- Повторяющиеся задачи (recurring rules) пока не реализованы.
