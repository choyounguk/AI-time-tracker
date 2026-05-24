# Desktop App Phase 1a Implementation Plan (Headless Tracker)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a console-only Windows-only Python tracker that records user app sessions to a local SQLite database, with CLI commands to register apps and inspect today's totals.

**Architecture:** New `desktop/` folder in the existing repo. uv-managed Python 3.12 project with src layout. Stdlib `sqlite3` + numbered SQL migrations + repository pattern. `pywin32` polls the foreground window every 1 second; on app changes, a session is closed in the DB and a new one opens.

**Tech Stack:** Python 3.12, uv, sqlite3 (stdlib), pywin32, psutil, pytest, argparse.

**Spec:** [docs/superpowers/specs/2026-05-21-desktop-phase-1a-design.md](../specs/2026-05-21-desktop-phase-1a-design.md)

**Working directory note:** All paths relative to repo root (`Time-tracker-with-ai/`). All commands assume `cd desktop` unless stated.

**Git note:** Project is on OneDrive and NOT a git repo. Commit steps are omitted.

**Platform note:** Tasks 5–8 require Windows. Tasks 1–4 work on any OS (DB-layer + project setup).

**uv assumption:** uv must be installed system-wide first. If missing: `winget install astral-sh.uv` (Windows) or see https://docs.astral.sh/uv/. Verify with `uv --version`.

---

## Task 1: Project scaffolding (uv + pyproject + folder structure)

**Files:**
- Create: `desktop/pyproject.toml`
- Create: `desktop/.gitignore`
- Create: `desktop/README.md`
- Create: `desktop/src/desktop/__init__.py` (empty)
- Create: `desktop/src/desktop/migrations/__init__.py` (empty, makes migrations importable)
- Create: `desktop/tests/__init__.py` (empty)
- Create: `desktop/data/.gitkeep` (placeholder so dir exists; tracker.db will be created at runtime)

- [ ] **Step 1: Create the directory tree**

Run from repo root:
```powershell
New-Item -ItemType Directory -Force -Path desktop, desktop/src/desktop/migrations, desktop/tests, desktop/data
```

- [ ] **Step 2: Write `desktop/pyproject.toml`**

```toml
[project]
name = "desktop"
version = "0.1.0"
description = "AI Time Tracker desktop application (Phase 1a — headless tracker)"
requires-python = ">=3.12"
dependencies = [
    "pywin32>=308; sys_platform == 'win32'",
    "psutil>=6.0.0",
]

[dependency-groups]
dev = [
    "pytest>=8.0.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/desktop"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
```

Notes:
- `pywin32` only installs on Windows (env-marker `sys_platform == 'win32'`); on macOS/Linux the install proceeds and Windows-dependent imports just fail at runtime.
- `pythonpath = ["src"]` lets pytest find the `desktop` package without an editable install.

- [ ] **Step 3: Write `desktop/.gitignore`**

```
# Virtual environment
.venv/

# Runtime DB
data/*.db
data/*.db-journal

# Python
__pycache__/
*.pyc
*.pyo
.pytest_cache/

# IDE
.vscode/
.idea/
```

- [ ] **Step 4: Write `desktop/README.md`**

```markdown
# AI Time Tracker — Desktop

Windows-only Python desktop app that tracks how long the user spends in registered applications. Phase 1a is the headless tracker (no GUI yet).

## Setup

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12.

```powershell
cd desktop
uv sync
```

## Usage

```powershell
# Register apps to track (interactive picker)
uv run python -m desktop.cli register

# Start the tracker (Ctrl+C to stop)
uv run python -m desktop.cli run

# List registered apps
uv run python -m desktop.cli list-apps

# Print today's totals
uv run python -m desktop.cli today
```

## Tests

```powershell
uv run pytest
```

DB-layer tests pass on any OS. Tracker/CLI require Windows.
```

- [ ] **Step 5: Create placeholder files**

Create these as empty files (just `New-Item` works):
- `desktop/src/desktop/__init__.py`
- `desktop/src/desktop/migrations/__init__.py`
- `desktop/tests/__init__.py`
- `desktop/data/.gitkeep`

- [ ] **Step 6: Bootstrap the venv**

Run from `desktop/`:
```powershell
uv sync
```

