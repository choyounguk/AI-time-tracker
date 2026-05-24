# Desktop Phase 1b — GUI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a PySide6 desktop GUI on top of the Phase 1a headless tracker, with mandatory Google OAuth login, light/dark theming, tray-first UX, and GUI-based app registration. Per the design spec [2026-05-24-desktop-phase-1b-design.md](../specs/2026-05-24-desktop-phase-1b-design.md).

**Architecture:** Single process. PySide6 main thread runs the GUI; a QThread wraps the existing `Tracker` from Phase 1a and emits signals for live UI updates. A short-lived `http.server` thread runs only during OAuth callback. Tokens stored in Windows Credential Manager via `keyring`. Theme is a swappable QSS stylesheet; settings persist to a small JSON file under `%APPDATA%\TimeTracker\`.

**Tech Stack:** Python 3.12, PySide6 ≥ 6.6, `supabase-py` ≥ 2.0, `keyring` ≥ 24.0, existing Phase 1a modules (`db`, `repositories`, `tracker`, `windows_api`). Next.js 16 for the web auth route changes.

**Important context for the executor:**
- This project is **not a git repo** (OneDrive folder). Where the plan would normally say "commit", instead **manually verify** the step and check the box.
- Phase 1a code lives under `desktop/src/desktop/` and must keep working unchanged. Existing CLI commands (`register`, `run`, `list-apps`, `today`) stay functional.
- All GUI work goes into a new `desktop/src/desktop/gui/` subpackage. Imports from existing modules use `desktop.repositories`, `desktop.tracker`, etc.
- All tests run with `cd desktop && uv run pytest` from the project root.
- All GUI launches use `cd desktop && uv run python -m desktop.cli gui`.
- Korean output: existing CLI already reconfigures stdout/stderr to UTF-8; GUI inherits but won't print to console much.

---

## File Structure

**New files (under `desktop/src/desktop/gui/`):**
- `__init__.py` — empty marker
- `paths.py` — `%APPDATA%\TimeTracker\` resolution, ensures dir exists
- `settings_store.py` — read/write `settings.json` (theme, autostart)
- `theme.py` — load `light.qss` / `dark.qss`, apply to QApplication
- `format_nickname.py` — truncate display name at 14 + "…"
- `autostart.py` — toggle `HKCU\...\Run` registry key
- `auth.py` — keyring token storage, refresh, callback server, OAuth URL builder
- `tracker_worker.py` — QThread wrapping `Tracker`; emits `tick`, `app_changed`, `session_recorded` signals; accepts `pause()`/`resume()`/`stop()`
- `splash_window.py` — initial "시작하기" window
- `login_waiting.py` — spinner + retry/cancel window
- `main_window.py` — QTabWidget host (Today / Add app / Settings)
- `tabs/__init__.py` — empty
- `tabs/today_tab.py`
- `tabs/add_app_tab.py`
- `tabs/settings_tab.py` — internal sidebar + right panel + persistent footer
- `tray.py` — `QSystemTrayIcon` + menu
- `app.py` — `QApplication` bootstrap, auth gate, top-level wiring
- `fonts/TitanOne-Regular.ttf` — bundled (downloaded from Google Fonts, SIL OFL license)
- `resources/light.qss`, `resources/dark.qss`
- `resources/icon_active.png`, `resources/icon_paused.png`

**New test files (under `desktop/tests/`):**
- `test_format_nickname.py`
- `test_settings_store.py`
- `test_autostart.py`
- `test_auth_token_storage.py`
- `test_auth_callback_server.py`
- `test_tracker_pause_resume.py`

**Modified files:**
- `desktop/pyproject.toml` — add `PySide6`, `supabase`, `keyring` deps
- `desktop/src/desktop/tracker.py` — add `pause()`, `resume()`, `stop()` + new callback for `on_tick`
- `desktop/src/desktop/cli.py` — add `gui` subcommand

**Modified web files (under `my-app/`):**
- `my-app/app/auth/page.tsx` — read `?desktop=1&callback=...`, persist to sessionStorage
- `my-app/app/auth/callback/route.ts` — detect desktop mode after code exchange, redirect to whitelisted localhost callback

---

## Task 1: Add dependencies, create gui package skeleton, load Titan One font

**Files:**
- Modify: `desktop/pyproject.toml`
- Create: `desktop/src/desktop/gui/__init__.py` (empty)
- Create: `desktop/src/desktop/gui/fonts/TitanOne-Regular.ttf` (download from Google Fonts)
- Create: `desktop/src/desktop/gui/paths.py`
- Create: `desktop/src/desktop/gui/app.py` (minimal smoke version)
- Modify: `desktop/src/desktop/cli.py` (add `gui` subcommand)

- [ ] **Step 1.1: Add dependencies to pyproject.toml**

Change the `[project].dependencies` block to:

```toml
dependencies = [
    "pywin32>=308; sys_platform == 'win32'",
    "psutil>=6.0.0",
    "PySide6>=6.6",
    "supabase>=2.0",
    "keyring>=24.0",
]
```

Then run from `desktop/`:

```powershell
uv sync
```

Expected: install succeeds. No errors.

- [ ] **Step 1.2: Download Titan One font**

Download `TitanOne-Regular.ttf` from `https://fonts.google.com/specimen/Titan+One` (click "Get font", extract from zip). Place it at `desktop/src/desktop/gui/fonts/TitanOne-Regular.ttf`. License SIL OFL — note in a comment in `gui/__init__.py` if you want.

Verify the file exists with `Get-ChildItem desktop/src/desktop/gui/fonts/`.

- [ ] **Step 1.3: Create paths.py**

```python
# desktop/src/desktop/gui/paths.py
"""Resolves the writable data directory for the GUI app and ensures it exists."""

from __future__ import annotations

import os
from pathlib import Path


def data_dir() -> Path:
    """Return %APPDATA%\\TimeTracker, creating the directory if missing."""
    base = os.environ.get("APPDATA")
    if not base:
        # Fallback for non-Windows test runs.
        base = str(Path.home() / ".timetracker_appdata")
    path = Path(base) / "TimeTracker"
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    return data_dir() / "tracker.db"


def settings_path() -> Path:
    return data_dir() / "settings.json"
```

- [ ] **Step 1.4: Create minimal gui/app.py smoke test**

```python
# desktop/src/desktop/gui/app.py
"""QApplication bootstrap and top-level wiring."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QLabel


def _load_titan_font() -> str | None:
    """Load the bundled Titan One font. Return the loaded family name or None."""
    font_file = Path(__file__).parent / "fonts" / "TitanOne-Regular.ttf"
    if not font_file.exists():
        return None
    font_id = QFontDatabase.addApplicationFont(str(font_file))
    if font_id < 0:
        return None
    families = QFontDatabase.applicationFontFamilies(font_id)
    return families[0] if families else None


def run() -> int:
    app = QApplication(sys.argv)
    family = _load_titan_font()
    if family is None:
        print("WARNING: Titan One font failed to load")
    label = QLabel(f"AI Time Tracker — font: {family or 'system'}")
    label.resize(400, 100)
    label.show()
    return app.exec()
```

- [ ] **Step 1.5: Add `gui` subcommand to cli.py**

In `desktop/src/desktop/cli.py`, add a new handler after `cmd_today`:

```python
def cmd_gui(args: argparse.Namespace) -> int:
    from desktop.gui.app import run
    return run()
```

And register it inside `main()`:

```python
    sub.add_parser("gui", help="GUI 모드로 실행")
```

```python
    handlers = {
        "register": cmd_register,
        "run": cmd_run,
        "list-apps": cmd_list_apps,
        "today": cmd_today,
        "gui": cmd_gui,
    }
```

- [ ] **Step 1.6: Manual verify**

Run:

```powershell
cd desktop
uv run python -m desktop.cli gui
```

Expected: A window opens showing "AI Time Tracker — font: Titan One". Close the window — process exits cleanly. If the label says "font: system", the font failed to load — re-check Step 1.2.

---

## Task 2: Theme + settings_store + format_nickname utilities (TDD)

**Files:**
- Create: `desktop/src/desktop/gui/settings_store.py`
- Create: `desktop/src/desktop/gui/format_nickname.py`
- Create: `desktop/src/desktop/gui/theme.py`
- Create: `desktop/src/desktop/gui/resources/light.qss`
- Create: `desktop/src/desktop/gui/resources/dark.qss`
- Test: `desktop/tests/test_format_nickname.py`
- Test: `desktop/tests/test_settings_store.py`

- [ ] **Step 2.1: Write format_nickname tests**

```python
# desktop/tests/test_format_nickname.py
from desktop.gui.format_nickname import format_nickname


def test_short_name_unchanged():
    assert format_nickname("Daniel") == "Daniel"


def test_exactly_15_chars_unchanged():
    assert format_nickname("a" * 15) == "a" * 15


def test_16_chars_truncated_to_14_plus_ellipsis():
    name = "a" * 16
    assert format_nickname(name) == "a" * 14 + "…"


def test_korean_truncate():
    name = "초영국초영국초영국초영국초영국"  # 15 chars
    assert format_nickname(name) == name


def test_korean_truncate_over():
    name = "가" * 20
    result = format_nickname(name)
    assert result == "가" * 14 + "…"
    assert len(result) == 15


def test_empty_string_unchanged():
    assert format_nickname("") == ""
```

- [ ] **Step 2.2: Run failing tests**

```powershell
cd desktop
uv run pytest tests/test_format_nickname.py -v
```

Expected: collection fails with `ModuleNotFoundError: desktop.gui.format_nickname`.

- [ ] **Step 2.3: Implement format_nickname**

```python
# desktop/src/desktop/gui/format_nickname.py
"""Display-side helper to keep greetings/profile labels single-line."""

from __future__ import annotations

MAX_DISPLAY_CHARS = 15
TRUNCATE_TO = 14


def format_nickname(name: str) -> str:
    if len(name) <= MAX_DISPLAY_CHARS:
        return name
    return name[:TRUNCATE_TO] + "…"
```

- [ ] **Step 2.4: Pass tests**

```powershell
uv run pytest tests/test_format_nickname.py -v
```

Expected: 6 passed.

- [ ] **Step 2.5: Write settings_store tests**

```python
# desktop/tests/test_settings_store.py
import json
from pathlib import Path

import pytest

from desktop.gui import settings_store


@pytest.fixture
def tmp_settings_path(tmp_path, monkeypatch):
    fake = tmp_path / "settings.json"
    monkeypatch.setattr(settings_store, "_path", lambda: fake)
    return fake


def test_load_returns_defaults_when_missing(tmp_settings_path):
    s = settings_store.load()
    assert s.theme == "light"
    assert s.autostart is False


def test_save_then_load_roundtrip(tmp_settings_path):
    settings_store.save(settings_store.Settings(theme="dark", autostart=True))
    loaded = settings_store.load()
    assert loaded.theme == "dark"
    assert loaded.autostart is True


def test_load_with_corrupt_file_returns_defaults(tmp_settings_path):
    tmp_settings_path.write_text("{ not valid json", encoding="utf-8")
    s = settings_store.load()
    assert s.theme == "light"
    assert s.autostart is False


def test_load_ignores_unknown_keys(tmp_settings_path):
    tmp_settings_path.write_text(
        json.dumps({"theme": "dark", "future_key": 123}), encoding="utf-8"
    )
    s = settings_store.load()
    assert s.theme == "dark"


def test_save_creates_parent_dir(tmp_path, monkeypatch):
    nested = tmp_path / "subdir" / "settings.json"
    monkeypatch.setattr(settings_store, "_path", lambda: nested)
    settings_store.save(settings_store.Settings(theme="dark", autostart=False))
    assert nested.exists()
```

