from __future__ import annotations

import re
from datetime import date

ISO_DATE_SUFFIX_RE = re.compile(r"^(?P<text>.*?)(?:\s+@(?P<date>\d{4}-\d{2}-\d{2}))\s*$")
DOT_DATE_SUFFIX_RE = re.compile(
    r"^(?P<text>.*?)(?:\s+@(?P<day>\d{2})\.(?P<month>\d{2})(?:\.(?P<year>\d{4}))?)\s*$"
)


def split_date_suffix(text: str) -> tuple[str, date | None]:
    stripped = text.strip()

    match_iso = ISO_DATE_SUFFIX_RE.match(stripped)
    if match_iso:
        raw_date = match_iso.group("date")
        try:
            due = date.fromisoformat(raw_date)
        except ValueError:
            return stripped, None
        return match_iso.group("text").strip(), due

    match_dot = DOT_DATE_SUFFIX_RE.match(stripped)
    if not match_dot:
        return stripped, None

    day = int(match_dot.group("day"))
    month = int(match_dot.group("month"))
    year_raw = match_dot.group("year")
    year = int(year_raw) if year_raw else date.today().year

    try:
        due = date(year, month, day)
    except ValueError:
        return stripped, None

    return match_dot.group("text").strip(), due
