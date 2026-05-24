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
