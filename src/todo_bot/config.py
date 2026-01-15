from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

from .dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    bot_token: str
    owner_telegram_id: int
    storage_root: Path


def load_config() -> Config:
    env_file = Path(os.environ.get("ENV_FILE", ".env")).expanduser()
    load_dotenv(env_file, override=False)

    bot_token = os.environ.get("BOT_TOKEN", "").strip()
    if not bot_token:
        raise RuntimeError("Missing env BOT_TOKEN")

    owner_raw = os.environ.get("OWNER_TELEGRAM_ID", "").strip()
    if not owner_raw:
        raise RuntimeError("Missing env OWNER_TELEGRAM_ID")

    try:
        owner_telegram_id = int(owner_raw)
    except ValueError as exc:
        raise RuntimeError("OWNER_TELEGRAM_ID must be an integer") from exc

    storage_root = Path(os.environ.get("STORAGE_ROOT", "./storage")).expanduser()

    return Config(
        bot_token=bot_token,
        owner_telegram_id=owner_telegram_id,
        storage_root=storage_root,
    )
