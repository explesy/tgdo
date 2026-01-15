# Code Quality

## Инструменты

- `ruff` — линт + формат
- `mypy` — статическая проверка типов
- `bandit` — security-линт

## Локальный запуск

```bash
uv run ruff format .
uv run ruff check .
uv run mypy src
uv run bandit -q -r src
uv run pytest
```

## Pre-commit

Настроен `.pre-commit-config.yaml`:

- на commit: форматирование и быстрые проверки
- на pre-push: `mypy`, `pytest`, `bandit`

Установка:

```bash
uv run pre-commit install
uv run pre-commit install --hook-type pre-push
```

## CI

GitHub Actions: `.github/workflows/ci.yml`.