- [ ] **Step 2.6: Run failing tests**

```powershell
uv run pytest tests/test_settings_store.py -v
```

Expected: `ModuleNotFoundError`.

- [ ] **Step 2.7: Implement settings_store**

```python
# desktop/src/desktop/gui/settings_store.py
"""Read/write the small user-settings JSON."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from desktop.gui.paths import settings_path

Theme = Literal["light", "dark"]


@dataclass(frozen=True)
class Settings:
    theme: Theme = "light"
    autostart: bool = False


def _path() -> Path:
    return settings_path()


def load() -> Settings:
    p = _path()
    if not p.exists():
        return Settings()
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return Settings()
    theme = raw.get("theme", "light")
    if theme not in ("light", "dark"):
        theme = "light"
    autostart = bool(raw.get("autostart", False))
    return Settings(theme=theme, autostart=autostart)


def save(settings: Settings) -> None:
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")
```

- [ ] **Step 2.8: Pass tests**

```powershell
uv run pytest tests/test_settings_store.py -v
```

Expected: 5 passed.

- [ ] **Step 2.9: Create light.qss and dark.qss stylesheets**

```qss
/* desktop/src/desktop/gui/resources/light.qss */
QMainWindow, QDialog, QWidget {
    background: #ffffff;
    color: #1a1a1a;
    font-family: "Segoe UI", "Apple SD Gothic Neo", sans-serif;
    font-size: 12.5px;
}

QPushButton#primary {
    background: #111111;
    color: #ffffff;
    border: none;
    border-radius: 9px;
    padding: 10px 22px;
    font-weight: 500;
    font-size: 13.5px;
}
QPushButton#primary:hover { background: #2a2a2a; }

QPushButton#link {
    background: transparent;
    border: 1px solid #dddddd;
    border-radius: 7px;
    padding: 6px 12px;
    color: #444444;
}
QPushButton#link:hover { background: #f5f5f5; }

QTabWidget::pane { border: none; }
QTabBar::tab {
    background: transparent;
    color: #999999;
    padding: 11px 14px;
    font-weight: 500;
    border: none;
}
QTabBar::tab:selected {
    color: #111111;
    border-bottom: 2px solid #111111;
}

QFrame#card {
    background: #fafafa;
    border-radius: 9px;
}

QLabel#brand {
    /* family applied programmatically; size set in code */
    color: #111111;
}

QLabel#greet { color: #111111; font-size: 13.5px; }
QLabel#muted { color: #888888; font-size: 11.5px; }
QLabel#h3 {
    color: #666666;
    font-weight: 600;
    font-size: 12px;
    letter-spacing: 0.5px;
}

QFrame#footer { background: #fcfcfc; border-top: 1px solid #f0f0f0; }
QLabel#footerText { color: #888888; font-size: 10.5px; }

QListWidget {
    background: #ffffff;
    border: none;
}

QFrame#sidebar { background: #ffffff; border-right: 1px solid #f0f0f0; }
QPushButton#navItem {
    background: transparent;
    color: #555555;
    text-align: left;
    border: none;
    border-radius: 7px;
    padding: 8px 11px;
    font-size: 12.5px;
}
QPushButton#navItem:hover { background: #f5f5f5; }
QPushButton#navItem[active="true"] { background: #f1f1f1; color: #111111; font-weight: 500; }
QPushButton#navItem[danger="true"] { color: #c0392b; }

QLabel#liveTime { color: #5a6fd8; }
```

```qss
/* desktop/src/desktop/gui/resources/dark.qss */
QMainWindow, QDialog, QWidget {
    background: #1a1a1a;
    color: #eeeeee;
    font-family: "Segoe UI", "Apple SD Gothic Neo", sans-serif;
    font-size: 12.5px;
}

QPushButton#primary {
    background: #ffffff;
    color: #111111;
    border: none;
    border-radius: 9px;
    padding: 10px 22px;
    font-weight: 500;
    font-size: 13.5px;
}
QPushButton#primary:hover { background: #e8e8e8; }

QPushButton#link {
    background: transparent;
    border: 1px solid #3a3a3a;
    border-radius: 7px;
    padding: 6px 12px;
    color: #cccccc;
}
QPushButton#link:hover { background: #2a2a2a; }

QTabWidget::pane { border: none; }
QTabBar::tab {
    background: transparent;
    color: #888888;
    padding: 11px 14px;
    font-weight: 500;
    border: none;
}
QTabBar::tab:selected {
    color: #ffffff;
    border-bottom: 2px solid #ffffff;
}

QFrame#card { background: #222222; border-radius: 9px; }

QLabel#brand { color: #ffffff; }
QLabel#greet { color: #eeeeee; font-size: 13.5px; }
QLabel#muted { color: #aaaaaa; font-size: 11.5px; }
QLabel#h3 { color: #999999; font-weight: 600; font-size: 12px; letter-spacing: 0.5px; }

QFrame#footer { background: #1d1d1d; border-top: 1px solid #2a2a2a; }
QLabel#footerText { color: #888888; font-size: 10.5px; }

QListWidget { background: #1a1a1a; border: none; }

QFrame#sidebar { background: #1f1f1f; border-right: 1px solid #2a2a2a; }
QPushButton#navItem { background: transparent; color: #bbbbbb; text-align: left;
    border: none; border-radius: 7px; padding: 8px 11px; font-size: 12.5px; }
QPushButton#navItem:hover { background: #2a2a2a; }
QPushButton#navItem[active="true"] { background: #2a3a30; color: #aeb; font-weight: 500; }
QPushButton#navItem[danger="true"] { color: #e58a8a; }

QLabel#liveTime { color: #8a9bff; }
```

- [ ] **Step 2.10: Implement theme.py**

```python
# desktop/src/desktop/gui/theme.py
"""Loads and applies the QSS stylesheet for the chosen theme."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from PySide6.QtWidgets import QApplication

Theme = Literal["light", "dark"]

_RESOURCES = Path(__file__).parent / "resources"


def apply(app: QApplication, theme: Theme) -> None:
    qss_file = _RESOURCES / f"{theme}.qss"
    if not qss_file.exists():
        return
    app.setStyleSheet(qss_file.read_text(encoding="utf-8"))
```

- [ ] **Step 2.11: Manual verify**

