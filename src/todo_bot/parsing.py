from __future__ import annotations

import re
from datetime import date

ISO_DATE_SUFFIX_RE = re.compile(r"^(?P<text>.*?)(?:\s+@(?P<date>\d{4}-\d{2}-\d{2}))\s*$")
DOT_DATE_SUFFIX_RE = re.compile(
    r"^(?P<text>.*?)(?:\s+@(?P<day>\d{2})\.(?P<month>\d{2})(?:\.(?P<year>\d{4}))?)\s*$"
)

ISO_DATE_RE = re.compile(r"^(?P<date>\d{4}-\d{2}-\d{2})$")
DOT_DATE_RE = re.compile(r"^(?P<day>\d{2})\.(?P<month>\d{2})(?:\.(?P<year>\d{4}))?$")


def parse_date(text: str, *, default_year: int | None = None) -> date | None:
    stripped = text.strip()

    match_iso = ISO_DATE_RE.match(stripped)
    if match_iso:
        try:
            return date.fromisoformat(match_iso.group("date"))
        except ValueError:
            return None

    match_dot = DOT_DATE_RE.match(stripped)
    if not match_dot:
        return None

    day = int(match_dot.group("day"))
    month = int(match_dot.group("month"))
    year_raw = match_dot.group("year")
    year = (
        int(year_raw)
        if year_raw
        else (default_year if default_year is not None else date.today().year)
    )

    try:
        return date(year, month, day)
    except ValueError:
        return None


def split_date_suffix(text: str) -> tuple[str, date | None]:
    stripped = text.strip()

    match_iso = ISO_DATE_SUFFIX_RE.match(stripped)
    if match_iso:
        due = parse_date(match_iso.group("date"))
        return (match_iso.group("text").strip(), due) if due else (stripped, None)

    match_dot = DOT_DATE_SUFFIX_RE.match(stripped)
    if not match_dot:
        return stripped, None
    year_raw = match_dot.group("year")
    due = parse_date(
        f"{match_dot.group('day')}.{match_dot.group('month')}"
        + (f".{year_raw}" if year_raw else "")
    )
    return (match_dot.group("text").strip(), due) if due else (stripped, None)
