# Agent instructions (repo-wide)

## Цель

Поддерживать и развивать минимальный Telegram TODO-бот на Python с хранением в Markdown (MVP уже реализован).

## Технические правила

- Менеджер пакетов: `uv` (не добавлять Poetry/pip-tools).
- Секреты не коммитить:
  - `.env` держим локально, в git он игнорируется
  - токены/ID читаем из env и/или `.env` (см. `ENV_FILE`)
- Хранилище по умолчанию локальное: `./storage` (настраивается `STORAGE_ROOT`).

## Стиль и качество

- Код: аккуратные именования, минимум зависимостей.
- Не добавлять большие фреймворки и БД в MVP.
- Если меняешь UX/команды — синхронизируй `docs/`, `docs/06_roadmap.md`, `docs/README.md`, `README.md`.

## Проверки

- Ruff: `uv run ruff check .`
- Format: `uv run ruff format .`
- Mypy: `uv run mypy src`
- Smoke: `uv run python -m py_compile $(find src -name '*.py')`
- Tests + coverage: `uv run pytest`
- Security: `uv run bandit -q -r src`