Expected: uv resolves and installs `pywin32`, `psutil`, `pytest`. Creates `.venv/` and `uv.lock`. No errors.

- [ ] **Step 7: Verify Python version**

Run from `desktop/`:
```powershell
uv run python --version
```

Expected: `Python 3.12.x` (any minor version OK).

- [ ] **Step 8: Verify pytest can run (no tests yet)**

Run from `desktop/`:
```powershell
uv run pytest
```

Expected: `no tests ran in 0.XXs` (no failure, just nothing to run yet).

---

## Task 2: DB connection + migration system (TDD)

**Files:**
- Create: `desktop/src/desktop/migrations/001_initial.sql`
- Create: `desktop/src/desktop/db.py`
- Create: `desktop/tests/conftest.py`
- Create: `desktop/tests/test_db.py`

- [ ] **Step 1: Write the initial migration SQL**

Create `desktop/src/desktop/migrations/001_initial.sql`:
```sql
CREATE TABLE apps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_name TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app_id INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT NOT NULL,
    duration_seconds INTEGER NOT NULL,
    date TEXT NOT NULL,
    FOREIGN KEY(app_id) REFERENCES apps(id)
);

CREATE INDEX idx_sessions_date ON sessions(date);
CREATE INDEX idx_sessions_app_id ON sessions(app_id);
```

- [ ] **Step 2: Write the test file FIRST (TDD)**

Create `desktop/tests/test_db.py`:
```python
import sqlite3

from desktop.db import run_migrations


def test_run_migrations_creates_all_tables():
    conn = sqlite3.connect(":memory:")
    run_migrations(conn)
    tables = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    assert "apps" in tables
    assert "sessions" in tables
    assert "schema_migrations" in tables


def test_run_migrations_is_idempotent():
    conn = sqlite3.connect(":memory:")
    run_migrations(conn)
    # Should not raise on second call
    run_migrations(conn)
    # And should NOT duplicate version rows
    count = conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
    assert count == 1  # Only 001_initial


def test_run_migrations_records_applied_versions():
    conn = sqlite3.connect(":memory:")
    run_migrations(conn)
    rows = conn.execute(
        "SELECT version FROM schema_migrations ORDER BY version"
    ).fetchall()
    assert rows == [(1,)]
```

- [ ] **Step 3: Write conftest.py (shared fixture)**

Create `desktop/tests/conftest.py`:
```python
import sqlite3

import pytest

from desktop.db import run_migrations


@pytest.fixture
def db():
    """In-memory SQLite with migrations applied and FKs enforced.
    Fresh per test; closed after."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    run_migrations(conn)
    yield conn
    conn.close()
```

- [ ] **Step 4: Run tests — expect ImportError (no db module yet)**

Run from `desktop/`:
```powershell
uv run pytest tests/test_db.py -v
```

Expected: tests fail with `ModuleNotFoundError: No module named 'desktop.db'` or similar.

- [ ] **Step 5: Write `desktop/src/desktop/db.py`**

```python
"""SQLite connection helper + numbered SQL migration runner."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def connect(db_path: Path | str) -> sqlite3.Connection:
    """Open a connection, enable FKs, run pending migrations, return conn."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    run_migrations(conn)
    return conn


def run_migrations(conn: sqlite3.Connection) -> None:
    """Create schema_migrations if missing, then apply any *.sql in
    `migrations/` whose numeric prefix is not yet recorded. Idempotent."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL
        )
        """
    )
    applied = {
        row[0] for row in conn.execute("SELECT version FROM schema_migrations")
    }
    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    for file in files:
        version = int(file.stem.split("_", 1)[0])
        if version in applied:
            continue
        conn.executescript(file.read_text(encoding="utf-8"))
        conn.execute(
            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
            (version, datetime.now(timezone.utc).isoformat()),
        )
    conn.commit()
```

- [ ] **Step 6: Run tests — expect PASS**

Run from `desktop/`:
```powershell
uv run pytest tests/test_db.py -v
```

Expected: 3 passed.

---

## Task 3: Apps repository (TDD)

**Files:**
- Create: `desktop/src/desktop/repositories.py` (apps section)
- Create: `desktop/tests/test_repositories.py` (apps tests)

- [ ] **Step 1: Write the failing tests**

