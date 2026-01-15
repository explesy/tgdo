# Code Quality

## Инструменты

- `ruff` — линт + формат
- `mypy` — статическая проверка типов
- `bandit` — security-линт
- `pytest` + `pytest-cov` — тесты и coverage

## Локальный запуск

```bash
uv run ruff format .
uv run ruff check .
uv run mypy src
uv run bandit -q -r src
uv run pytest
```

## Coverage

- Обычный запуск (с отчётом и порогом из `pyproject.toml`): `uv run pytest`
- Игнорировать порог (только посмотреть цифры): `uv run pytest --cov-fail-under=0`
- HTML отчёт: `uv run pytest --cov-report=html` (файл `htmlcov/index.html`)
- XML отчёт: `uv run pytest --cov-report=xml` (файл `coverage.xml`)
- Покрытие конкретного модуля: `uv run pytest --cov=todo_bot.storage --cov-report=term-missing`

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
