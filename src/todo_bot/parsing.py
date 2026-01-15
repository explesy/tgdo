from __future__ import annotations

from datetime import date
import re


DATE_SUFFIX_RE = re.compile(r"^(?P<text>.*?)(?:\s+@(?P<date>\d{4}-\d{2}-\d{2}))\s*$")


def split_date_suffix(text: str) -> tuple[str, date | None]:
    match = DATE_SUFFIX_RE.match(text.strip())
    if not match:
        return text.strip(), None
    raw_date = match.group("date")
    try:
        due = date.fromisoformat(raw_date)
    except ValueError:
        return text.strip(), None
    return match.group("text").strip(), due