Create `desktop/tests/test_repositories.py`:
```python
from datetime import datetime, timezone

import pytest

from desktop.repositories import (
    add_app,
    get_app_by_id,
    get_app_by_process_name,
    list_active_apps,
)


def test_add_app_returns_id_and_persists(db):
    app_id = add_app(db, process_name="notepad.exe", display_name="Notepad")
    assert isinstance(app_id, int)
    assert app_id > 0
    app = get_app_by_id(db, app_id)
    assert app is not None
    assert app.process_name == "notepad.exe"
    assert app.display_name == "Notepad"
    assert app.is_active is True


def test_add_app_normalizes_process_name_to_lowercase(db):
    app_id = add_app(db, process_name="NOTEPAD.EXE", display_name="Notepad")
    app = get_app_by_id(db, app_id)
    assert app.process_name == "notepad.exe"


def test_add_app_duplicate_process_name_raises(db):
    add_app(db, process_name="notepad.exe", display_name="Notepad")
    with pytest.raises(Exception):  # sqlite3.IntegrityError
        add_app(db, process_name="notepad.exe", display_name="Notepad 2")


def test_list_active_apps_excludes_inactive(db):
    a = add_app(db, process_name="notepad.exe", display_name="Notepad")
    b = add_app(db, process_name="chrome.exe", display_name="Chrome")
    db.execute("UPDATE apps SET is_active = 0 WHERE id = ?", (b,))
    db.commit()
    actives = list_active_apps(db)
    ids = {app.id for app in actives}
    assert a in ids
    assert b not in ids


def test_get_app_by_process_name_is_case_insensitive(db):
    add_app(db, process_name="chrome.exe", display_name="Chrome")
    found = get_app_by_process_name(db, "CHROME.EXE")
    assert found is not None
    assert found.process_name == "chrome.exe"
```

- [ ] **Step 2: Run tests — expect ImportError**

Run from `desktop/`:
```powershell
uv run pytest tests/test_repositories.py -v
```

Expected: tests fail with `ModuleNotFoundError: No module named 'desktop.repositories'`.

- [ ] **Step 3: Write `desktop/src/desktop/repositories.py` (apps portion)**

```python
"""Repository functions over an open sqlite3.Connection. Stateless."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class App:
    id: int
    process_name: str
    display_name: str
    is_active: bool
    created_at: str  # ISO 8601 UTC


def add_app(conn: sqlite3.Connection, process_name: str, display_name: str) -> int:
    """Insert a new app. Returns the new id. Raises IntegrityError on duplicate process_name.
    process_name is normalized to lowercase."""
    normalized = process_name.lower()
    now = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        "INSERT INTO apps (process_name, display_name, is_active, created_at) "
        "VALUES (?, ?, 1, ?)",
        (normalized, display_name, now),
    )
    conn.commit()
    return cur.lastrowid


def get_app_by_id(conn: sqlite3.Connection, app_id: int) -> App | None:
    row = conn.execute(
        "SELECT id, process_name, display_name, is_active, created_at "
        "FROM apps WHERE id = ?",
        (app_id,),
    ).fetchone()
    return _row_to_app(row) if row else None


def get_app_by_process_name(conn: sqlite3.Connection, process_name: str) -> App | None:
    """Case-insensitive lookup by process_name."""
    row = conn.execute(
        "SELECT id, process_name, display_name, is_active, created_at "
        "FROM apps WHERE process_name = ?",
        (process_name.lower(),),
    ).fetchone()
    return _row_to_app(row) if row else None


def list_active_apps(conn: sqlite3.Connection) -> list[App]:
    rows = conn.execute(
        "SELECT id, process_name, display_name, is_active, created_at "
        "FROM apps WHERE is_active = 1 ORDER BY display_name"
    ).fetchall()
    return [_row_to_app(r) for r in rows]


def _row_to_app(row: sqlite3.Row) -> App:
    return App(
        id=row["id"],
        process_name=row["process_name"],
        display_name=row["display_name"],
        is_active=bool(row["is_active"]),
        created_at=row["created_at"],
    )
```

- [ ] **Step 4: Run tests — expect PASS**

Run from `desktop/`:
```powershell
uv run pytest tests/test_repositories.py -v
```

Expected: 5 passed (the apps tests). The full test file will grow in Task 4.

