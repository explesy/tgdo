from __future__ import annotations

import re
from datetime import date, time

ISO_DATE_SUFFIX_RE = re.compile(r"^(?P<text>.*?)(?:\s+@(?P<date>\d{4}-\d{2}-\d{2}))\s*$")
DOT_DATE_SUFFIX_RE = re.compile(
    r"^(?P<text>.*?)(?:\s+@(?P<day>\d{2})\.(?P<month>\d{2})(?:\.(?P<year>\d{4}))?)\s*$"
)

ISO_DATE_RE = re.compile(r"^(?P<date>\d{4}-\d{2}-\d{2})$")
DOT_DATE_RE = re.compile(r"^(?P<day>\d{2})\.(?P<month>\d{2})(?:\.(?P<year>\d{4}))?$")
TIME_RE = re.compile(r"^(?P<hour>\d{2}):(?P<minute>\d{2})$")
REMIND_TOKEN_RE = re.compile(r"(?:^|\s)remind:(?P<time>\d{2}:\d{2})(?:\s|$)", re.IGNORECASE)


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


def parse_time(text: str) -> time | None:
    stripped = text.strip()
    match = TIME_RE.match(stripped)
    if not match:
        return None
    hour = int(match.group("hour"))
    minute = int(match.group("minute"))
    if hour < 0 or hour > 23 or minute < 0 or minute > 59:
        return None
    return time(hour=hour, minute=minute)


def split_remind_token(text: str) -> tuple[str, str | None, bool]:
    stripped = text.strip()
    match = REMIND_TOKEN_RE.search(stripped)
    if not match:
        return stripped, None, False
    time_raw = match.group("time")
    if parse_time(time_raw) is None:
        return stripped, None, True
    cleaned = (stripped[: match.start()] + " " + stripped[match.end() :]).strip()
    return cleaned, time_raw, False
