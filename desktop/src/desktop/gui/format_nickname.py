"""Display-side helper to keep greetings/profile labels single-line."""

from __future__ import annotations

MAX_DISPLAY_CHARS = 15
TRUNCATE_TO = 14


def format_nickname(name: str) -> str:
    if len(name) <= MAX_DISPLAY_CHARS:
        return name
    return name[:TRUNCATE_TO] + "…"