---

## Task 4: Sessions repository (TDD)

**Files:**
- Modify: `desktop/src/desktop/repositories.py` (append sessions section)
- Modify: `desktop/tests/test_repositories.py` (append sessions tests)

- [ ] **Step 1: Append failing tests**

Add to the end of `desktop/tests/test_repositories.py`:
```python
from datetime import timedelta

from desktop.repositories import (
    insert_session,
    list_sessions_by_date,
    total_seconds_by_date,
)


def test_insert_session_computes_duration_correctly(db):
    app_id = add_app(db, process_name="notepad.exe", display_name="Notepad")
    started = datetime(2026, 5, 21, 14, 0, 0, tzinfo=timezone.utc)
    ended = started + timedelta(seconds=37)
    session_id = insert_session(
        db, app_id=app_id, started_at=started, ended_at=ended, local_date="2026-05-21"
    )
    assert session_id > 0
    sessions = list_sessions_by_date(db, "2026-05-21")
    assert len(sessions) == 1
    assert sessions[0].duration_seconds == 37


def test_insert_session_with_unknown_app_id_raises_fk_violation(db):
    started = datetime(2026, 5, 21, 14, 0, 0, tzinfo=timezone.utc)
    ended = started + timedelta(seconds=10)
    with pytest.raises(Exception):  # sqlite3.IntegrityError, FK
        insert_session(
            db, app_id=9999, started_at=started, ended_at=ended, local_date="2026-05-21"
        )


def test_list_sessions_by_date_filters_correctly(db):
    app_id = add_app(db, process_name="notepad.exe", display_name="Notepad")
    # One on the 20th, two on the 21st, one on the 22nd (local_date explicit)
    insert_session(
        db, app_id=app_id,
        started_at=datetime(2026, 5, 20, 14, 0, 0, tzinfo=timezone.utc),
        ended_at=datetime(2026, 5, 20, 14, 0, 10, tzinfo=timezone.utc),
        local_date="2026-05-20",
    )
    insert_session(
        db, app_id=app_id,
        started_at=datetime(2026, 5, 21, 9, 0, 0, tzinfo=timezone.utc),
        ended_at=datetime(2026, 5, 21, 9, 0, 20, tzinfo=timezone.utc),
        local_date="2026-05-21",
    )
    insert_session(
        db, app_id=app_id,
        started_at=datetime(2026, 5, 21, 15, 0, 0, tzinfo=timezone.utc),
        ended_at=datetime(2026, 5, 21, 15, 0, 30, tzinfo=timezone.utc),
        local_date="2026-05-21",
    )
    insert_session(
        db, app_id=app_id,
        started_at=datetime(2026, 5, 22, 10, 0, 0, tzinfo=timezone.utc),
        ended_at=datetime(2026, 5, 22, 10, 0, 5, tzinfo=timezone.utc),
        local_date="2026-05-22",
    )
    today_sessions = list_sessions_by_date(db, "2026-05-21")
    assert len(today_sessions) == 2


def test_total_seconds_by_date_sums_per_app(db):
    app_a = add_app(db, process_name="notepad.exe", display_name="Notepad")
    app_b = add_app(db, process_name="chrome.exe", display_name="Chrome")
    insert_session(
        db, app_id=app_a,
        started_at=datetime(2026, 5, 21, 9, 0, 0, tzinfo=timezone.utc),
        ended_at=datetime(2026, 5, 21, 9, 0, 30, tzinfo=timezone.utc),
        local_date="2026-05-21",
    )
    insert_session(
        db, app_id=app_a,
        started_at=datetime(2026, 5, 21, 10, 0, 0, tzinfo=timezone.utc),
        ended_at=datetime(2026, 5, 21, 10, 0, 20, tzinfo=timezone.utc),
        local_date="2026-05-21",
    )
    insert_session(
        db, app_id=app_b,
        started_at=datetime(2026, 5, 21, 11, 0, 0, tzinfo=timezone.utc),
        ended_at=datetime(2026, 5, 21, 11, 0, 15, tzinfo=timezone.utc),
        local_date="2026-05-21",
    )
    totals = total_seconds_by_date(db, "2026-05-21")
    assert totals[app_a] == 50  # 30 + 20
    assert totals[app_b] == 15
```

