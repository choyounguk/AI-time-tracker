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
    """Insert a new app. Returns the new id. process_name is normalized to lowercase.

    If a row with the same process_name exists but was soft-deleted (is_active=0),
    reactivate it with the new display_name — sessions remain linked by id, so
    pre-deletion history is restored. If an active row already exists,
    raises IntegrityError (caller must check first)."""
    normalized = process_name.lower()
    existing = conn.execute(
        "SELECT id, is_active FROM apps WHERE process_name = ?", (normalized,)
    ).fetchone()
    if existing is not None and not existing["is_active"]:
        conn.execute(
            "UPDATE apps SET is_active = 1, display_name = ? WHERE id = ?",
            (display_name, existing["id"]),
        )
        conn.commit()
        return existing["id"]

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


def update_app_display_name(
    conn: sqlite3.Connection, app_id: int, display_name: str
) -> None:
    conn.execute(
        "UPDATE apps SET display_name = ? WHERE id = ?",
        (display_name, app_id),
    )
    conn.commit()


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


def total_seconds_by_app_in_range(
    conn: sqlite3.Connection,
    start_date: str | None,
    end_date: str | None,
) -> dict[int, int]:
    """{app_id: total_seconds} for active apps within [start_date, end_date]
    inclusive (local YYYY-MM-DD). When both bounds are None, sums all dates.
    Soft-deleted apps (is_active = 0) are excluded."""
    sql = (
        "SELECT s.app_id AS app_id, SUM(s.duration_seconds) AS total "
        "FROM sessions s JOIN apps a ON a.id = s.app_id "
        "WHERE a.is_active = 1 "
    )
    params: list[str] = []
    if start_date is not None and end_date is not None:
        sql += "AND s.date BETWEEN ? AND ? "
        params.extend([start_date, end_date])
    sql += "GROUP BY s.app_id"
    rows = conn.execute(sql, params).fetchall()
    return {row["app_id"]: row["total"] for row in rows}
