from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import re

DAY_CODES = ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")
DAY_INDEX = {code: index for index, code in enumerate(DAY_CODES)}
RULE_RE = re.compile(
    r"^(?P<days>(?:Mo|Tu|We|Th|Fr|Sa|Su)(?:-(?:Mo|Tu|We|Th|Fr|Sa|Su))?"
    r"(?:,(?:Mo|Tu|We|Th|Fr|Sa|Su)(?:-(?:Mo|Tu|We|Th|Fr|Sa|Su))?)*)\s+"
    r"(?P<times>.+)$"
)
TIME_RE = re.compile(r"^(?P<start>\d{2}:\d{2})-(?P<end>\d{2}:\d{2})$")
REFERENCE_WEEK = (
    datetime(2026, 6, 22, 12, 0),
    datetime(2026, 6, 23, 12, 0),
    datetime(2026, 6, 24, 12, 0),
    datetime(2026, 6, 25, 12, 0),
    datetime(2026, 6, 26, 12, 0),
    datetime(2026, 6, 27, 12, 0),
    datetime(2026, 6, 28, 12, 0),
)


@dataclass(frozen=True)
class AvailabilityResult:
    status: str
    reason: str
    day_code: str
    intervals: list[tuple[str, str]]


def availability_for(opening_hours: str, when: datetime) -> AvailabilityResult:
    day_index = when.weekday()
    day_code = DAY_CODES[day_index]
    cleaned = (opening_hours or "").strip()
    if not cleaned:
        return AvailabilityResult("unknown", "empty_hours", day_code, [])

    schedule = _parse_schedule(cleaned)
    if schedule is None:
        return AvailabilityResult("unknown", "unsupported_syntax", day_code, [])

    intervals = schedule[day_index]
    rendered = [_render_interval(start, end) for start, end in intervals]
    if _minute_of_day(when) in _expand_membership(intervals):
        return AvailabilityResult("open", "matched_interval", day_code, rendered)
    if rendered:
        return AvailabilityResult("closed", "outside_hours", day_code, rendered)
    return AvailabilityResult("closed", "day_off", day_code, [])


def enrich_availability(lead: dict, checked_at: datetime) -> dict:
    opening_hours = (
        lead.get("opening_hours_raw")
        or lead.get("horario")
        or lead.get("opening_hours")
        or ""
    )
    source = lead.get("hours_source") or _default_source(lead, opening_hours)
    current = availability_for(opening_hours, checked_at)
    saturday = availability_for(opening_hours, REFERENCE_WEEK[5])
    sunday = availability_for(opening_hours, REFERENCE_WEEK[6])

    enriched = dict(lead)
    enriched["opening_hours_raw"] = opening_hours
    enriched["hours_source"] = source
    enriched["hours_checked_at"] = checked_at.isoformat()
    enriched["opens_saturday"] = saturday.status != "unknown" and bool(saturday.intervals)
    enriched["opens_sunday"] = sunday.status != "unknown" and bool(sunday.intervals)
    enriched["availability"] = {
        "status": current.status,
        "reason": current.reason,
        "day_code": current.day_code,
        "intervals": current.intervals,
    }
    return enriched


def _default_source(lead: dict, opening_hours: str) -> str:
    if not opening_hours:
        return ""
    if lead.get("opening_hours_raw"):
        return "opening_hours_raw"
    if lead.get("horario"):
        return "horario"
    if lead.get("opening_hours"):
        return "opening_hours"
    return "opening_hours"


def _parse_schedule(opening_hours: str) -> dict[int, list[tuple[int, int]]] | None:
    if opening_hours == "24/7":
        return {index: [(0, 1440)] for index in range(7)}

    schedule = {index: [] for index in range(7)}
    off_days: set[int] = set()
    rules = [rule.strip() for rule in opening_hours.split(";") if rule.strip()]
    if not rules:
        return None

    for rule in rules:
        match = RULE_RE.match(rule)
        if not match:
            return None
        days = _expand_days(match.group("days"))
        if days is None:
            return None
        times = match.group("times").strip()
        if times.lower() == "off":
            for day in days:
                if schedule[day]:
                    return None
                off_days.add(day)
            continue
        intervals = _parse_intervals(times)
        if intervals is None:
            return None
        for day in days:
            if day in off_days:
                return None
            for start, end in intervals:
                if start < end:
                    schedule[day].append((start, end))
                    continue
                schedule[day].append((start, 1440))
                if end > 0:
                    next_day = (day + 1) % 7
                    if next_day in off_days:
                        return None
                    schedule[next_day].append((0, end))

    return {day: _merge_intervals(schedule[day]) for day in range(7)}


def _expand_days(token: str) -> list[int] | None:
    days: list[int] = []
    for part in token.split(","):
        if "-" not in part:
            day = DAY_INDEX.get(part)
            if day is None:
                return None
            days.append(day)
            continue
        start_code, end_code = part.split("-", 1)
        start = DAY_INDEX.get(start_code)
        end = DAY_INDEX.get(end_code)
        if start is None or end is None:
            return None
        if start <= end:
            days.extend(range(start, end + 1))
        else:
            days.extend(range(start, 7))
            days.extend(range(0, end + 1))
    return days


def _parse_intervals(token: str) -> list[tuple[int, int]] | None:
    intervals: list[tuple[int, int]] = []
    for part in token.split(","):
        match = TIME_RE.match(part.strip())
        if not match:
            return None
        start = _parse_clock(match.group("start"))
        end = _parse_clock(match.group("end"))
        if start is None or end is None or start == end:
            return None
        intervals.append((start, end))
    return intervals


def _parse_clock(token: str) -> int | None:
    try:
        hour_text, minute_text = token.split(":", 1)
        hour = int(hour_text)
        minute = int(minute_text)
    except ValueError:
        return None
    if hour == 24 and minute == 0:
        return 1440
    if hour < 0 or hour > 23 or minute < 0 or minute > 59:
        return None
    return hour * 60 + minute


def _merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not intervals:
        return []
    merged: list[list[int]] = []
    for start, end in sorted(intervals):
        if not merged or start > merged[-1][1]:
            merged.append([start, end])
            continue
        merged[-1][1] = max(merged[-1][1], end)
    return [(start, end) for start, end in merged]


def _minute_of_day(when: datetime) -> int:
    return when.hour * 60 + when.minute


def _expand_membership(intervals: list[tuple[int, int]]) -> set[int]:
    minutes: set[int] = set()
    for start, end in intervals:
        minutes.update(range(start, end))
    return minutes


def _render_interval(start: int, end: int) -> tuple[str, str]:
    return _format_minutes(start), _format_minutes(end)


def _format_minutes(value: int) -> str:
    if value == 1440:
        return "24:00"
    return f"{value // 60:02d}:{value % 60:02d}"
