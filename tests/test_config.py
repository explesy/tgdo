from __future__ import annotations

import os

import pytest

from todo_bot.config import load_config


def test_load_config_from_env(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.setenv("BOT_TOKEN", "token")
    monkeypatch.setenv("OWNER_TELEGRAM_ID", "123")
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))
    monkeypatch.delenv("ENV_FILE", raising=False)

    config = load_config()
    assert config.bot_token == "token"
    assert config.owner_telegram_id == 123
    assert str(config.storage_root).endswith("storage")


def test_load_config_from_dotenv(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "BOT_TOKEN=from_file\nOWNER_TELEGRAM_ID=42\nSTORAGE_ROOT=./storage\n",
        encoding="utf-8",
    )

    monkeypatch.delenv("BOT_TOKEN", raising=False)
    monkeypatch.delenv("OWNER_TELEGRAM_ID", raising=False)
    monkeypatch.setenv("ENV_FILE", str(env_file))

    cwd = os.getcwd()
    os.chdir(tmp_path)
    try:
        config = load_config()
    finally:
        os.chdir(cwd)

    assert config.bot_token == "from_file"
    assert config.owner_telegram_id == 42
    assert config.storage_root.name == "storage"


def test_load_config_missing_token(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    monkeypatch.delenv("OWNER_TELEGRAM_ID", raising=False)
    monkeypatch.setenv("ENV_FILE", str(tmp_path / "missing.env"))

    cwd = os.getcwd()
    os.chdir(tmp_path)
    try:
        with pytest.raises(RuntimeError, match="Missing env BOT_TOKEN"):
            load_config()
    finally:
        os.chdir(cwd)
