from __future__ import annotations

import os
from pathlib import Path

from todo_bot.dotenv import load_dotenv


def test_load_dotenv_sets_vars(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text('A=1\nB="two"\n# comment\n', encoding="utf-8")

    os.environ.pop("A", None)
    os.environ.pop("B", None)

    loaded = load_dotenv(env_path)
    assert loaded is True
    assert os.environ.get("A") == "1"
    assert os.environ.get("B") == "two"


def test_load_dotenv_does_not_override_by_default(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text("A=from_file\n", encoding="utf-8")

    os.environ["A"] = "from_env"
    load_dotenv(env_path, override=False)
    assert os.environ.get("A") == "from_env"
