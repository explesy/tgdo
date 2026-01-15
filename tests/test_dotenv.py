from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

from todo_bot.dotenv import load_dotenv


class TestDotenv(unittest.TestCase):
    def test_load_dotenv_sets_vars(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_path = Path(tmp) / ".env"
            env_path.write_text('A=1\nB="two"\n# comment\n', encoding="utf-8")

            os.environ.pop("A", None)
            os.environ.pop("B", None)

            loaded = load_dotenv(env_path)
            self.assertTrue(loaded)
            self.assertEqual(os.environ.get("A"), "1")
            self.assertEqual(os.environ.get("B"), "two")

    def test_load_dotenv_does_not_override_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_path = Path(tmp) / ".env"
            env_path.write_text("A=from_file\n", encoding="utf-8")

            os.environ["A"] = "from_env"
            load_dotenv(env_path, override=False)
            self.assertEqual(os.environ.get("A"), "from_env")
