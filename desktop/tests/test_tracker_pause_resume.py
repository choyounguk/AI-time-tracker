"""Tests Tracker pause/resume/stop and the on_tick callback without touching
Windows-API. We monkeypatch get_active_window to return scripted values."""
from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from unittest.mock import patch

import pytest

import sqlite3

from desktop.db import connect
from desktop.repositories import add_app, list_sessions_by_date
from desktop import tracker as tracker_mod
from desktop.tracker import Tracker
from desktop.windows_api import ActiveWindow


@pytest.fixture(autouse=True)
def _short_sessions(monkeypatch):
    """Allow sub-second sessions so tests don't have to sleep a full second."""
    monkeypatch.setattr(tracker_mod, "MIN_SESSION_SECONDS", 0)


@pytest.fixture
def conn(tmp_path):
    db = tmp_path / "t.db"
    # Run migrations once
    connect(db).close()
    # Reopen with check_same_thread=False so the Tracker thread can use it
    c = sqlite3.connect(db, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    return c


def _aw(name: str) -> ActiveWindow:
    return ActiveWindow(process_name=name, window_title="", pid=1)


def _today() -> str:
    return datetime.now(timezone.utc).astimezone().date().isoformat()


def test_pause_stops_recording_new_sessions(conn):
    add_app(conn, process_name="chrome.exe", display_name="Chrome.exe")
    t = Tracker(conn, poll_interval=0.05)

    with patch.object(tracker_mod, "get_active_window", lambda: _aw("chrome.exe")):
        runner = threading.Thread(target=t.run, daemon=True)
        runner.start()
        time.sleep(0.2)
        t.pause()
        time.sleep(0.2)
        t.stop()
        runner.join(timeout=2)

    sessions = list_sessions_by_date(conn, _today())
    # Pre-pause session should have been closed; no post-pause session opened.
    assert len(sessions) == 1


def test_resume_resumes_recording(conn):
    add_app(conn, process_name="chrome.exe", display_name="Chrome.exe")
    t = Tracker(conn, poll_interval=0.05)

    with patch.object(tracker_mod, "get_active_window", lambda: _aw("chrome.exe")):
        runner = threading.Thread(target=t.run, daemon=True)
        runner.start()
        time.sleep(0.15)
        t.pause()
        time.sleep(0.15)
        t.resume()
        time.sleep(0.15)
        t.stop()
        runner.join(timeout=2)

    sessions = list_sessions_by_date(conn, _today())
    assert len(sessions) >= 2


def test_on_tick_callback_called_each_tick(conn):
    add_app(conn, process_name="chrome.exe", display_name="Chrome.exe")
    ticks: list[tuple[int | None, bool]] = []

    def on_tick(app_id: int | None, is_paused: bool) -> None:
        ticks.append((app_id, is_paused))

    t = Tracker(conn, poll_interval=0.05, on_tick=on_tick)
    with patch.object(tracker_mod, "get_active_window", lambda: _aw("chrome.exe")):
        runner = threading.Thread(target=t.run, daemon=True)
        runner.start()
        time.sleep(0.2)
        t.stop()
        runner.join(timeout=2)

    assert len(ticks) >= 2
    assert all(app_id is not None for app_id, _ in ticks)
    assert all(paused is False for _, paused in ticks)


def test_stop_ends_current_session(conn):
    add_app(conn, process_name="chrome.exe", display_name="Chrome.exe")
    t = Tracker(conn, poll_interval=0.05)
    with patch.object(tracker_mod, "get_active_window", lambda: _aw("chrome.exe")):
        runner = threading.Thread(target=t.run, daemon=True)
        runner.start()
        time.sleep(0.15)
        t.stop()
        runner.join(timeout=2)

    sessions = list_sessions_by_date(conn, _today())
    assert len(sessions) == 1