- [ ] **Step 2: Run tests — expect failure**

Run from `desktop/`:
```powershell
uv run pytest tests/test_repositories.py -v
```

Expected: 5 apps tests still pass; 4 new session tests fail with `ImportError` for `insert_session`.

- [ ] **Step 3: Append sessions code to `desktop/src/desktop/repositories.py`**

Add at end of the file:
```python
@dataclass(frozen=True)
class Session:
    id: int
    app_id: int
    started_at: str  # ISO 8601 UTC
    ended_at: str  # ISO 8601 UTC
    duration_seconds: int
    date: str  # YYYY-MM-DD (local TZ)


def insert_session(
    conn: sqlite3.Connection,
    app_id: int,
    started_at: datetime,
    ended_at: datetime,
    local_date: str | None = None,
) -> int:
    """Insert a session row.

    Args:
        local_date: YYYY-MM-DD string used as the grouping key. If None,
            computed from started_at converted to the system's local timezone.
            Tests should pass this explicitly to stay timezone-independent;
            production code (Tracker) leaves it None.
    """
    duration = int((ended_at - started_at).total_seconds())
    if local_date is None:
        local_date = started_at.astimezone().date().isoformat()
    cur = conn.execute(
        "INSERT INTO sessions (app_id, started_at, ended_at, duration_seconds, date) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            app_id,
            started_at.isoformat(),
            ended_at.isoformat(),
            duration,
            local_date,
        ),
    )
    conn.commit()
    return cur.lastrowid


def list_sessions_by_date(conn: sqlite3.Connection, date: str) -> list[Session]:
    """date is YYYY-MM-DD (local TZ)."""
    rows = conn.execute(
        "SELECT id, app_id, started_at, ended_at, duration_seconds, date "
        "FROM sessions WHERE date = ? ORDER BY started_at",
        (date,),
    ).fetchall()
    return [_row_to_session(r) for r in rows]


def total_seconds_by_date(conn: sqlite3.Connection, date: str) -> dict[int, int]:
    """Returns {app_id: total_seconds} for the given local date."""
    rows = conn.execute(
        "SELECT app_id, SUM(duration_seconds) AS total "
        "FROM sessions WHERE date = ? GROUP BY app_id",
        (date,),
    ).fetchall()
    return {row["app_id"]: row["total"] for row in rows}


def _row_to_session(row: sqlite3.Row) -> Session:
    return Session(
        id=row["id"],
        app_id=row["app_id"],
        started_at=row["started_at"],
        ended_at=row["ended_at"],
        duration_seconds=row["duration_seconds"],
        date=row["date"],
    )
```

- [ ] **Step 4: Run tests — expect ALL pass**

Run from `desktop/`:
```powershell
uv run pytest -v
```

Expected: 12 passed (3 db + 5 apps + 4 sessions).

---

## Task 5: Windows API wrappers

**Files:**
- Create: `desktop/src/desktop/windows_api.py`

No tests for this module — it's a thin wrapper over OS calls; correctness is validated by the manual DoD scenarios in Task 8.

- [ ] **Step 1: Write the module**

Create `desktop/src/desktop/windows_api.py`:
```python
"""Thin wrappers around pywin32 + psutil for the foreground-window query
and the running-process listing. Windows-only."""

from __future__ import annotations

from dataclasses import dataclass

import psutil
import win32gui
import win32process


@dataclass(frozen=True)
class ActiveWindow:
    process_name: str  # normalized lowercase, e.g. "chrome.exe"
    window_title: str  # raw title, e.g. "GitHub — Mozilla Firefox"
    pid: int


def get_active_window() -> ActiveWindow | None:
    """Return info about the current foreground window, or None if it cannot
    be determined (e.g., lock screen, desktop)."""
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        return None
    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if not pid:
            return None
        proc = psutil.Process(pid)
        process_name = proc.name().lower()
        window_title = win32gui.GetWindowText(hwnd) or ""
        return ActiveWindow(process_name=process_name, window_title=window_title, pid=pid)
    except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
        return None


def list_running_processes() -> list[tuple[str, str]]:
    """Return a deduplicated, sorted list of (process_name, display_name).
    process_name is lowercase. display_name is the original casing (e.g.,
    'Code.exe' becomes display 'Code.exe', process 'code.exe').
    Used by the `register` CLI."""
    seen: dict[str, str] = {}
    for proc in psutil.process_iter(["name"]):
        try:
            name = proc.info["name"]
            if not name:
                continue
            key = name.lower()
            if key not in seen:
                seen[key] = name  # preserve first-seen casing as display
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return sorted(seen.items())  # [("chrome.exe", "Chrome.exe"), ...]
```

