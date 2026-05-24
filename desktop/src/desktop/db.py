"""SQLite connection helper + numbered SQL migration runner.

Migration files MUST:
- Be named `NNN_*.sql` where NNN is a 3+ digit zero-padded version number
- Wrap their statements in BEGIN; ... COMMIT;
- Insert their own row into schema_migrations as the last statement before COMMIT
This makes each migration atomic.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
MIGRATION_FILENAME_PATTERN = re.compile(r"^(\d+)_[a-zA-Z0-9_]+\.sql$")


def connect(db_path: Path | str) -> sqlite3.Connection:
    """Open a connection, enable FKs, run pending migrations, return conn."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    run_migrations(conn)
    return conn


def run_migrations(conn: sqlite3.Connection) -> None:
    """Apply any *.sql in `migrations/` whose numeric prefix is not yet recorded.

    Each migration file is responsible for its own atomicity (BEGIN/COMMIT)
    and for inserting its row into schema_migrations.

    Idempotent. Raises RuntimeError if a file in `migrations/` does not match
    the required `NNN_*.sql` naming pattern.
    """
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL
        )
        """
    )
    conn.commit()

    applied = {
        row[0] for row in conn.execute("SELECT version FROM schema_migrations")
    }

    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    for file in files:
        match = MIGRATION_FILENAME_PATTERN.match(file.name)
        if not match:
            raise RuntimeError(
                f"Invalid migration filename: {file.name!r}. "
                f"Expected pattern NNN_description.sql (e.g. 001_initial.sql)."
            )
        version = int(match.group(1))
        if version in applied:
            continue
        conn.executescript(file.read_text(encoding="utf-8"))
