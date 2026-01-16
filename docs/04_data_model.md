# Data Model (черновик)

Модель описывает логические сущности; физически данные хранятся в Markdown-файлах.

## Task

- `id` (int)
- `created_at`
- `updated_at`
- `text`
- `due_date` (date, nullable) — дата, на которую запланирована задача
- `status` (`open` | `done`)
- `done_at` (datetime, nullable)
- `owner_telegram_user_id`

## QuickNote

- `id` (int или derived)
- `created_at`
- `text`
- `source_chat_id` (optional)
- `source_message_id` (optional)
- `owner_telegram_user_id`

## RecurringRule

- `id` (int)
- `created_at`
- `text`
- `rule_type` (`daily` | `dow`)
- `dow_mask` (nullable) — если `dow`
- `owner_telegram_user_id`
- `active` (bool)

## Reminder

- `task_id`
- `due_date` (date)
- `time` (HH:MM)
- `chat_id`
- `created_at`

## RecurringInstance (опционально)

Можно не хранить отдельно, а создавать `Task` при генерации.
Если хранить:

- `id`
- `rule_id`
- `date` (date)
- `task_id`

## Индексы/ограничения

- `Task(owner_telegram_user_id, due_date, status)`
- уникальность генерации: (`rule_id`, `date`) в `RecurringInstance` (если есть)

## Хранение в Markdown (черновой формат)

Базовая идея: отдельные файлы по датам + общий inbox (внутри `STORAGE_ROOT`).

- `tasks/inbox.md`
- `tasks/2026-01-15.md`
- `notes/2026-01-15.md`

Внутри:

- задачи строками чек‑листа: `- [ ] (123) текст`
- выполненные: `- [x] (123) текст`
- заметки строками: `- 09:30 текст`
