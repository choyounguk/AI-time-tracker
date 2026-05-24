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
