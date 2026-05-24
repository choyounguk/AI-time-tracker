"""Resolves the writable data directory for the GUI app and ensures it exists."""

from __future__ import annotations

import os
from pathlib import Path


def data_dir() -> Path:
    """Return %APPDATA%\\TimeTracker, creating the directory if missing."""
    base = os.environ.get("APPDATA")
    if not base:
        base = str(Path.home() / ".timetracker_appdata")
    path = Path(base) / "TimeTracker"
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    return data_dir() / "tracker.db"


def settings_path() -> Path:
    return data_dir() / "settings.json"
