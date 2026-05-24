"""QThread wrapper around the existing Tracker. Forwards on_tick into Qt
signals on the GUI thread."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal

from desktop.tracker import Tracker


class TrackerWorker(QObject):
    """Lives in its own QThread. Owns the sqlite connection for tracker writes."""

    # Emitted on every tick: (app_id_or_none, is_paused).
    tick = Signal(object, bool)

    def __init__(self, db_path: Path):
        super().__init__()
        self._db_path = db_path
        self._tracker: Tracker | None = None

    def start_loop(self) -> None:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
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


def make_worker_thread(db_path: Path) -> tuple[QThread, TrackerWorker]:
    thread = QThread()
    worker = TrackerWorker(db_path)
    worker.moveToThread(thread)
    thread.started.connect(worker.start_loop)
    return thread, worker
