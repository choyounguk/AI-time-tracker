# Desktop App — Phase 1a Design (Headless Tracker Foundation)

**Date:** 2026-05-21
**Project:** AI Time Tracker — Desktop App
**Status:** Approved (pending user review of written spec)
**Parent plan:** `ai-time-tracker-plan.md` (Phase 1 sliced into 1a + 1b)

## Context

The user has decided to build the actual time tracker as a **standalone Windows desktop application** (Python + PySide6), separate from the existing Next.js marketing/info site at `my-app/`. The web app stays as a download/info page (its "Get Started" CTA will eventually link to a download). The desktop app does NOT sync with the web app and has NO login — it is 100% local per the parent plan.

The parent planning document (`ai-time-tracker-plan.md`, v1.1) covers 6 phases spanning 5-8 weeks. This spec covers **Phase 1a only**, which is half of Phase 1 (MVP). Phase 1b (GUI) gets its own spec.

## Goal

Build a console-only ("headless") tracker that:
1. Lets the user register apps to a SQLite whitelist via CLI
2. Runs a polling loop that detects the active window every 1 second
3. Records a session row when the user switches to a different registered app
4. Provides a simple CLI to inspect today's totals (manual verification aid)

**Success criterion (Definition of Done #4):** "Run the tracker, open Notepad for ~30 seconds, switch away, Ctrl+C — the `sessions` table has exactly one row with `duration_seconds ≈ 30` for Notepad."

## Scope

**In scope (Phase 1a):**
- New `desktop/` folder in the existing repo, alongside `my-app/`
- uv-managed Python 3.12 project (`pyproject.toml`)
- SQLite database with `apps` and `sessions` tables
- Numbered-SQL migration system (no Alembic)
- Active-window polling via `pywin32` + `psutil`
- Session save logic (start on app switch, end on switch/exit)
- CLI commands: `register`, `run`, `list-apps`, `today`
- pytest setup + DB-layer unit tests (~10 tests)

**Out of scope (other phases per parent plan):**
- ❌ GUI (PySide6 main window, tray icon) — **Phase 1b**
- ❌ Categories table + auto-categorization — **Phase 3**
- ❌ Idle detection, hotkey-based pause — **Phase 3**
- ❌ Browser domain parsing — **Phase 3**
- ❌ Midnight auto-split — **Phase 2** (Phase 1a manual tests rarely cross midnight)
- ❌ Goals / limits / notifications — **Phase 4**
- ❌ Pomodoro — **Phase 4**
- ❌ Reports, CSV/PDF export — **Phase 5**
- ❌ Auto-start on boot, `%APPDATA%` install location — **Phase 5** (dev uses `desktop/data/tracker.db`)
- ❌ Build / installer — **Phase 5**

## Architecture

### Repo layout

```
Time-tracker-with-ai/
├── my-app/                          # existing Next.js web app (unchanged)
├── desktop/                         # NEW
│   ├── pyproject.toml
│   ├── README.md
│   ├── .gitignore                   # ignore data/ and .venv
│   ├── src/
│   │   └── desktop/
│   │       ├── __init__.py
│   │       ├── db.py                # SQLite connection + migration runner
│   │       ├── repositories.py      # apps/sessions CRUD functions
│   │       ├── tracker.py           # main polling loop (class Tracker)
│   │       ├── windows_api.py       # pywin32 / psutil wrappers
│   │       ├── cli.py               # argparse-based dispatcher
│   │       └── migrations/
│   │           └── 001_initial.sql
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py              # in-memory DB pytest fixture
│   │   ├── test_db.py
│   │   └── test_repositories.py
│   └── data/                        # runtime DB location (git-ignored)
└── docs/superpowers/                # specs + plans shared with web app
```

**Why `src/` layout:** Python best practice — prevents accidentally importing the package from the project root before it's properly installed; makes editable installs (`uv pip install -e .`) clearer.

**CLI invocation:** `cd desktop && uv run python -m desktop.cli <command>`. No installed entry-point script needed for Phase 1a; module invocation is sufficient.

### Toolchain

| Concern | Choice |
|---|---|
| Python | 3.12 |
| Package / venv manager | uv (`uv sync`, `uv run`) |
| DB driver | `sqlite3` (Python stdlib) — NOT SQLAlchemy |
| Migrations | numbered `*.sql` files + ~30-line custom runner |
| Active window | `pywin32` (`win32gui`, `win32process`) |
| Process info | `psutil` |
| Test framework | `pytest` |
| CLI | `argparse` (stdlib) — NOT click/typer |

**Rationale:** All choices favor stdlib or single-purpose libraries to minimize dependencies for a learning-friendly first-cut project. SQLAlchemy/click/Alembic are easy to add later if the scope grows.

### Module responsibilities

| Module | Responsibility | What it depends on |
|---|---|---|
| `db.py` | Open SQLite connection, set `PRAGMA foreign_keys = ON`, run pending migrations on connect | `sqlite3`, filesystem |
| `repositories.py` | Pure data functions over an open `sqlite3.Connection` — no global state | `db.py` types |
| `windows_api.py` | Get current foreground window's process name + title; list running processes (for `register`) | `pywin32`, `psutil` |
| `tracker.py` | The `Tracker` class with the polling loop and session state machine | `db.py`, `repositories.py`, `windows_api.py` |
| `cli.py` | argparse dispatcher routing `register` / `run` / `list-apps` / `today` to functions that open a DB connection and call repositories or tracker | All of the above |
| `migrations/001_initial.sql` | Initial schema | (executed by `db.py`) |

This layering means a developer can read any single file and understand its job without holding the whole system in mind. `windows_api.py` isolation makes it easy to swap or stub for testing — though we deliberately are not unit-testing the tracker in Phase 1a.

## DB schema

### Migration system

`db.py` defines `run_migrations(conn)`:
1. Creates `schema_migrations(version INTEGER PK, applied_at TEXT NOT NULL)` if missing
2. Reads the set of applied versions
3. Globs `migrations/*.sql`, parses the leading integer from each filename (e.g., `001_initial.sql` → `1`)
4. Sorts ascending, skips already-applied, executes via `conn.executescript`
5. Records each applied version with `applied_at = datetime.utcnow().isoformat()`
6. Commits

Idempotent: calling `run_migrations` twice is a no-op the second time. The `db.connect()` factory calls this automatically.

### `001_initial.sql`

```sql
-- Whitelist of tracked apps
CREATE TABLE apps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_name TEXT NOT NULL UNIQUE,    -- normalized lowercase, e.g. "chrome.exe"
    display_name TEXT NOT NULL,           -- user-visible name, e.g. "Chrome"
    is_active INTEGER NOT NULL DEFAULT 1, -- 1 = tracked, 0 = paused (no row deletion)
    created_at TEXT NOT NULL              -- ISO 8601 UTC
);

-- Usage sessions
CREATE TABLE sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app_id INTEGER NOT NULL,
    started_at TEXT NOT NULL,             -- ISO 8601 UTC
    ended_at TEXT NOT NULL,               -- ISO 8601 UTC
    duration_seconds INTEGER NOT NULL,    -- pre-computed for fast SUM
    date TEXT NOT NULL,                   -- YYYY-MM-DD in LOCAL timezone (daily grouping key)
    FOREIGN KEY(app_id) REFERENCES apps(id)
);

CREATE INDEX idx_sessions_date ON sessions(date);
CREATE INDEX idx_sessions_app_id ON sessions(app_id);
```

**Differences from parent plan v1.1 schema (Section 5):**

| Removed in 1a | Added back in |
|---|---|
| `categories` table | Phase 3 (categorization) |
| `apps.category_id`, `apps.exe_path`, `apps.nickname`, `apps.icon_path`, `apps.is_browser` | Phase 3 (categorization) and Phase 1b (icons) via ALTER TABLE |
| `sessions.domain` | Phase 3 (browser parsing) |
| `goals`, `pomodoro_sessions`, `settings`, `insights_cache` | Each in their respective phase, with their own migration |

**Differences from parent plan v1.1 schema (added/changed):**

| Change | Reason |
|---|---|
| `apps.process_name UNIQUE` | Prevent double-registration of the same process |
| `apps.is_active` defaults to 1 NOT NULL | Always have a value, no NULL ambiguity |
| `sessions.duration_seconds` is NOT NULL (parent had `DEFAULT 0`) | Sessions are inserted on close, so duration is always known |
| `sessions.ended_at` is NOT NULL (parent allowed NULL) | Same reason — we insert on close |

**Timezone policy:**
- `started_at`, `ended_at`, `created_at`, `applied_at` → ISO 8601 UTC (e.g. `2026-05-21T14:30:00Z`)
- `date` → local-timezone `YYYY-MM-DD` (the user asking "how long did I use Chrome today?" expects local-day boundaries)

### Repository functions (`repositories.py`)

Pure functions, no classes, take an open `conn` as the first arg:

```python
@dataclass
class App:
    id: int
    process_name: str
    display_name: str
    is_active: bool
    created_at: datetime

@dataclass
class Session:
    id: int
    app_id: int
    started_at: datetime
    ended_at: datetime
    duration_seconds: int
    date: str  # YYYY-MM-DD

def add_app(conn, process_name: str, display_name: str) -> int: ...
def list_active_apps(conn) -> list[App]: ...
def get_app_by_id(conn, app_id: int) -> App | None: ...
def get_app_by_process_name(conn, process_name: str) -> App | None: ...
def insert_session(conn, app_id: int, started_at: datetime, ended_at: datetime, local_date: str | None = None) -> int: ...
    # local_date is YYYY-MM-DD; if None, computed from started_at in system local TZ.
    # Tests pass it explicitly to be timezone-independent; production omits it.
def list_sessions_by_date(conn, date: str) -> list[Session]: ...
def total_seconds_by_date(conn, date: str) -> dict[int, int]:  # app_id → seconds
```

`process_name` is normalized to lowercase on insert and lookup so case differences don't matter.

`insert_session` computes `duration_seconds` from start/end (we don't trust callers to pre-compute it).

## Tracker logic

### State machine

The `Tracker` class holds one piece of state: `current_session: dict | None` containing `app_id` and `started_at` (in-memory only; not persisted between runs).

**Decision table (each tick):**

| Active window | Process registered & active | Same as current session? | Action |
|---|---|---|---|
| None (lock screen, etc.) | — | — | End current session if any |
| Got window | No (or `is_active=0`) | — | End current session if any |
| Got window | Yes | Yes | Do nothing (extend session) |
| Got window | Yes | No (or no current) | End current if any; start new session |

**Session close conditions** (whenever `_end_current_session` is called):
- Compute `duration = now - started_at`
- If `duration >= 1 second`, insert row; otherwise discard (filters Alt-Tab noise)
- Clear `current_session`

**Loop termination:** `KeyboardInterrupt` from Ctrl+C → close current session → exit. No SIGTERM handler in Phase 1a (Windows desktops rarely signal cleanly; Ctrl+C in foreground is sufficient).

### What's deliberately NOT in the tracker for Phase 1a

| Behavior | When added |
|---|---|
| Midnight auto-split | Phase 2 |
| Idle detection (no keyboard/mouse for N min) | Phase 3 |
| Global hotkey pause | Phase 3 |
| Browser domain extraction | Phase 3 |
| Goal/limit threshold notifications | Phase 4 |
| Logging to file (currently `print` to stdout) | Phase 4 |
| Crash recovery (open session lost on crash) | Phase 5 |
| Single-instance lock | Phase 5 |

## CLI commands

`cli.py` uses argparse with subcommands. All commands open a connection via `db.connect()` (which auto-runs migrations).

| Command | Purpose | UX |
|---|---|---|
| `register` | Whitelist an app | Print numbered list of unique running processes; user types comma-separated indices; inserts each into `apps` |
| `run` | Start tracker | Print "Tracking. Ctrl+C to stop", then enter `Tracker.run()`; prints `[time] 추적 시작: X` / `[time] 세션 종료: app_id=X duration=Ys (reason)` on transitions |
| `list-apps` | Show whitelist | Print `id  process_name  display_name  [paused]` |
| `today` | Aggregate today's usage | Group sessions by `app_id`, sum `duration_seconds`, sort desc, print `display_name  Xm Ys` |

All output is plain text, Korean labels where they're user-facing (e.g., "추적 시작", "세션 종료"). Diagnostic detail like `app_id=42 duration=37s (app_switch)` stays in English for grep-ability.

## Testing strategy

**pytest, DB layer only.** Tracker and Windows API code are validated by the manual Definition-of-Done scenarios (see below).

### Fixture (`tests/conftest.py`)

```python
@pytest.fixture
def db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    run_migrations(conn)
    yield conn
    conn.close()
```

In-memory DB → fast, isolated per test.

### Test list (~10 cases)

**`tests/test_db.py`:**
- `test_run_migrations_creates_tables` — apps, sessions, schema_migrations all present
- `test_run_migrations_idempotent` — calling twice doesn't error or duplicate work
- `test_run_migrations_records_applied_versions` — schema_migrations has the right rows

**`tests/test_repositories.py`:**
- `test_add_app_returns_id_and_persists`
- `test_add_app_duplicate_process_name_raises_integrity_error`
- `test_add_app_normalizes_process_name_to_lowercase`
- `test_list_active_apps_excludes_inactive`
- `test_get_app_by_process_name_case_insensitive`
- `test_insert_session_computes_duration_correctly`
- `test_insert_session_with_unknown_app_id_raises_fk_violation` (requires PRAGMA foreign_keys = ON)
- `test_list_sessions_by_date_filters_correctly`
- `test_total_seconds_by_date_sums_per_app`

These tests do not require Windows — they pass on macOS / Linux / CI.

## Verification (Definition of Done)

All 8 must pass:

1. **uv env bootstraps** — `cd desktop && uv sync && uv run python --version` prints `Python 3.12.x` and no error
2. **Migrations auto-run on first connect** — first CLI invocation creates `data/tracker.db` with `apps`, `sessions`, `schema_migrations` tables (verify via `sqlite3 data/tracker.db ".schema"` or any SQLite GUI)
3. **App registration flow** — `uv run python -m desktop.cli register` prints running processes, user types `1,3` (or whatever), then `uv run python -m desktop.cli list-apps` shows the chosen apps
4. **Single-app session recording** — with Notepad open and registered, run `run`, leave Notepad foreground for ~30 s, switch to a different (unregistered) app, observe console "세션 종료" log; query `data/tracker.db` and confirm one `sessions` row with `duration_seconds` between 25 and 35 for Notepad's app_id
5. **App-switch session splitting** — register Notepad + cmd.exe, run `run`, alternate Notepad → cmd → Notepad → cmd, Ctrl+C, query sessions: expect 4 rows in correct order with non-overlapping `started_at`/`ended_at`
6. **Unregistered apps ignored** — switch to Calculator (not registered), no new session row created
7. **`today` command works** — after the above, `uv run python -m desktop.cli today` prints per-app totals matching the sessions rows
8. **`uv run pytest`** — all ~10 tests pass, 0 failures

## Assumptions and open questions

- **Windows-only runtime.** `windows_api.py` imports `pywin32`. On macOS/Linux the `run` and `register` commands will fail with import errors at startup. That's expected and intentional. DB-layer tests still pass on any OS.
- **No concurrency control.** Two simultaneous `run` invocations against the same DB will race. SQLite will serialize writes via its file lock; behavior is "the second writer fails or waits." Single-instance enforcement is a Phase 5 follow-up.
- **OneDrive sync of the dev DB.** The project lives on OneDrive. `data/tracker.db` will be sync'd to the cloud — fine for dev, but the file may be briefly locked by OneDrive during sync. If this becomes a problem, add `data/` to a OneDrive exclusion or move the dev DB outside OneDrive. Not addressed in Phase 1a; revisit if it bites.
- **Process-name normalization edge cases.** Windows process names are sometimes returned with different casings or path forms by `psutil` (e.g., `Code.exe` vs `code.exe`). We normalize to lowercase on both insert and lookup, so this should be safe. Confirmed during DoD #3-5.
- **No git.** The repo itself is not a git repository (it's a OneDrive folder). Implementation tasks won't include commit steps. If the user later runs `git init`, the existing `desktop/.gitignore` already covers the right exclusions.

## Follow-up work (deliberately deferred)

Already enumerated under "Out of scope" above. Each item gets its own brainstorm/spec/plan cycle when its parent phase begins.

The immediate next spec after Phase 1a is **Phase 1b** (PySide6 main window with today's usage display + tray icon + app-registration GUI that replaces the `register` CLI command).
