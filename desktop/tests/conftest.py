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
