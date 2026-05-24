"""Polling loop that records app sessions to the DB.

State machine, per tick:
- No foreground window → close current session
- Foreground app not in whitelist (or paused) → close current session
- Same app as current session → do nothing
- Different app from current → close current, open new
"""

from __future__ import annotations

import sqlite3
import time
from datetime import datetime, timezone
from typing import Callable

from desktop.repositories import get_app_by_process_name, insert_session
from desktop.windows_api import get_active_window

MIN_SESSION_SECONDS = 1  # Drop sub-second blips (Alt-Tab noise)


class Tracker:
    def __init__(
        self,
        conn: sqlite3.Connection,
        poll_interval: float = 1.0,
        on_tick: Callable[[int | None, bool], None] | None = None,
    ):
        self.conn = conn
        self.poll_interval = poll_interval
        self.current_session: dict | None = None
        self._running = False
        self._paused = False
        self._on_tick = on_tick

    def run(self) -> None:
        self._running = True
        try:
            while self._running:
                self._tick()
                slept = 0.0
                while slept < self.poll_interval and self._running:
                    step = min(0.05, self.poll_interval - slept)
                    time.sleep(step)
                    slept += step
        except KeyboardInterrupt:
            pass
        finally:
            self._end_current_session(reason="stop")

    def stop(self) -> None:
        self._running = False

    def pause(self) -> None:
        self._paused = True
        self._end_current_session(reason="paused")

    def resume(self) -> None:
        self._paused = False

    def is_paused(self) -> bool:
        return self._paused

    def _tick(self) -> None:
        now = datetime.now(timezone.utc)
        active = get_active_window()

        if self._paused:
            self._notify_tick(
                self.current_session["app_id"] if self.current_session else None
            )
            return

        if active is None:
            self._end_current_session(reason="no_active_window")
            self._notify_tick(None)
            return

        app = get_app_by_process_name(self.conn, active.process_name)
        if app is None or not app.is_active:
            self._end_current_session(reason="not_tracked")
            self._notify_tick(None)
            return

        if not (self.current_session and self.current_session["app_id"] == app.id):
            self._end_current_session(reason="app_switch")
            self.current_session = {"app_id": app.id, "started_at": now}

        self._notify_tick(app.id)

    def _notify_tick(self, app_id: int | None) -> None:
        if self._on_tick is not None:
            try:
                self._on_tick(app_id, self._paused)
            except Exception:
                pass

    def _end_current_session(self, reason: str) -> None:
        if self.current_session is None:
            return
        now = datetime.now(timezone.utc)
        started = self.current_session["started_at"]
        duration = int((now - started).total_seconds())
        if duration >= MIN_SESSION_SECONDS:
            insert_session(
                self.conn,
                app_id=self.current_session["app_id"],
                started_at=started,
                ended_at=now,
            )
        self.current_session = None