- [ ] **Step 2: Smoke test (Windows only)**

Run from `desktop/`:
```powershell
uv run python -c "from desktop.windows_api import get_active_window; print(get_active_window())"
```

Expected: prints `ActiveWindow(process_name='WindowsTerminal.exe', window_title='...', pid=...)` or similar (depending on which window is foreground — likely your terminal). NOT `None`.

If you see `ImportError: DLL load failed`, pywin32 post-install step may be needed:
```powershell
uv run python -m pywin32_postinstall -install
```
(usually unnecessary with recent pywin32 versions).

- [ ] **Step 3: Smoke test process listing**

Run from `desktop/`:
```powershell
uv run python -c "from desktop.windows_api import list_running_processes; procs = list_running_processes(); print(f'{len(procs)} processes'); print(procs[:5])"
```

Expected: prints a count (e.g., `87 processes`) and the first 5 entries like `[('aggregatorhost.exe', 'AggregatorHost.exe'), ...]`. List should not be empty.

---

## Task 6: Tracker class

**Files:**
- Create: `desktop/src/desktop/tracker.py`

No automated tests — validated by manual DoD scenarios. The class is small and pure-Python except for the windows_api dep.

- [ ] **Step 1: Write the tracker**

Create `desktop/src/desktop/tracker.py`:
```python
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

from desktop.repositories import get_app_by_process_name, insert_session
from desktop.windows_api import get_active_window

MIN_SESSION_SECONDS = 1  # Drop sub-second blips (Alt-Tab noise)


class Tracker:
    def __init__(self, conn: sqlite3.Connection, poll_interval: float = 1.0):
        self.conn = conn
        self.poll_interval = poll_interval
        self.current_session: dict | None = None  # {"app_id": int, "started_at": datetime}
        self._running = False

    def run(self) -> None:
        """Foreground call. Ctrl+C cleans up gracefully."""
        self._running = True
        print("트래커 시작. Ctrl+C로 종료.")
        try:
            while self._running:
                self._tick()
                time.sleep(self.poll_interval)
        except KeyboardInterrupt:
            self._end_current_session(reason="user_interrupt")
            print("\n트래커 종료")

    def _tick(self) -> None:
        now = datetime.now(timezone.utc)
        active = get_active_window()

        if active is None:
            self._end_current_session(reason="no_active_window")
            return

        app = get_app_by_process_name(self.conn, active.process_name)
        if app is None or not app.is_active:
            self._end_current_session(reason="not_tracked")
            return

        if self.current_session and self.current_session["app_id"] == app.id:
            return  # Same app, keep going

        self._end_current_session(reason="app_switch")
        self.current_session = {"app_id": app.id, "started_at": now}
        print(f"[{now.isoformat()}] 추적 시작: {app.display_name}")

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
            print(
                f"[{now.isoformat()}] 세션 종료: "
                f"app_id={self.current_session['app_id']} "
                f"duration={duration}s ({reason})"
            )
        self.current_session = None
```

- [ ] **Step 2: Verify module imports cleanly (Windows)**

Run from `desktop/`:
```powershell
uv run python -c "from desktop.tracker import Tracker; print('ok')"
```

Expected: prints `ok`. No import errors.

---

## Task 7: CLI dispatcher

**Files:**
- Create: `desktop/src/desktop/cli.py`

- [ ] **Step 1: Write the CLI**

