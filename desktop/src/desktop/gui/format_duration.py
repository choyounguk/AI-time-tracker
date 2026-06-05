"""Duration formatting for the today view.

Seconds are always shown so the label tracks the gauge bar in real time and you
can see time ticking even past an hour. Under an hour the "0h" is dropped to
keep the label compact: "0m 45s", "12m 03s", "2h 05m 30s".
"""

from __future__ import annotations


def format_duration(secs: int) -> str:
    h = secs // 3600
    m = (secs % 3600) // 60
    s = secs % 60
    if h == 0:
        return f"{m}m {s:02d}s"
    return f"{h}h {m:02d}m {s:02d}s"
