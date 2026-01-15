from __future__ import annotations

import os
from pathlib import Path


def load_dotenv(path: Path, *, override: bool = False) -> bool:
    """Load KEY=VALUE lines from a .env file into `os.environ`.

    - Ignores empty lines and comments starting with '#'.
    - Strips surrounding quotes for simple "..." and '...'.
    - If `override` is False, keeps already-set env vars.
    """

    if not path.exists() or not path.is_file():
        return False

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue

        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]

        if not override and key in os.environ:
            continue

        os.environ[key] = value

    return True