Create `desktop/src/desktop/cli.py`:
```python
"""Subcommand dispatcher for the desktop tracker.

Usage:
    uv run python -m desktop.cli register
    uv run python -m desktop.cli run
    uv run python -m desktop.cli list-apps
    uv run python -m desktop.cli today
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from desktop.db import connect
from desktop.repositories import (
    add_app,
    list_active_apps,
    total_seconds_by_date,
    get_app_by_id,
)
from desktop.tracker import Tracker

DEFAULT_DB_PATH = Path(__file__).parent.parent.parent / "data" / "tracker.db"


def cmd_register(args: argparse.Namespace) -> int:
    from desktop.windows_api import list_running_processes

    processes = list_running_processes()
    if not processes:
        print("실행 중인 프로세스를 찾을 수 없습니다.")
        return 1

    for i, (proc_name, display) in enumerate(processes, 1):
        print(f"{i:4}. {proc_name:30}  ({display})")

    raw = input(
        "\n등록할 번호 (콤마로 여러 개, 빈 값이면 취소): "
    ).strip()
    if not raw:
        print("취소됨.")
        return 0

    try:
        indices = [int(x.strip()) for x in raw.split(",")]
    except ValueError:
        print("숫자만 입력하세요.")
        return 1

    conn = connect(DEFAULT_DB_PATH)
    try:
        for idx in indices:
            if not (1 <= idx <= len(processes)):
                print(f"범위를 벗어남: {idx}")
                continue
            proc_name, display = processes[idx - 1]
            try:
                add_app(conn, process_name=proc_name, display_name=display)
                print(f"등록됨: {proc_name} ({display})")
            except Exception as e:
                print(f"실패 ({proc_name}): {e}")
    finally:
        conn.close()
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    conn = connect(DEFAULT_DB_PATH)
    try:
        tracker = Tracker(conn)
        tracker.run()
    finally:
        conn.close()
    return 0


def cmd_list_apps(args: argparse.Namespace) -> int:
    conn = connect(DEFAULT_DB_PATH)
    try:
        apps = list_active_apps(conn)
        if not apps:
            print("등록된 앱이 없습니다.")
            return 0
        for app in apps:
            print(f"{app.id:4}  {app.process_name:30}  {app.display_name}")
    finally:
        conn.close()
    return 0


def cmd_today(args: argparse.Namespace) -> int:
    conn = connect(DEFAULT_DB_PATH)
    try:
        today_str = date.today().isoformat()
        totals = total_seconds_by_date(conn, today_str)
        if not totals:
            print(f"오늘({today_str}) 기록 없음.")
            return 0

        print(f"=== 오늘 사용 시간 ({today_str}) ===")
        for app_id, secs in sorted(totals.items(), key=lambda x: -x[1]):
            app = get_app_by_id(conn, app_id)
            name = app.display_name if app else f"app_id={app_id}"
            mins, ssecs = divmod(secs, 60)
            print(f"{name:30}  {mins:3}분 {ssecs:2}초")
    finally:
        conn.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="desktop.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("register", help="실행 중인 프로세스에서 추적할 앱 선택")
    sub.add_parser("run", help="트래커 시작 (Ctrl+C로 종료)")
    sub.add_parser("list-apps", help="등록된 앱 목록")
    sub.add_parser("today", help="오늘 사용 시간 요약")

    args = parser.parse_args(argv)

    handlers = {
        "register": cmd_register,
        "run": cmd_run,
        "list-apps": cmd_list_apps,
        "today": cmd_today,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: Verify CLI help works**

Run from `desktop/`:
```powershell
uv run python -m desktop.cli --help
```

Expected: argparse usage output listing the 4 subcommands.

- [ ] **Step 3: Verify subcommand routing (no Windows API call)**

Run from `desktop/`:
```powershell
uv run python -m desktop.cli list-apps
```

Expected: `data/tracker.db` is created (with all tables), then prints `등록된 앱이 없습니다.` (no apps registered yet).

Confirm DB was created:
```powershell
Test-Path data/tracker.db
```
Expected: `True`.

---

## Task 8: End-to-end verification (DoD)

All 8 spec scenarios must pass. This task is the Definition of Done.

**Prerequisite:** Tasks 1–7 complete. You are on a Windows machine.

- [ ] **Step 1: uv env bootstrap**

Run from `desktop/`:
```powershell
uv sync
uv run python --version
```

Expected: deps already installed (no-op or fast), Python prints `3.12.x`.

- [ ] **Step 2: Migrations auto-run**

Delete any stale DB to start fresh:
```powershell
Remove-Item data/tracker.db -ErrorAction SilentlyContinue
```

Then trigger a connect:
```powershell
uv run python -m desktop.cli list-apps
```

Verify the file and schema:
```powershell
Test-Path data/tracker.db
```

Optional schema dump (requires `sqlite3` CLI installed):
```powershell
sqlite3 data/tracker.db ".schema"
```
Expected schema includes `apps`, `sessions`, `schema_migrations` tables and 2 indexes.

- [ ] **Step 3: App registration flow**

Open Notepad and at least one other registerable app (e.g., `cmd.exe` Command Prompt) so they show up in the listing. Then:

```powershell
uv run python -m desktop.cli register
```

Find the row numbers for `notepad.exe` and `cmd.exe`, enter both comma-separated. Expected output: `등록됨: notepad.exe (Notepad.exe)` and similar for cmd.

Verify:
```powershell
uv run python -m desktop.cli list-apps
```

Expected: both apps listed with their ids.

- [ ] **Step 4: Single-app session recording**

With Notepad open:
```powershell
uv run python -m desktop.cli run
```

Immediately click into Notepad and stay there for ~30 seconds. Switch to a NON-registered app (e.g., Calculator if not registered, or your browser if not registered) — you should see a "세션 종료" line in the terminal. Press Ctrl+C in the terminal running `run`.

Verify DB contents:
```powershell
uv run python -c "import sqlite3; conn = sqlite3.connect('data/tracker.db'); rows = conn.execute('SELECT id, app_id, duration_seconds FROM sessions ORDER BY id').fetchall(); [print(r) for r in rows]"
```

Expected: at least one row whose `duration_seconds` is between 25 and 35 (allow some slack for human timing).

- [ ] **Step 5: App-switch session splitting**

Ensure both Notepad and cmd.exe are registered (from Step 3). Run the tracker again:
```powershell
uv run python -m desktop.cli run
```

Click rapidly between Notepad and cmd 4 times (Notepad ~10s → cmd ~10s → Notepad ~10s → cmd ~10s). Ctrl+C.

Verify:
```powershell
uv run python -c "import sqlite3; conn = sqlite3.connect('data/tracker.db'); rows = conn.execute('SELECT id, app_id, started_at, ended_at, duration_seconds FROM sessions ORDER BY id').fetchall(); [print(r) for r in rows]"
```

Expected: 4 NEW rows (in addition to Step 4's row), alternating between Notepad's app_id and cmd's app_id, in chronological order, with `started_at`/`ended_at` not overlapping.

- [ ] **Step 6: Unregistered apps ignored**

Run tracker again:
```powershell
uv run python -m desktop.cli run
```

Open Calculator (or any app NOT in your registered list). Use it for 15 seconds. Ctrl+C.

Verify NO new session row was added for Calculator's process name:
```powershell
uv run python -c "import sqlite3; conn = sqlite3.connect('data/tracker.db'); rows = conn.execute('SELECT s.id, a.process_name FROM sessions s JOIN apps a ON s.app_id = a.id ORDER BY s.id DESC LIMIT 5').fetchall(); [print(r) for r in rows]"
```

Expected: no row for `calc.exe` (or whatever you opened). Only previously-registered apps.

- [ ] **Step 7: `today` command works**

```powershell
uv run python -m desktop.cli today
```

Expected: header `=== 오늘 사용 시간 (YYYY-MM-DD) ===` followed by per-app totals matching the sessions from Steps 4–6. Sorted by descending time. Format like `Notepad.exe                       1분 23초`.

- [ ] **Step 8: pytest passes**

Run from `desktop/`:
```powershell
uv run pytest -v
```

Expected: 12 passed (3 db tests + 5 apps tests + 4 sessions tests), 0 failures.

---

## Out of Scope (recorded for follow-up phases)

Per the spec's "Out of scope" and "Follow-up work" sections, the NEXT spec/plan after Phase 1a is **Phase 1b**:

- PySide6 main window (sidebar + content area)
- Dashboard view (today's total usage display)
- Tray icon (replace `run` command with always-on background)
- App registration GUI (replace the `register` CLI)
- Maintain DB/repositories/tracker as-is (the layered design lets the GUI just import them)

Other phases follow the parent plan (`ai-time-tracker-plan.md`): Phase 2 stats + charts + midnight split, Phase 3 idle/hotkey/categories/browser, Phase 4 goals/notifications/pomodoro, Phase 5 reports/export/build.
