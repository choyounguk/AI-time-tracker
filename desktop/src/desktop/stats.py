"""Pure statistics helpers — no PySide6, no DB. Unit-tested in isolation."""

from __future__ import annotations

from datetime import date, timedelta


def period_range(preset: str, today: date) -> tuple[str | None, str | None]:
    """Map a period preset to (start_date, end_date) as YYYY-MM-DD strings.

    "all" returns (None, None), meaning unbounded (no date filter).
    Week starts on Monday. Month starts on the 1st. end_date is always today
    for bounded presets.
    """
    if preset == "all":
        return (None, None)
    if preset == "today":
        start = today
    elif preset == "week":
        start = today - timedelta(days=today.weekday())  # Monday = weekday 0
    elif preset == "month":
        start = today.replace(day=1)
    else:
        raise ValueError(f"unknown preset: {preset!r}")
    return (start.isoformat(), today.isoformat())


def percentage(part: int, total: int) -> int:
    """Integer percent of part/total. Returns 0 when total is 0 (avoids div-by-zero)."""
    if total <= 0:
        return 0
    return round(part / total * 100)