Modify `gui/app.py` temporarily to apply the theme and confirm a styled window appears (you'll revert in Task 4):

```python
# inside run(), after QApplication(sys.argv):
from desktop.gui import theme, settings_store
theme.apply(app, settings_store.load().theme)
```

Run `uv run python -m desktop.cli gui`. The label should now be in Segoe UI on a white background. Close.

---

## Task 3: autostart helper (Windows registry) with TDD

**Files:**
- Create: `desktop/src/desktop/gui/autostart.py`
- Test: `desktop/tests/test_autostart.py`

- [ ] **Step 3.1: Write tests**

```python
# desktop/tests/test_autostart.py
"""Tests the autostart helper using a per-test registry key name."""
from __future__ import annotations

import sys
import uuid

import pytest

if sys.platform != "win32":
    pytest.skip("autostart is Windows-only", allow_module_level=True)

from desktop.gui import autostart


@pytest.fixture
def unique_key():
    return f"TimeTrackerTest_{uuid.uuid4().hex[:8]}"


def test_enable_then_is_enabled(unique_key):
    autostart.enable(unique_key, command='"C:\\dummy\\path.exe"')
    try:
        assert autostart.is_enabled(unique_key) is True
    finally:
        autostart.disable(unique_key)


def test_disable_then_is_not_enabled(unique_key):
    autostart.enable(unique_key, command='"C:\\dummy\\path.exe"')
    autostart.disable(unique_key)
    assert autostart.is_enabled(unique_key) is False


def test_disable_when_not_present_is_noop(unique_key):
    autostart.disable(unique_key)  # should not raise
    assert autostart.is_enabled(unique_key) is False


def test_enable_overwrites_previous(unique_key):
    autostart.enable(unique_key, command='"C:\\first.exe"')
    autostart.enable(unique_key, command='"C:\\second.exe"')
    try:
        value = autostart.read_command(unique_key)
        assert value == '"C:\\second.exe"'
    finally:
        autostart.disable(unique_key)
```

- [ ] **Step 3.2: Run failing tests**

```powershell
uv run pytest tests/test_autostart.py -v
```

Expected: `ModuleNotFoundError`.

- [ ] **Step 3.3: Implement autostart**

```python
# desktop/src/desktop/gui/autostart.py
"""Toggle the HKCU Run registry key so the app launches at user login.

Per design spec §4.7.3 — no admin rights required; user-scope key only.
"""

from __future__ import annotations

import winreg

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
DEFAULT_VALUE_NAME = "AITimeTracker"


def enable(value_name: str = DEFAULT_VALUE_NAME, *, command: str) -> None:
    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
    ) as k:
        winreg.SetValueEx(k, value_name, 0, winreg.REG_SZ, command)


def disable(value_name: str = DEFAULT_VALUE_NAME) -> None:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as k:
            winreg.DeleteValue(k, value_name)
    except FileNotFoundError:
        pass  # already absent


def is_enabled(value_name: str = DEFAULT_VALUE_NAME) -> bool:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ
        ) as k:
            winreg.QueryValueEx(k, value_name)
            return True
    except FileNotFoundError:
        return False


def read_command(value_name: str = DEFAULT_VALUE_NAME) -> str | None:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ
        ) as k:
            value, _ = winreg.QueryValueEx(k, value_name)
            return value
    except FileNotFoundError:
        return None


def current_command() -> str:
    """Return the canonical command line to register: 'python -m desktop.cli gui'
    via the current Python executable. Quoted for spaces in paths."""
    import sys
    return f'"{sys.executable}" -m desktop.cli gui'
```

- [ ] **Step 3.4: Pass tests**

```powershell
uv run pytest tests/test_autostart.py -v
```

Expected: 4 passed.

---

## Task 4: Extend Tracker with pause/resume/stop + tick callback (TDD)

**Files:**
- Modify: `desktop/src/desktop/tracker.py`
- Test: `desktop/tests/test_tracker_pause_resume.py`

- [ ] **Step 4.1: Write failing tests**

```python
# desktop/tests/test_tracker_pause_resume.py
"""Tests Tracker pause/resume/stop and the on_tick callback without touching
Windows-API. We monkeypatch get_active_window to return scripted values."""
from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from desktop.db import connect, init_schema
from desktop.repositories import add_app, list_sessions_by_date
from desktop import tracker as tracker_mod
from desktop.tracker import Tracker
from desktop.windows_api import ActiveWindow


@pytest.fixture
def conn(tmp_path):
    db = tmp_path / "t.db"
    c = connect(db)
    init_schema(c)
    return c


def _aw(name: str) -> ActiveWindow:
    return ActiveWindow(process_name=name, window_title="", pid=1)


def test_pause_stops_recording_new_sessions(conn):
    add_app(conn, process_name="chrome.exe", display_name="Chrome.exe")
    t = Tracker(conn, poll_interval=0.05)

    states = iter([_aw("chrome.exe")] * 3 + [_aw("chrome.exe")] * 3)
    with patch.object(tracker_mod, "get_active_window", lambda: next(states, None)):
        runner = threading.Thread(target=t.run, daemon=True)
        runner.start()
        time.sleep(0.2)
        t.pause()
        time.sleep(0.2)
        t.stop()
        runner.join(timeout=2)

    sessions = list_sessions_by_date(conn, datetime.now(timezone.utc).astimezone().date().isoformat())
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

    sessions = list_sessions_by_date(conn, datetime.now(timezone.utc).astimezone().date().isoformat())
    assert len(sessions) >= 2  # one before pause, one after resume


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

    sessions = list_sessions_by_date(conn, datetime.now(timezone.utc).astimezone().date().isoformat())
    assert len(sessions) == 1
```

- [ ] **Step 4.2: Check db.py for `init_schema`**

```powershell
uv run python -c "from desktop.db import init_schema; print('ok')"
```

If this fails, look up the actual function name in `desktop/src/desktop/db.py` (the existing migrations runner). It might be `apply_migrations(conn)` or similar. **Replace `init_schema` in the test file with the actual name.** Update conftest helper if there is one (`desktop/tests/conftest.py`).

- [ ] **Step 4.3: Run failing tests**

```powershell
uv run pytest tests/test_tracker_pause_resume.py -v
```

Expected: failures because `pause`, `resume`, `stop`, and `on_tick` don't exist.

- [ ] **Step 4.4: Extend Tracker**

Open `desktop/src/desktop/tracker.py` and replace the `Tracker` class with this version (keeping the module docstring and constants at the top):

```python
class Tracker:
    def __init__(
        self,
        conn: sqlite3.Connection,
        poll_interval: float = 1.0,
        on_tick=None,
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
                # Sleep in small slices so stop() responds quickly.
                slept = 0.0
                while slept < self.poll_interval and self._running:
                    time.sleep(min(0.05, self.poll_interval - slept))
                    slept += 0.05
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
            self._notify_tick(self.current_session and self.current_session["app_id"])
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
                pass  # never let the UI callback crash the tracker thread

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
```

The Phase 1a CLI `cmd_run` still works because it calls `tracker.run()` which now exits on Ctrl+C via `KeyboardInterrupt` (handled by Python's default; the `finally` block ensures session cleanup).

- [ ] **Step 4.5: Pass tests**

```powershell
uv run pytest tests/test_tracker_pause_resume.py tests/test_repositories.py tests/test_db.py -v
```

Expected: all green. The existing Phase 1a tests should still pass.

---

## Task 5: tracker_worker.py — QThread wrapper with Qt signals

**Files:**
- Create: `desktop/src/desktop/gui/tracker_worker.py`

This file is GUI glue (no unit test — covered later by manual verification when wired into the Today tab).

- [ ] **Step 5.1: Implement tracker_worker.py**

```python
# desktop/src/desktop/gui/tracker_worker.py
"""QThread wrapper around the existing Tracker. Forwards on_tick into Qt
signals on the GUI thread."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import QObject, QThread, Signal

from desktop.tracker import Tracker


class TrackerWorker(QObject):
    """Lives in its own QThread. Owns the sqlite connection for tracker writes."""

    # Emitted on every tick: (app_id_or_none, is_paused).
    tick = Signal(object, bool)

    def __init__(self, db_path):
        super().__init__()
        self._db_path = db_path
        self._tracker: Tracker | None = None

    def start_loop(self) -> None:
        """Slot invoked after the thread starts."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        self._tracker = Tracker(
            conn,
            poll_interval=1.0,
            on_tick=lambda app_id, paused: self.tick.emit(app_id, paused),
        )
        try:
            self._tracker.run()
        finally:
            conn.close()

    def pause(self) -> None:
        if self._tracker:
            self._tracker.pause()

    def resume(self) -> None:
        if self._tracker:
            self._tracker.resume()

    def stop(self) -> None:
        if self._tracker:
            self._tracker.stop()

    def is_paused(self) -> bool:
        return self._tracker.is_paused() if self._tracker else False


def make_worker_thread(db_path) -> tuple[QThread, TrackerWorker]:
    """Build a QThread + TrackerWorker pair. Caller is responsible for
    calling thread.start(). Stop the worker via worker.stop(); the thread
    will exit its event loop naturally because start_loop returns."""
    thread = QThread()
    worker = TrackerWorker(db_path)
    worker.moveToThread(thread)
    thread.started.connect(worker.start_loop)
    return thread, worker
```

- [ ] **Step 5.2: Quick import check**

```powershell
uv run python -c "from desktop.gui.tracker_worker import make_worker_thread; print('ok')"
```

Expected: prints `ok`.

---

## Task 6: Main window skeleton — three empty tabs + footer placeholder

**Files:**
- Create: `desktop/src/desktop/gui/main_window.py`
- Create: `desktop/src/desktop/gui/tabs/__init__.py` (empty)
- Create: `desktop/src/desktop/gui/tabs/today_tab.py` (placeholder)
- Create: `desktop/src/desktop/gui/tabs/add_app_tab.py` (placeholder)
- Create: `desktop/src/desktop/gui/tabs/settings_tab.py` (placeholder)
- Modify: `desktop/src/desktop/gui/app.py`

- [ ] **Step 6.1: Tab placeholders**

```python
# desktop/src/desktop/gui/tabs/today_tab.py
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class TodayTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("오늘 탭"))
```

```python
# desktop/src/desktop/gui/tabs/add_app_tab.py
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class AddAppTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("앱 추가 탭"))
```

```python
# desktop/src/desktop/gui/tabs/settings_tab.py
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class SettingsTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("설정 탭"))
```

- [ ] **Step 6.2: Main window**

```python
# desktop/src/desktop/gui/main_window.py
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMainWindow, QTabWidget

from desktop.gui.tabs.add_app_tab import AddAppTab
from desktop.gui.tabs.settings_tab import SettingsTab
from desktop.gui.tabs.today_tab import TodayTab


class MainWindow(QMainWindow):
    """540x480 fixed, hides to tray on close."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI Time Tracker")
        self.setFixedSize(540, 480)
        self.tabs = QTabWidget()
        self.today_tab = TodayTab()
        self.add_app_tab = AddAppTab()
        self.settings_tab = SettingsTab()
        self.tabs.addTab(self.today_tab, "오늘")
        self.tabs.addTab(self.add_app_tab, "앱 추가")
        self.tabs.addTab(self.settings_tab, "설정")
        self.setCentralWidget(self.tabs)

    # X-close → hide to tray. The tray's Quit action is the only real exit.
    def closeEvent(self, event):
        event.ignore()
        self.hide()
```

- [ ] **Step 6.3: Update gui/app.py to show MainWindow**

Replace `gui/app.py`:

```python
# desktop/src/desktop/gui/app.py
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from desktop.gui import settings_store, theme
from desktop.gui.main_window import MainWindow


def _load_titan_font() -> str | None:
    font_file = Path(__file__).parent / "fonts" / "TitanOne-Regular.ttf"
    if not font_file.exists():
        return None
    font_id = QFontDatabase.addApplicationFont(str(font_file))
    if font_id < 0:
        return None
    families = QFontDatabase.applicationFontFamilies(font_id)
    return families[0] if families else None


def run() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # tray keeps the app alive
    _load_titan_font()
    theme.apply(app, settings_store.load().theme)
    win = MainWindow()
    win.show()
    return app.exec()
```

- [ ] **Step 6.4: Manual verify**

```powershell
uv run python -m desktop.cli gui
```

Expected: A 540×480 window with three tabs at the top: 오늘 / 앱 추가 / 설정. Switching tabs shows the placeholder labels. Pressing X hides the window — the **process keeps running** (since `setQuitOnLastWindowClosed(False)`). Force-quit via Task Manager or Ctrl+C in the terminal. (Quit-via-tray comes in Task 9.)

---

## Task 7: Today tab — list active apps and update live

**Files:**
- Modify: `desktop/src/desktop/gui/tabs/today_tab.py`
- Modify: `desktop/src/desktop/gui/app.py` (wire TrackerWorker → TodayTab)

- [ ] **Step 7.1: Implement TodayTab**

```python
# desktop/src/desktop/gui/tabs/today_tab.py
"""Shows today's running totals per registered app, updated each second."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from desktop.gui.format_nickname import format_nickname
from desktop.repositories import list_active_apps, total_seconds_by_date


def _format_hms(secs: int) -> str:
    h = secs // 3600
    m = (secs % 3600) // 60
    return f"{h}h {m:02d}m"


class TodayTab(QWidget):
    def __init__(self, db_path: Path):
        super().__init__()
        self._db_path = db_path
        self._nickname: str = ""

        # Per-app live counters in seconds: {app_id: seconds_today}
        self._totals: dict[int, int] = {}
        # The id of the app currently being tracked (for live highlight).
        self._active_app_id: int | None = None
        # row widgets, keyed by app_id
        self._rows: dict[int, _AppRow] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 0)
        layout.setSpacing(0)

        self.greet_label = QLabel()
        self.greet_label.setObjectName("greet")

        self.date_row = QHBoxLayout()
        self.date_label = QLabel(datetime.now().strftime("%Y-%m-%d (오늘)"))
        self.date_label.setObjectName("muted")
        self.status_label = QLabel("● 추적 중")
        self.status_label.setObjectName("muted")
        self.date_row.addWidget(self.date_label)
        self.date_row.addStretch()
        self.date_row.addWidget(self.status_label)

        self.list_container = QVBoxLayout()
        self.list_container.setSpacing(0)

        self.summary_label = QLabel("")
        self.summary_label.setObjectName("muted")
        summary_frame = QFrame()
        summary_frame.setObjectName("footer")
        sf_layout = QHBoxLayout(summary_frame)
        sf_layout.setContentsMargins(20, 10, 20, 10)
        sf_layout.addWidget(self.summary_label)

        layout.addWidget(self.greet_label)
        layout.addSpacing(4)
        layout.addLayout(self.date_row)
        layout.addSpacing(10)
        layout.addLayout(self.list_container)
        layout.addStretch()
        layout.addWidget(summary_frame)

    # --- public API used by gui/app.py ---

    def set_nickname(self, name: str) -> None:
        self._nickname = format_nickname(name)
        self.greet_label.setText(f"<b>{self._nickname}</b>님, 반갑습니다.")

    def set_paused(self, paused: bool) -> None:
        self.status_label.setText("⏸ 일시정지됨" if paused else "● 추적 중")

    def reload_apps(self) -> None:
        """Rebuild rows for the registered apps and seed totals from DB."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        try:
            apps = list_active_apps(conn)
            today_str = datetime.now().date().isoformat()
            totals = total_seconds_by_date(conn, today_str)
        finally:
            conn.close()

        # Clear old rows
        for row in self._rows.values():
            row.setParent(None)
        self._rows.clear()
        self._totals.clear()

        if not apps:
            empty = QLabel("추적할 앱을 추가해주세요 → '앱 추가' 탭")
            empty.setObjectName("muted")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.list_container.addWidget(empty)
            self._rows[-1] = empty  # sentinel so reload removes it
        else:
            for app in apps:
                row = _AppRow(app.display_name)
                self.list_container.addWidget(row)
                self._rows[app.id] = row
                self._totals[app.id] = totals.get(app.id, 0)
                row.set_seconds(self._totals[app.id])

        self._refresh_summary()

    def handle_tick(self, app_id: int | None, paused: bool) -> None:
        """Called from the tracker worker's Qt signal."""
        self.set_paused(paused)

        # Deactivate previous live row
        if self._active_app_id is not None and self._active_app_id in self._rows:
            self._rows[self._active_app_id].set_live(False)

        if not paused and app_id is not None and app_id in self._rows:
            self._totals[app_id] = self._totals.get(app_id, 0) + 1
            self._rows[app_id].set_seconds(self._totals[app_id])
            self._rows[app_id].set_live(True)
            self._active_app_id = app_id
        else:
            self._active_app_id = None

        self._refresh_summary()

    def _refresh_summary(self) -> None:
        total = sum(self._totals.values())
        count = sum(1 for k in self._rows if k != -1)
        self.summary_label.setText(f"합계 {_format_hms(total)} · 등록된 앱 {count}개")


class _AppRow(QFrame):
    def __init__(self, display_name: str):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 10)
        self.name_label = QLabel(display_name)
        self.time_label = QLabel("0h 00m")
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.time_label.setObjectName("")
        layout.addWidget(self.name_label)
        layout.addStretch()
        layout.addWidget(self.time_label)

    def set_seconds(self, secs: int) -> None:
        self.time_label.setText(_format_hms(secs))

    def set_live(self, live: bool) -> None:
        self.time_label.setObjectName("liveTime" if live else "")
        # Re-apply stylesheet so dynamic property takes effect
        self.time_label.style().unpolish(self.time_label)
        self.time_label.style().polish(self.time_label)
```

- [ ] **Step 7.2: Wire it up in gui/app.py**

Replace `gui/app.py`:

```python
# desktop/src/desktop/gui/app.py
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from desktop.db import connect
from desktop.gui import settings_store, theme
from desktop.gui.main_window import MainWindow
from desktop.gui.paths import db_path
from desktop.gui.tracker_worker import make_worker_thread


def _load_titan_font() -> str | None:
    font_file = Path(__file__).parent / "fonts" / "TitanOne-Regular.ttf"
    if not font_file.exists():
        return None
    font_id = QFontDatabase.addApplicationFont(str(font_file))
    if font_id < 0:
        return None
    families = QFontDatabase.applicationFontFamilies(font_id)
    return families[0] if families else None


def run() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    _load_titan_font()
    theme.apply(app, settings_store.load().theme)

    # Make sure the DB exists (delegates to existing db.py logic).
    db = db_path()
    init_conn = connect(db)
    init_conn.close()

    win = MainWindow(db_path=db)
    win.show()

    thread, worker = make_worker_thread(db)
    worker.tick.connect(win.today_tab.handle_tick)
    thread.start()

    # When user quits via tray (Task 9), this will be called.
    app.aboutToQuit.connect(worker.stop)
    app.aboutToQuit.connect(thread.quit)
    app.aboutToQuit.connect(thread.wait)

    win.today_tab.set_nickname("사용자")  # placeholder until auth wired
    win.today_tab.reload_apps()

    return app.exec()
```

- [ ] **Step 7.3: Make MainWindow forward db_path to TodayTab**

Modify `MainWindow.__init__`:

```python
def __init__(self, db_path):
    super().__init__()
    self.setWindowTitle("AI Time Tracker")
    self.setFixedSize(540, 480)
    self.tabs = QTabWidget()
    self.today_tab = TodayTab(db_path=db_path)
    self.add_app_tab = AddAppTab()
    self.settings_tab = SettingsTab()
    self.tabs.addTab(self.today_tab, "오늘")
    self.tabs.addTab(self.add_app_tab, "앱 추가")
    self.tabs.addTab(self.settings_tab, "설정")
    self.setCentralWidget(self.tabs)
```

- [ ] **Step 7.4: Manual verify**

Pre-condition: at least one app registered. From a separate terminal, run:

```powershell
cd desktop
uv run python -m desktop.cli register
```

Select Chrome or some always-running process by index, hit Enter.

Now run:

```powershell
uv run python -m desktop.cli gui
```

Expected:
- Window opens, "오늘" tab shows greeting "<b>사용자</b>님, 반갑습니다." + date + list with the registered app(s) + "0h 00m" → time should tick up by 1s if you focus that app.
- Active app's time displays in indigo color.
- Existing seconds from prior CLI runs (if any) appear as initial values.

Close with X (window hides). Force-quit Task Manager (until Task 9).

---

## Task 8: Add app tab — poll foreground window, list candidates, register on click

**Files:**
- Modify: `desktop/src/desktop/gui/tabs/add_app_tab.py`
- Modify: `desktop/src/desktop/gui/main_window.py` (forward db_path)
- Modify: `desktop/src/desktop/gui/app.py` (refresh Today after registration)

- [ ] **Step 8.1: Implement AddAppTab**

```python
# desktop/src/desktop/gui/tabs/add_app_tab.py
from __future__ import annotations

import sqlite3
from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from desktop.repositories import add_app, get_app_by_process_name
from desktop.windows_api import get_active_window


class AddAppTab(QWidget):
    apps_registered = Signal(int)  # number of apps just registered

    def __init__(self, db_path: Path):
        super().__init__()
        self._db_path = db_path
        self._candidates: dict[str, dict] = {}  # process_name -> {display, checkbox, already}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 14)

        self.hint = QLabel(
            "추적할 앱의 창을 띄우거나 클릭해주세요.\n감지된 앱이 아래에 표시됩니다."
        )
        layout.addWidget(self.hint)

        self.list_layout = QVBoxLayout()
        self.list_layout.setSpacing(2)
        layout.addLayout(self.list_layout)
        layout.addStretch()

        action_row = QHBoxLayout()
        action_row.addStretch()
        self.register_btn = QPushButton("선택한 앱 등록 (0)")
        self.register_btn.setObjectName("primary")
        self.register_btn.clicked.connect(self._on_register)
        action_row.addWidget(self.register_btn)
        layout.addLayout(action_row)

        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._poll)

    def showEvent(self, e):
        super().showEvent(e)
        self._candidates.clear()
        # Clear visual rows
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
        self._update_button_count()
        self._timer.start()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._timer.stop()

    def _poll(self) -> None:
        active = get_active_window()
        if active is None or not active.process_name:
            return
        proc = active.process_name
        if proc in self._candidates:
            return  # already in list

        # Skip our own process (this app) and obviously useless system ones.
        if proc in ("explorer.exe", "python.exe", "pythonw.exe"):
            return

        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        try:
            existing = get_app_by_process_name(conn, proc)
        finally:
            conn.close()

        display = active.process_name  # we don't have a friendlier name yet
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 6, 0, 6)
        cb = QCheckBox(display)
        if existing is not None and existing.is_active:
            cb.setEnabled(False)
            cb.setChecked(True)
            cb.setText(f"{display} — 이미 등록됨")
        cb.stateChanged.connect(self._update_button_count)
        h.addWidget(cb)
        h.addStretch()
        self.list_layout.addWidget(row)

        self._candidates[proc] = {
            "display": display,
            "checkbox": cb,
            "already": existing is not None and existing.is_active,
        }

    def _update_button_count(self) -> None:
        count = sum(
            1 for c in self._candidates.values()
            if c["checkbox"].isChecked() and not c["already"]
        )
        self.register_btn.setText(f"선택한 앱 등록 ({count})")
        self.register_btn.setEnabled(count > 0)

    def _on_register(self) -> None:
        to_add = [
            (proc, c["display"]) for proc, c in self._candidates.items()
            if c["checkbox"].isChecked() and not c["already"]
        ]
        if not to_add:
            return
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        added = 0
        try:
            for proc, display in to_add:
                try:
                    add_app(conn, process_name=proc, display_name=display)
                    added += 1
                except Exception:
                    pass  # IntegrityError (duplicate, race condition)
        finally:
            conn.close()
        self.apps_registered.emit(added)
```

- [ ] **Step 8.2: Forward db_path in MainWindow**

Modify `MainWindow.__init__`:

```python
        self.add_app_tab = AddAppTab(db_path=db_path)
```

- [ ] **Step 8.3: Wire signal in gui/app.py**

In `run()`, after creating the worker thread:

```python
    def _on_added(n: int):
        win.today_tab.reload_apps()
        win.tabs.setCurrentWidget(win.today_tab)

    win.add_app_tab.apps_registered.connect(_on_added)
```

- [ ] **Step 8.4: Manual verify**

Run `uv run python -m desktop.cli gui`. Click "앱 추가" tab. Move focus to a few different apps (Notepad, Calculator, your browser). They should appear in the list. Check one, hit "선택한 앱 등록". Expected: tab switches to "오늘", new app appears in the list. Click "앱 추가" again — already-registered apps show greyed-out with "이미 등록됨".

---

## Task 9: Tray icon + menu (Show / Pause / Quit) + grey-when-paused

**Files:**
- Create: `desktop/src/desktop/gui/tray.py`
- Create: `desktop/src/desktop/gui/resources/icon_active.png`
- Create: `desktop/src/desktop/gui/resources/icon_paused.png`
- Modify: `desktop/src/desktop/gui/app.py`

- [ ] **Step 9.1: Create icon PNGs**

A 32×32 PNG of any solid color works. For convenience, create them programmatically once:

```powershell
uv run python -c "
from PIL import Image
img = Image.new('RGB', (32, 32), (90, 111, 216))
img.save('desktop/src/desktop/gui/resources/icon_active.png')
img2 = Image.new('RGB', (32, 32), (150, 150, 150))
img2.save('desktop/src/desktop/gui/resources/icon_paused.png')
print('ok')
"
```

If Pillow isn't installed: `uv add pillow --group dev` first. Alternatively, drop in any two PNGs you have. Just keep them in `resources/`.

- [ ] **Step 9.2: Implement tray.py**

```python
# desktop/src/desktop/gui/tray.py
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

_RESOURCES = Path(__file__).parent / "resources"


class Tray(QObject):
    show_window_requested = Signal()
    pause_toggled = Signal(bool)   # new paused state
    quit_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._paused = False
        self._tray = QSystemTrayIcon(parent)
        self._tray.setIcon(QIcon(str(_RESOURCES / "icon_active.png")))
        self._tray.setToolTip("AI Time Tracker")

        menu = QMenu()
        self._show_action = QAction("오늘 보기")
        self._show_action.triggered.connect(self.show_window_requested.emit)
        menu.addAction(self._show_action)

        self._pause_action = QAction("일시정지")
        self._pause_action.triggered.connect(self._on_pause_clicked)
        menu.addAction(self._pause_action)

        menu.addSeparator()

        self._quit_action = QAction("종료")
        self._quit_action.triggered.connect(self.quit_requested.emit)
        menu.addAction(self._quit_action)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_activated)
        self._tray.show()

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_window_requested.emit()

    def _on_pause_clicked(self):
        self._paused = not self._paused
        self._pause_action.setText("재개" if self._paused else "일시정지")
        self._tray.setIcon(QIcon(str(
            _RESOURCES / ("icon_paused.png" if self._paused else "icon_active.png")
        )))
        self.pause_toggled.emit(self._paused)
```

- [ ] **Step 9.3: Wire tray in gui/app.py**

In `run()`, after the tabs are wired:

```python
    from desktop.gui.tray import Tray
    tray = Tray()

    def _toggle_window():
        if win.isVisible():
            win.hide()
        else:
            win.showNormal()
            win.raise_()
            win.activateWindow()

    tray.show_window_requested.connect(_toggle_window)

    def _on_pause(paused: bool):
        if paused:
            worker.pause()
        else:
            worker.resume()
        win.today_tab.set_paused(paused)

    tray.pause_toggled.connect(_on_pause)
    tray.quit_requested.connect(app.quit)
```

Keep a reference to `tray` to prevent garbage collection (returning `app.exec()` is fine — locals stay alive while inside).

- [ ] **Step 9.4: Manual verify**

Run `uv run python -m desktop.cli gui`. Expected:
- A tray icon appears in the system tray (you may need to expand the overflow area).
- Left-click → window shows/hides.
- Right-click → menu with: 오늘 보기 / 일시정지 / 종료.
- "일시정지" → icon turns grey, status in Today tab reads "⏸ 일시정지됨", time stops ticking. Menu label changes to "재개". Click again → returns to normal.
- "종료" → process exits cleanly.

---

## Task 10: Settings tab structure — sidebar + right panel + persistent footer

**Files:**
- Modify: `desktop/src/desktop/gui/tabs/settings_tab.py`

This task builds the **skeleton** (sidebar with 5 buttons + a right-side QStackedWidget). The panel contents are stubs for now and get filled in in Task 11.

- [ ] **Step 10.1: Implement SettingsTab**

```python
# desktop/src/desktop/gui/tabs/settings_tab.py
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from desktop.gui.paths import db_path


SECTION_PROFILE = "profile"
SECTION_DISPLAY = "display"
SECTION_FEATURES = "features"
SECTION_APPS = "apps"


class _Footer(QFrame):
    """Bottom info bar with DB path + version. Shown on every section."""

    def __init__(self):
        super().__init__()
        self.setObjectName("footer")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 9, 20, 9)
        left = QLabel(f"📁 {db_path()} · <a href='open-db'>열기</a>")
        left.setObjectName("footerText")
        left.setOpenExternalLinks(False)
        left.linkActivated.connect(self._open_db_folder)
        right = QLabel("v0.2.0")
        right.setObjectName("footerText")
        layout.addWidget(left)
        layout.addStretch()
        layout.addWidget(right)

    def _open_db_folder(self, _link: str) -> None:
        import os
        os.startfile(db_path().parent)  # noqa: Windows-specific


class SettingsTab(QWidget):
    """Sidebar (left) + QStackedWidget (right) + persistent footer."""

    logout_requested = Signal()

    def __init__(self, db_path: Path):
        super().__init__()
        self._db_path = db_path
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- Sidebar ---
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(165)
        sb_layout = QVBoxLayout(self.sidebar)
        sb_layout.setContentsMargins(10, 12, 10, 12)
        sb_layout.setSpacing(2)

        self.nav_buttons: dict[str, QPushButton] = {}
        for key, label in [
            (SECTION_PROFILE, "프로필"),
            (SECTION_DISPLAY, "화면"),
            (SECTION_FEATURES, "기능"),
            (SECTION_APPS, "등록된 앱"),
        ]:
            btn = QPushButton(label)
            btn.setObjectName("navItem")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _checked, k=key: self._show(k))
            self.nav_buttons[key] = btn
            sb_layout.addWidget(btn)

        sb_layout.addStretch()
        self.logout_btn = QPushButton("로그아웃")
        self.logout_btn.setObjectName("navItem")
        self.logout_btn.setProperty("danger", True)
        self.logout_btn.clicked.connect(self._confirm_logout)
        sb_layout.addWidget(self.logout_btn)

        # --- Right pane: stacked panels + footer ---
        right = QWidget()
        r_layout = QVBoxLayout(right)
        r_layout.setContentsMargins(0, 0, 0, 0)
        r_layout.setSpacing(0)

        self.stack = QStackedWidget()
        # Placeholders for now — each is replaced in Task 11
        self.panels: dict[str, QWidget] = {}
        for key, label in [
            (SECTION_PROFILE, "프로필"),
            (SECTION_DISPLAY, "화면"),
            (SECTION_FEATURES, "기능"),
            (SECTION_APPS, "등록된 앱"),
        ]:
            placeholder = QWidget()
            pl = QVBoxLayout(placeholder)
            pl.setContentsMargins(22, 20, 22, 20)
            h3 = QLabel(label.upper())
            h3.setObjectName("h3")
            pl.addWidget(h3)
            pl.addWidget(QLabel("(준비 중)"))
            pl.addStretch()
            self.stack.addWidget(placeholder)
            self.panels[key] = placeholder

        r_layout.addWidget(self.stack, stretch=1)
        r_layout.addWidget(_Footer())

        root.addWidget(self.sidebar)
        root.addWidget(right, stretch=1)

        self._show(SECTION_PROFILE)

    def _show(self, key: str) -> None:
        for k, btn in self.nav_buttons.items():
            active = (k == key)
            btn.setProperty("active", active)
            btn.setChecked(active)
            btn.style().unpolish(btn); btn.style().polish(btn)
        self.stack.setCurrentWidget(self.panels[key])

    def _confirm_logout(self) -> None:
        from PySide6.QtWidgets import QMessageBox
        ans = QMessageBox.question(
            self, "로그아웃", "로그아웃하시겠습니까?\n추적도 함께 멈춥니다.",
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.logout_requested.emit()
```

- [ ] **Step 10.2: Pass db_path in MainWindow**

```python
        self.settings_tab = SettingsTab(db_path=db_path)
```

- [ ] **Step 10.3: Manual verify**

Run the app. Click "설정" tab. Expected: sidebar on the left (프로필 / 화면 / 기능 / 등록된 앱 + 로그아웃 at bottom), right side shows the placeholder per section, persistent footer at the bottom shows DB path + v0.2.0. Clicking nav items highlights them.

---

## Task 11: Settings panels — Profile, Display, Features, Registered apps

**Files:**
- Create: `desktop/src/desktop/gui/tabs/settings_panels.py` (one file, multiple panel classes)
- Modify: `desktop/src/desktop/gui/tabs/settings_tab.py` (swap placeholders for real panels)
- Modify: `desktop/src/desktop/gui/app.py` (theme change wiring)

- [ ] **Step 11.1: Implement settings_panels.py**

```python
# desktop/src/desktop/gui/tabs/settings_panels.py
from __future__ import annotations

import sqlite3
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from desktop.gui import autostart, settings_store
from desktop.repositories import list_active_apps


class ProfilePanel(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        h3 = QLabel("프로필"); h3.setObjectName("h3")
        layout.addWidget(h3)

        card = QFrame(); card.setObjectName("card")
        h = QHBoxLayout(card); h.setContentsMargins(14, 12, 14, 12); h.setSpacing(14)
        self.avatar = QLabel("?"); self.avatar.setFixedSize(40, 40)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.avatar.setStyleSheet(
            "background: qlineargradient(x1:0 y1:0 x2:1 y2:1, stop:0 #7d8cf2, stop:1 #5a6fd8);"
            "color: white; border-radius: 20px; font-weight: 600; font-size: 14px;"
        )
        info = QVBoxLayout(); info.setSpacing(2)
        self.name_label = QLabel("(로그인 정보 로딩 중)")
        self.email_label = QLabel(""); self.email_label.setObjectName("muted")
        info.addWidget(self.name_label); info.addWidget(self.email_label)
        h.addWidget(self.avatar); h.addLayout(info); h.addStretch()
        layout.addWidget(card)
        layout.addStretch()

    def set_profile(self, display_name: str, email: str, avatar_initial: str) -> None:
        self.name_label.setText(display_name)
        self.email_label.setText(email)
        self.avatar.setText(avatar_initial)


class DisplayPanel(QWidget):
    theme_changed = Signal(str)  # "light" or "dark"

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        h3 = QLabel("화면"); h3.setObjectName("h3")
        layout.addWidget(h3)

        row = QHBoxLayout(); row.setSpacing(14)
        self._group = QButtonGroup(self)
        self.light_btn = QRadioButton("Light")
        self.dark_btn = QRadioButton("Dark")
        self._group.addButton(self.light_btn)
        self._group.addButton(self.dark_btn)
        row.addWidget(self.light_btn)
        row.addWidget(self.dark_btn)
        row.addStretch()
        layout.addLayout(row)

        current = settings_store.load().theme
        (self.light_btn if current == "light" else self.dark_btn).setChecked(True)

        self.light_btn.toggled.connect(lambda on: on and self._emit("light"))
        self.dark_btn.toggled.connect(lambda on: on and self._emit("dark"))
        layout.addStretch()

    def _emit(self, theme: str) -> None:
        s = settings_store.load()
        settings_store.save(settings_store.Settings(theme=theme, autostart=s.autostart))
        self.theme_changed.emit(theme)


class FeaturesPanel(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        h3 = QLabel("기능"); h3.setObjectName("h3")
        layout.addWidget(h3)

        row = QHBoxLayout(); row.setSpacing(14)
        text_col = QVBoxLayout(); text_col.setSpacing(2)
        title = QLabel("Windows 시작 시 자동 실행")
        desc = QLabel("컴퓨터 켜질 때 트레이로 자동 진입"); desc.setObjectName("muted")
        text_col.addWidget(title); text_col.addWidget(desc)
        row.addLayout(text_col); row.addStretch()
        self.toggle = QCheckBox()
        self.toggle.setChecked(autostart.is_enabled())
        self.toggle.stateChanged.connect(self._on_toggle)
        row.addWidget(self.toggle)
        layout.addLayout(row)
        layout.addStretch()

    def _on_toggle(self, state: int) -> None:
        on = state == Qt.CheckState.Checked.value
        if on:
            autostart.enable(command=autostart.current_command())
        else:
            autostart.disable()
        s = settings_store.load()
        settings_store.save(settings_store.Settings(theme=s.theme, autostart=on))


class RegisteredAppsPanel(QWidget):
    apps_changed = Signal()

    def __init__(self, db_path: Path):
        super().__init__()
        self._db_path = db_path
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        self.h3 = QLabel("등록된 앱"); self.h3.setObjectName("h3")
        layout.addWidget(self.h3)

        self.list_layout = QVBoxLayout()
        self.list_layout.setSpacing(6)
        layout.addLayout(self.list_layout)
        layout.addStretch()

    def showEvent(self, e):
        super().showEvent(e)
        self.reload()

    def reload(self) -> None:
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)

        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        try:
            apps = list_active_apps(conn)
        finally:
            conn.close()

        self.h3.setText(f"등록된 앱 · {len(apps)}개")
        for app in apps:
            row = QFrame(); row.setObjectName("card")
            h = QHBoxLayout(row); h.setContentsMargins(11, 9, 11, 9)
            h.addWidget(QLabel(app.display_name)); h.addStretch()
            remove = QPushButton("제거"); remove.setObjectName("link")
            remove.clicked.connect(lambda _checked, aid=app.id: self._remove(aid))
            h.addWidget(remove)
            self.list_layout.addWidget(row)

    def _remove(self, app_id: int) -> None:
        conn = sqlite3.connect(self._db_path)
        try:
            conn.execute("UPDATE apps SET is_active = 0 WHERE id = ?", (app_id,))
            conn.commit()
        finally:
            conn.close()
        self.reload()
        self.apps_changed.emit()
```

- [ ] **Step 11.2: Plug panels into SettingsTab**

Replace the placeholder loop in `SettingsTab.__init__` (the `for key, label in [...]` that adds placeholders) with:

```python
        from desktop.gui.tabs.settings_panels import (
            ProfilePanel, DisplayPanel, FeaturesPanel, RegisteredAppsPanel,
        )
        self.profile_panel = ProfilePanel()
        self.display_panel = DisplayPanel()
        self.features_panel = FeaturesPanel()
        self.apps_panel = RegisteredAppsPanel(db_path=self._db_path)

        self.panels = {
            SECTION_PROFILE: self.profile_panel,
            SECTION_DISPLAY: self.display_panel,
            SECTION_FEATURES: self.features_panel,
            SECTION_APPS: self.apps_panel,
        }
        for w in self.panels.values():
            self.stack.addWidget(w)
```

- [ ] **Step 11.3: Wire theme switching + app-list sync in gui/app.py**

After `tray` is created:

```python
    win.settings_tab.display_panel.theme_changed.connect(
        lambda t: theme.apply(app, t)
    )
    win.settings_tab.apps_panel.apps_changed.connect(win.today_tab.reload_apps)
    win.add_app_tab.apps_registered.connect(lambda _n: win.settings_tab.apps_panel.reload())
```

- [ ] **Step 11.4: Manual verify**

Run the app. Click 설정 tab → click each sidebar item.
- 프로필: card with "?" avatar + "(로그인 정보 로딩 중)" + empty email (real values come in Task 16).
- 화면: Light/Dark radio. Click Dark → entire app turns dark instantly. Restart app → still dark (persisted). Switch back to Light.
- 기능: toggle "Windows 시작 시 자동 실행" → toggle the checkbox. Verify the registry value with `reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v AITimeTracker`. Toggle off → entry removed.
- 등록된 앱: shows registered apps with [제거] buttons. Remove one → row disappears. Confirm "오늘" tab also updated (the removed app no longer appears there).

---

## Task 12: Splash window + Login waiting window (skeleton, not yet wired to flow)

**Files:**
- Create: `desktop/src/desktop/gui/splash_window.py`
- Create: `desktop/src/desktop/gui/login_waiting.py`

- [ ] **Step 12.1: Splash window**

```python
# desktop/src/desktop/gui/splash_window.py
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget


class SplashWindow(QWidget):
    start_clicked = Signal()
    closed_without_start = Signal()  # emitted when user X's the window

    def __init__(self):
        super().__init__()
        self._started = False
        self.setWindowTitle("AI Time Tracker")
        self.setFixedSize(480, 380)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 40, 28, 40)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        brand = QLabel("AI Time Tracker"); brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f = QFont("Titan One"); f.setPixelSize(28)
        brand.setFont(f)

        start_btn = QPushButton("시작하기"); start_btn.setObjectName("primary")
        start_btn.clicked.connect(self._on_start)

        layout.addWidget(brand)
        layout.addSpacing(36)
        wrap = QVBoxLayout()
        wrap.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        wrap.addWidget(start_btn, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addLayout(wrap)

    def _on_start(self):
        self._started = True
        self.start_clicked.emit()

    def closeEvent(self, event):
        if not self._started:
            self.closed_without_start.emit()
        super().closeEvent(event)
```

- [ ] **Step 12.2: Login waiting window**

```python
# desktop/src/desktop/gui/login_waiting.py
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont, QMovie
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class LoginWaitingWindow(QWidget):
    retry_clicked = Signal()
    cancel_clicked = Signal()  # emitted on 취소 button OR X close

    def __init__(self):
        super().__init__()
        self._cancelled_via_button = False
        self.setWindowTitle("AI Time Tracker")
        self.setFixedSize(480, 380)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 36, 28, 36)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        brand = QLabel("AI Time Tracker"); brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f = QFont("Titan One"); f.setPixelSize(16)
        brand.setFont(f)

        # Cheap spinner: rotating Unicode glyph via timer
        self.spinner = QLabel("◴")
        self.spinner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sf = QFont(); sf.setPixelSize(28); self.spinner.setFont(sf)
        self._frames = ["◴", "◷", "◶", "◵"]; self._frame_idx = 0
        self._timer = QTimer(self); self._timer.setInterval(150)
        self._timer.timeout.connect(self._tick); self._timer.start()

        title = QLabel("브라우저에서 로그인을 진행해주세요")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tf = QFont(); tf.setPixelSize(15); tf.setBold(True); title.setFont(tf)
        body = QLabel("로그인이 완료되면 자동으로 추적이 시작됩니다.")
        body.setObjectName("muted")
        body.setAlignment(Qt.AlignmentFlag.AlignCenter)

        row = QHBoxLayout(); row.setSpacing(6); row.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        retry = QPushButton("브라우저 다시 열기"); retry.setObjectName("link")
        cancel = QPushButton("취소"); cancel.setObjectName("link")
        retry.clicked.connect(self.retry_clicked.emit)
        cancel.clicked.connect(self._on_cancel_button)
        row.addWidget(retry); row.addWidget(cancel)

        layout.addWidget(brand); layout.addSpacing(22)
        layout.addWidget(self.spinner); layout.addSpacing(10)
        layout.addWidget(title); layout.addWidget(body); layout.addSpacing(18)
        layout.addLayout(row)

    def _tick(self):
        self._frame_idx = (self._frame_idx + 1) % len(self._frames)
        self.spinner.setText(self._frames[self._frame_idx])

    def _on_cancel_button(self):
        self._cancelled_via_button = True
        self.cancel_clicked.emit()

    def closeEvent(self, event):
        # X is equivalent to "취소" per spec §4.4
        if not self._cancelled_via_button:
            self.cancel_clicked.emit()
        super().closeEvent(event)
```

- [ ] **Step 12.3: Quick smoke check**

```powershell
uv run python -c "from desktop.gui.splash_window import SplashWindow; from desktop.gui.login_waiting import LoginWaitingWindow; print('ok')"
```

Expected: `ok`. (Real visual verification happens in Task 16 when wired into the auth flow.)

---

## Task 13: Auth — token storage (keyring) and refresh logic (TDD)

**Files:**
- Create: `desktop/src/desktop/gui/auth.py` (initial token-storage parts)
- Test: `desktop/tests/test_auth_token_storage.py`

- [ ] **Step 13.1: Write tests**

```python
# desktop/tests/test_auth_token_storage.py
"""Tests token save/load/clear and is_expired logic using a fake keyring backend."""
from __future__ import annotations

import time

import keyring
import pytest

from desktop.gui.auth import (
    StoredTokens,
    clear_tokens,
    is_expired,
    load_tokens,
    save_tokens,
)


class _MemKeyring(keyring.backend.KeyringBackend):
    priority = 1
    def __init__(self): self.store = {}
    def get_password(self, service, username): return self.store.get((service, username))
    def set_password(self, service, username, password): self.store[(service, username)] = password
    def delete_password(self, service, username):
        if (service, username) in self.store:
            del self.store[(service, username)]
        else:
            raise keyring.errors.PasswordDeleteError()


@pytest.fixture(autouse=True)
def fake_keyring():
    prev = keyring.get_keyring()
    keyring.set_keyring(_MemKeyring())
    yield
    keyring.set_keyring(prev)


def test_save_then_load():
    tokens = StoredTokens(
        access_token="A", refresh_token="R", expires_at=int(time.time()) + 3600
    )
    save_tokens(tokens)
    loaded = load_tokens()
    assert loaded.access_token == "A"
    assert loaded.refresh_token == "R"
    assert loaded.expires_at == tokens.expires_at


def test_load_returns_none_when_missing():
    assert load_tokens() is None


def test_clear_removes_tokens():
    save_tokens(StoredTokens("A", "R", int(time.time()) + 3600))
    clear_tokens()
    assert load_tokens() is None


def test_clear_when_missing_is_noop():
    clear_tokens()  # should not raise


def test_is_expired_true_when_past():
    t = StoredTokens("A", "R", int(time.time()) - 10)
    assert is_expired(t) is True


def test_is_expired_true_when_within_buffer():
    # Within 5 minutes of expiry → treated as expired
    t = StoredTokens("A", "R", int(time.time()) + 60)
    assert is_expired(t) is True


def test_is_expired_false_when_well_in_future():
    t = StoredTokens("A", "R", int(time.time()) + 3600)
    assert is_expired(t) is False
```

- [ ] **Step 13.2: Run failing**

```powershell
uv run pytest tests/test_auth_token_storage.py -v
```

Expected: `ImportError` from `desktop.gui.auth`.

- [ ] **Step 13.3: Implement token storage in auth.py**

```python
# desktop/src/desktop/gui/auth.py
"""OAuth helpers — token storage in Windows Credential Manager via `keyring`,
expiry check, and (later) loopback callback server / browser launcher.

Per design spec §5."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass

import keyring
import keyring.errors

SERVICE = "ai-time-tracker"
USERNAME = "default"
REFRESH_BUFFER_SECONDS = 5 * 60


@dataclass(frozen=True)
class StoredTokens:
    access_token: str
    refresh_token: str
    expires_at: int  # epoch seconds


def save_tokens(t: StoredTokens) -> None:
    keyring.set_password(SERVICE, USERNAME, json.dumps({
        "access_token": t.access_token,
        "refresh_token": t.refresh_token,
        "expires_at": t.expires_at,
    }))


def load_tokens() -> StoredTokens | None:
    raw = keyring.get_password(SERVICE, USERNAME)
    if not raw:
        return None
    try:
        d = json.loads(raw)
        return StoredTokens(
            access_token=d["access_token"],
            refresh_token=d["refresh_token"],
            expires_at=int(d["expires_at"]),
        )
    except (json.JSONDecodeError, KeyError, ValueError):
        return None


def clear_tokens() -> None:
    try:
        keyring.delete_password(SERVICE, USERNAME)
    except keyring.errors.PasswordDeleteError:
        pass


def is_expired(t: StoredTokens) -> bool:
    return t.expires_at <= int(time.time()) + REFRESH_BUFFER_SECONDS
```

- [ ] **Step 13.4: Pass tests**

```powershell
uv run pytest tests/test_auth_token_storage.py -v
```

Expected: 7 passed.

---

## Task 14: Auth — loopback callback HTTP server (TDD)

**Files:**
- Modify: `desktop/src/desktop/gui/auth.py` (add callback server)
- Test: `desktop/tests/test_auth_callback_server.py`

- [ ] **Step 14.1: Write tests**

```python
# desktop/tests/test_auth_callback_server.py
"""Tests the loopback OAuth callback server: starts on port, receives tokens
via /callback, and reports them back to the caller."""
from __future__ import annotations

import threading
import time
import urllib.request

from desktop.gui.auth import CallbackServer, StoredTokens

CALLBACK_PORT = 53682


def test_server_receives_tokens_via_query():
    received: dict = {}

    def on_tokens(t: StoredTokens) -> None:
        received["tokens"] = t

    server = CallbackServer(port=CALLBACK_PORT, on_tokens=on_tokens)
    server.start()
    try:
        # Wait briefly for the server to bind.
        time.sleep(0.1)
        url = (
            f"http://localhost:{CALLBACK_PORT}/callback"
            f"?access_token=AAA&refresh_token=RRR&expires_at=9999999999"
        )
        with urllib.request.urlopen(url, timeout=2) as resp:
            body = resp.read().decode("utf-8")
        time.sleep(0.1)
        assert "로그인 완료" in body
        assert received["tokens"].access_token == "AAA"
        assert received["tokens"].refresh_token == "RRR"
        assert received["tokens"].expires_at == 9999999999
    finally:
        server.stop()


def test_server_ignores_non_callback_paths():
    received: dict = {}

    def on_tokens(t: StoredTokens) -> None:
        received["tokens"] = t

    server = CallbackServer(port=CALLBACK_PORT, on_tokens=on_tokens)
    server.start()
    try:
        time.sleep(0.1)
        try:
            urllib.request.urlopen(
                f"http://localhost:{CALLBACK_PORT}/other", timeout=2
            )
        except urllib.error.HTTPError as e:
            assert e.code == 404
        assert "tokens" not in received
    finally:
        server.stop()
```

- [ ] **Step 14.2: Run failing**

```powershell
uv run pytest tests/test_auth_callback_server.py -v
```

Expected: `ImportError` on `CallbackServer`.

- [ ] **Step 14.3: Implement CallbackServer in auth.py**

Append to `desktop/src/desktop/gui/auth.py`:

```python
import http.server
import socketserver
import threading
import urllib.parse
from typing import Callable

CALLBACK_PORT = 53682


class CallbackServer:
    """Tiny loopback HTTP server that accepts a single /callback?access_token=...
    request, hands tokens to the supplied callback, and shuts itself down.

    Bind only to 127.0.0.1 — never expose externally."""

    def __init__(self, port: int, on_tokens: Callable[[StoredTokens], None]):
        self._port = port
        self._on_tokens = on_tokens
        self._httpd: socketserver.TCPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        srv = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urllib.parse.urlparse(self.path)
                if parsed.path != "/callback":
                    self.send_response(404); self.end_headers(); return
                params = urllib.parse.parse_qs(parsed.query)
                try:
                    access = params["access_token"][0]
                    refresh = params["refresh_token"][0]
                    expires_at = int(params["expires_at"][0])
                except (KeyError, IndexError, ValueError):
                    self.send_response(400); self.end_headers(); return
                tokens = StoredTokens(access, refresh, expires_at)
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(
                    "<!doctype html><meta charset='utf-8'>"
                    "<h2>✓ 로그인 완료</h2><p>이 창을 닫으셔도 됩니다.</p>"
                    .encode("utf-8")
                )
                srv._on_tokens(tokens)

            def log_message(self, fmt, *args):  # silence stderr
                pass

        self._httpd = socketserver.TCPServer(("127.0.0.1", self._port), Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
        self._httpd = None
        self._thread = None
```

- [ ] **Step 14.4: Pass tests**

```powershell
uv run pytest tests/test_auth_callback_server.py -v
```

Expected: 2 passed.

---

## Task 15: Web app — add desktop OAuth mode to /auth and /auth/callback

**Files:**
- Modify: `my-app/app/auth/page.tsx`
- Modify: `my-app/app/auth/callback/route.ts`

Before editing, read both files to understand the current structure.

- [ ] **Step 15.1: Inspect current files**

```powershell
Get-Content my-app/app/auth/page.tsx
Get-Content my-app/app/auth/callback/route.ts
```

The patch you write depends on the current structure. The principles are:
- `/auth/page.tsx` may receive query `?desktop=1&callback=http://localhost:53682/callback`. When present, persist both values in sessionStorage under keys `tt_desktop` (boolean) and `tt_callback` (string) before kicking off Google OAuth.
- `/auth/callback/route.ts` is a Next.js Route Handler. After Supabase exchanges the code for a session, check sessionStorage… **wait — server route can't read sessionStorage.** We need to pass the desktop flag through the OAuth state.

Better approach: use Supabase's `signInWithOAuth({ options: { redirectTo, queryParams: ... } })` — pass `desktop=1&callback=...` in the `redirectTo` URL itself. After Supabase round-trips through Google and back to our callback, those params re-appear in the callback URL's query string. Then the route handler can read them directly from `request.url`.

So the actual change:

**page.tsx**: When `desktop=1` query is present, build the `redirectTo` with `?desktop=1&callback=...` appended.

**callback/route.ts**: After code exchange, parse `desktop` and `callback` from the **request URL** (not sessionStorage). If `desktop === "1"` and `callback` matches the allowlist, return a 302 to `callback + "?access_token=...&refresh_token=...&expires_at=..."`.

- [ ] **Step 15.2: Modify my-app/app/auth/page.tsx**

Locate the place where `signInWithOAuth` is called. Update the `redirectTo` to include desktop params when present in the page URL:

```tsx
// in the component body, before the OAuth call:
const searchParams = useSearchParams();
const isDesktop = searchParams.get("desktop") === "1";
const desktopCallback = searchParams.get("callback") || "";

const handleGoogleSignIn = async () => {
  const base = `${window.location.origin}/auth/callback`;
  const extras = isDesktop
    ? `?desktop=1&callback=${encodeURIComponent(desktopCallback)}`
    : "";
  await supabase.auth.signInWithOAuth({
    provider: "google",
    options: { redirectTo: `${base}${extras}` },
  });
};
```

If the file uses a Server Component pattern instead, adapt: the `useSearchParams` hook requires `"use client"` at the top of the file. (If absent, add it.)

- [ ] **Step 15.3: Modify my-app/app/auth/callback/route.ts**

```typescript
import { NextResponse, type NextRequest } from "next/server";
import { createClient } from "@/lib/supabase/server";

const DESKTOP_CALLBACK_ALLOWLIST = /^http:\/\/localhost:53682\/callback$/;

export async function GET(request: NextRequest) {
  const url = new URL(request.url);
  const code = url.searchParams.get("code");
  const isDesktop = url.searchParams.get("desktop") === "1";
  const desktopCallback = url.searchParams.get("callback") || "";

  if (!code) {
    return NextResponse.redirect(new URL("/auth", url));
  }

  const supabase = await createClient();
  const { data, error } = await supabase.auth.exchangeCodeForSession(code);
  if (error || !data.session) {
    return NextResponse.redirect(new URL("/auth?error=oauth", url));
  }

  if (isDesktop) {
    if (!DESKTOP_CALLBACK_ALLOWLIST.test(desktopCallback)) {
      return new NextResponse("Invalid desktop callback URL", { status: 400 });
    }
    const params = new URLSearchParams({
      access_token: data.session.access_token,
      refresh_token: data.session.refresh_token,
      expires_at: String(data.session.expires_at ?? 0),
    });
    return NextResponse.redirect(`${desktopCallback}?${params.toString()}`);
  }

  return NextResponse.redirect(new URL("/dashboard", url));
}
```

If the existing file uses `createServerClient` or a different import path, keep that — just ensure the desktop branch is added.

- [ ] **Step 15.4: Manual verify web changes still allow normal login**

```powershell
cd my-app
npm run dev
```

In a browser, visit `http://localhost:3000/auth` (no `?desktop=1`). Sign in with Google. Expected: lands on `/dashboard` as before. No regression.

Stop the dev server (Ctrl+C) for now — we'll re-run during Task 16's E2E test.

---

## Task 16: Wire Splash → browser → callback → main window

**Files:**
- Modify: `desktop/src/desktop/gui/auth.py` (add `open_login_browser`)
- Modify: `desktop/src/desktop/gui/app.py` (auth gate at startup)

- [ ] **Step 16.1: Add browser-launcher helper to auth.py**

Append to `desktop/src/desktop/gui/auth.py`:

```python
import webbrowser
import urllib.parse as _urlparse

# The deployed web URL or local dev URL. For development we use localhost:3000.
# Override with environment variable AI_TIME_TRACKER_AUTH_BASE if needed.
import os as _os
AUTH_BASE_URL = _os.environ.get(
    "AI_TIME_TRACKER_AUTH_BASE", "http://localhost:3000/auth"
)


def open_login_browser() -> None:
    callback = f"http://localhost:{CALLBACK_PORT}/callback"
    url = (
        f"{AUTH_BASE_URL}?desktop=1&callback={_urlparse.quote(callback, safe='')}"
    )
    webbrowser.open(url)
```

- [ ] **Step 16.2: Refactor gui/app.py to add auth gate**

Replace `gui/app.py` with:

```python
# desktop/src/desktop/gui/app.py
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from desktop.db import connect
from desktop.gui import auth, settings_store, theme
from desktop.gui.login_waiting import LoginWaitingWindow
from desktop.gui.main_window import MainWindow
from desktop.gui.paths import db_path
from desktop.gui.splash_window import SplashWindow
from desktop.gui.tracker_worker import make_worker_thread
from desktop.gui.tray import Tray


def _load_titan_font() -> str | None:
    font_file = Path(__file__).parent / "fonts" / "TitanOne-Regular.ttf"
    if not font_file.exists():
        return None
    font_id = QFontDatabase.addApplicationFont(str(font_file))
    if font_id < 0:
        return None
    families = QFontDatabase.applicationFontFamilies(font_id)
    return families[0] if families else None


class _AppController:
    """Holds references and orchestrates the splash → login → main transitions."""

    def __init__(self, app: QApplication):
        self.app = app
        self.splash: SplashWindow | None = None
        self.waiting: LoginWaitingWindow | None = None
        self.callback_server: auth.CallbackServer | None = None
        self.main_window: MainWindow | None = None
        self.tracker_thread = None
        self.tracker_worker = None
        self.tray: Tray | None = None
        self.timeout_timer: QTimer | None = None

    # ---- Entry ----

    def start(self) -> None:
        tokens = auth.load_tokens()
        if tokens is not None and not auth.is_expired(tokens):
            self._enter_main()
            return
        # TODO: token refresh path (Task 17). For now treat expired as missing.
        if tokens is not None:
            auth.clear_tokens()
        self._show_splash()

    # ---- Splash ----

    def _show_splash(self) -> None:
        self.splash = SplashWindow()
        self.splash.start_clicked.connect(self._on_start_clicked)
        self.splash.closed_without_start.connect(self.app.quit)
        self.splash.show()

    def _on_start_clicked(self) -> None:
        if self.splash is not None:
            self.splash.close()
            self.splash = None
        self._show_waiting_and_start_login()

    # ---- Login waiting ----

    def _show_waiting_and_start_login(self) -> None:
        self.waiting = LoginWaitingWindow()
        self.waiting.retry_clicked.connect(auth.open_login_browser)
        self.waiting.cancel_clicked.connect(self._cancel_login)
        self.waiting.show()

        self.callback_server = auth.CallbackServer(
            port=auth.CALLBACK_PORT, on_tokens=self._on_tokens_received
        )
        self.callback_server.start()
        auth.open_login_browser()

        self.timeout_timer = QTimer(self.app)
        self.timeout_timer.setSingleShot(True)
        self.timeout_timer.setInterval(5 * 60 * 1000)
        self.timeout_timer.timeout.connect(self._on_login_timeout)
        self.timeout_timer.start()

    def _on_tokens_received(self, tokens: auth.StoredTokens) -> None:
        # Called from the callback-server thread — marshal to GUI via QTimer.
        def go():
            auth.save_tokens(tokens)
            if self.callback_server:
                self.callback_server.stop(); self.callback_server = None
            if self.timeout_timer:
                self.timeout_timer.stop(); self.timeout_timer = None
            if self.waiting:
                self.waiting.close(); self.waiting = None
            self._enter_main()
        QTimer.singleShot(0, go)

    def _cancel_login(self) -> None:
        if self.callback_server:
            self.callback_server.stop(); self.callback_server = None
        if self.timeout_timer:
            self.timeout_timer.stop(); self.timeout_timer = None
        if self.waiting:
            self.waiting.close(); self.waiting = None
        self._show_splash()

    def _on_login_timeout(self) -> None:
        self._cancel_login()

    # ---- Main ----

    def _enter_main(self) -> None:
        db = db_path()
        init_conn = connect(db); init_conn.close()

        self.main_window = MainWindow(db_path=db)
        self.tracker_thread, self.tracker_worker = make_worker_thread(db)
        self.tracker_worker.tick.connect(self.main_window.today_tab.handle_tick)
        self.app.aboutToQuit.connect(self.tracker_worker.stop)
        self.app.aboutToQuit.connect(self.tracker_thread.quit)
        self.app.aboutToQuit.connect(self.tracker_thread.wait)
        self.tracker_thread.start()

        # Wire signals
        self.main_window.add_app_tab.apps_registered.connect(
            self.main_window.today_tab.reload_apps
        )
        self.main_window.add_app_tab.apps_registered.connect(
            lambda _n: self.main_window.tabs.setCurrentWidget(self.main_window.today_tab)
        )
        self.main_window.add_app_tab.apps_registered.connect(
            lambda _n: self.main_window.settings_tab.apps_panel.reload()
        )
        self.main_window.settings_tab.display_panel.theme_changed.connect(
            lambda t: theme.apply(self.app, t)
        )
        self.main_window.settings_tab.apps_panel.apps_changed.connect(
            self.main_window.today_tab.reload_apps
        )

        # Tray
        self.tray = Tray()
        self.tray.show_window_requested.connect(self._toggle_main_window)
        self.tray.pause_toggled.connect(self._on_pause_toggled)
        self.tray.quit_requested.connect(self.app.quit)

        self.main_window.today_tab.set_nickname("사용자")  # Task 19 will replace
        self.main_window.today_tab.reload_apps()
        self.main_window.show()

    def _toggle_main_window(self) -> None:
        w = self.main_window
        if not w:
            return
        if w.isVisible():
            w.hide()
        else:
            w.showNormal(); w.raise_(); w.activateWindow()

    def _on_pause_toggled(self, paused: bool) -> None:
        if not self.tracker_worker:
            return
        if paused:
            self.tracker_worker.pause()
        else:
            self.tracker_worker.resume()
        if self.main_window:
            self.main_window.today_tab.set_paused(paused)


def run() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    _load_titan_font()
    theme.apply(app, settings_store.load().theme)
    controller = _AppController(app)
    controller.start()
    return app.exec()
```

- [ ] **Step 16.3: Manual verify end-to-end login**

In one terminal: `cd my-app && npm run dev`.
In another: `cd desktop && uv run python -m desktop.cli gui`.

Expected:
- Splash window opens with "AI Time Tracker" + "시작하기".
- Click 시작하기 → splash closes; login-waiting window appears with spinner; browser opens to `http://localhost:3000/auth?desktop=1&callback=...`.
- Click "Google로 로그인", complete sign-in.
- Browser shows "✓ 로그인 완료. 이 창을 닫으셔도 됩니다."
- Desktop login-waiting window closes; main window + tray icon appear; tracker starts.
- Restart desktop app (without clearing keyring) → bypasses splash, goes straight to main.

If browser doesn't navigate back to localhost:53682 after Google sign-in, double-check your Supabase project's allowed Redirect URLs include `http://localhost:3000/auth/callback`. (We're not registering the loopback URL directly — Supabase redirects to `/auth/callback`, which then 302s to loopback.)

---

## Task 17: Profile fetch, greeting wiring, logout

**Files:**
- Modify: `desktop/src/desktop/gui/auth.py` (add `fetch_profile`)
- Modify: `desktop/src/desktop/gui/app.py` (call fetch on enter, wire logout)

- [ ] **Step 17.1: Add fetch_profile in auth.py**

Append to `desktop/src/desktop/gui/auth.py`:

```python
from dataclasses import dataclass as _dc

@_dc(frozen=True)
class Profile:
    display_name: str
    email: str

    @property
    def initial(self) -> str:
        return self.display_name[:1].upper() if self.display_name else "?"


def fetch_profile(tokens: StoredTokens) -> Profile:
    """Decode user info from the JWT access token (no network call needed —
    Supabase access tokens are JWTs with `email` and `user_metadata` claims).
    Network-based refresh is left to Task 18."""
    import base64

    parts = tokens.access_token.split(".")
    if len(parts) < 2:
        return Profile(display_name="사용자", email="")
    payload_b64 = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(payload_b64))
    except Exception:
        return Profile(display_name="사용자", email="")
    email = payload.get("email", "")
    meta = payload.get("user_metadata", {}) or {}
    full_name = meta.get("full_name") or email.split("@")[0] or "사용자"
    return Profile(display_name=full_name, email=email)
```

- [ ] **Step 17.2: Use it in gui/app.py**

In `_AppController._enter_main`, after creating `MainWindow` but before `show()`:

```python
        tokens = auth.load_tokens()
        if tokens is not None:
            profile = auth.fetch_profile(tokens)
            self.main_window.today_tab.set_nickname(profile.display_name)
            self.main_window.settings_tab.profile_panel.set_profile(
                display_name=profile.display_name,
                email=profile.email,
                avatar_initial=profile.initial,
            )
```

Remove the placeholder `set_nickname("사용자")` line that comes later in the same method.

Wire the logout signal (also in `_enter_main`):

```python
        self.main_window.settings_tab.logout_requested.connect(self._logout)
```

Add a logout handler method on `_AppController`:

```python
    def _logout(self) -> None:
        auth.clear_tokens()
        if self.tracker_worker:
            self.tracker_worker.stop()
        if self.tracker_thread:
            self.tracker_thread.quit()
            self.tracker_thread.wait()
        self.tracker_worker = None
        self.tracker_thread = None
        if self.tray:
            # No public Tray.dispose — let it go via setVisible(False)
            self.tray._tray.hide()
            self.tray = None
        if self.main_window:
            self.main_window.close()
            self.main_window = None
        self._show_splash()
```

- [ ] **Step 17.3: Manual verify**

Run the full app via `uv run python -m desktop.cli gui`. After login:
- 오늘 tab greeting reads "**<your-google-name>**님, 반갑습니다." (truncated if > 15 chars).
- 설정 → 프로필 panel shows your name, email, and initial-letter avatar.
- 설정 → 로그아웃 → confirm → main window closes, Splash reappears, tray disappears.
- Press 시작하기 again to re-login (browser may auto-complete with existing Google session).

---

## Task 18: Token refresh on startup (network call) + fail-graceful

**Files:**
- Modify: `desktop/src/desktop/gui/auth.py` (add `refresh_tokens`)
- Modify: `desktop/src/desktop/gui/app.py` (use it in `start()`)

- [ ] **Step 18.1: Read Supabase URL / anon key for refresh**

Refresh requires Supabase project URL and anon (public) key. These are already in `my-app/.env.local` per memory `[Supabase project ref]`:

- URL: `https://lylipvxfjaxtjrgbnyoi.supabase.co`
- Get the anon (publishable) key from `my-app/.env.local` (the value of `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`).

Add constants to `auth.py`:

```python
SUPABASE_URL = _os.environ.get(
    "AI_TIME_TRACKER_SUPABASE_URL",
    "https://lylipvxfjaxtjrgbnyoi.supabase.co",
)
SUPABASE_ANON_KEY = _os.environ.get(
    "AI_TIME_TRACKER_SUPABASE_ANON_KEY",
    # Replace with the actual anon key from my-app/.env.local
    "<PASTE_ANON_KEY_HERE>",
)
```

The executor should paste the actual anon key value from `.env.local` here. (It's safe to ship — it's the public publishable key.)

- [ ] **Step 18.2: Implement refresh_tokens**

```python
def refresh_tokens(t: StoredTokens) -> StoredTokens | None:
    """POST to Supabase /auth/v1/token?grant_type=refresh_token. Returns the
    new tokens on success, None on failure."""
    import urllib.request
    import urllib.error

    req = urllib.request.Request(
        f"{SUPABASE_URL}/auth/v1/token?grant_type=refresh_token",
        method="POST",
        headers={
            "apikey": SUPABASE_ANON_KEY,
            "Authorization": f"Bearer {SUPABASE_ANON_KEY}",
            "Content-Type": "application/json",
        },
        data=json.dumps({"refresh_token": t.refresh_token}).encode("utf-8"),
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError):
        return None
    try:
        return StoredTokens(
            access_token=body["access_token"],
            refresh_token=body["refresh_token"],
            expires_at=int(body["expires_at"]),
        )
    except (KeyError, ValueError):
        return None
```

- [ ] **Step 18.3: Use it in app.py `start()`**

Replace the body of `_AppController.start`:

```python
    def start(self) -> None:
        tokens = auth.load_tokens()
        if tokens is None:
            self._show_splash(); return
        if auth.is_expired(tokens):
            refreshed = auth.refresh_tokens(tokens)
            if refreshed is None:
                auth.clear_tokens()
                self._show_splash(); return
            auth.save_tokens(refreshed)
        self._enter_main()
```

- [ ] **Step 18.4: Manual verify**

You can't easily force a token expiry without waiting an hour. Instead:
1. Log in normally.
2. Quit the app (tray → 종료).
3. Open `keyring` via Windows Credential Manager (run `control /name Microsoft.CredentialManager` → Windows Credentials → find "ai-time-tracker").
4. Edit the JSON's `expires_at` to a value in the past (or just 100 seconds from now).
5. Re-launch the app. Expected: no Splash, goes straight to main → token was silently refreshed.
6. If you instead corrupt the refresh_token, expected: Splash reappears.

---

## Task 19: Full manual verification — design spec §8.2 checklist

- [ ] **Step 19.1: Walk through every item in spec §8.2**

Open `docs/superpowers/specs/2026-05-24-desktop-phase-1b-design.md` §8.2 and tick each box. Any item that fails → open a new task to fix it.

- [ ] **Step 19.2: Run the full test suite one final time**

```powershell
cd desktop
uv run pytest -v
```

Expected: all tests pass (Phase 1a + new Phase 1b tests).

- [ ] **Step 19.3: Update memory**

Edit `C:\Users\cho\.claude\projects\...\memory\desktop_phase_1b_decisions.md`:
- Add a "Status: Phase 1b 완료 (YYYY-MM-DD)" line at the top.
- Update `MEMORY.md` similarly.

---

## Notes for the executor

- **No git in this project.** Where the workflow expects "commit", treat the "manual verify" step as the gate.
- **Keep Phase 1a CLI working at all times.** Test it occasionally with `uv run python -m desktop.cli today` and `uv run python -m desktop.cli list-apps`.
- **Korean text and emoji** are first-class. Stylesheets and labels are UTF-8 already; don't transliterate.
- **Tray behavior on Windows**: if the tray icon is hidden in the overflow tray, that's a system setting, not a bug. Pin it via Windows settings if needed.
- **Browser opens but never returns**: ensure the web dev server (`my-app/`) is running and the Supabase redirect URLs are set. Without the web app, the loopback callback never fires.
- **`%APPDATA%` location** on this machine is typically `C:\Users\cho\AppData\Roaming`. The DB will land at `...\AppData\Roaming\TimeTracker\tracker.db`.
