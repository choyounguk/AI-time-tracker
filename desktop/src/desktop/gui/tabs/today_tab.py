"""Shows today's running totals per registered app, updated each second."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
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
    quit_requested = Signal()

    def __init__(self, db_path: Path):
        super().__init__()
        self._db_path = db_path
        self._nickname: str = ""
        self._totals: dict[int, int] = {}
        self._active_app_id: int | None = None
        self._rows: dict[int, _AppRow] = {}
        self._empty_label: QLabel | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 0)
        layout.setSpacing(0)

        self.greet_label = QLabel()
        self.greet_label.setObjectName("greet")

        self.date_row = QHBoxLayout()
        self.date_label = QLabel(datetime.now().strftime("%Y-%m-%d (오늘)"))
        self.date_label.setObjectName("muted")
        self.status_label = QLabel("● 추적 대기 중")
        self.status_label.setObjectName("statusIdle")
        self.date_row.addWidget(self.date_label)
        self.date_row.addStretch()
        self.date_row.addWidget(self.status_label)

        self.list_container = QVBoxLayout()
        self.list_container.setSpacing(0)

        self.summary_label = QLabel("")
        self.summary_label.setObjectName("muted")
        self.quit_btn = QPushButton("전체 종료")
        self.quit_btn.setObjectName("navItem")
        self.quit_btn.setProperty("danger", True)
        self.quit_btn.setFlat(True)
        self.quit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.quit_btn.clicked.connect(self._confirm_quit)
        summary_frame = QFrame()
        summary_frame.setObjectName("footer")
        sf_layout = QHBoxLayout(summary_frame)
        sf_layout.setContentsMargins(20, 10, 20, 10)
        sf_layout.addWidget(self.summary_label)
        sf_layout.addStretch()
        sf_layout.addWidget(self.quit_btn)

        layout.addWidget(self.greet_label)
        layout.addSpacing(4)
        layout.addLayout(self.date_row)
        layout.addSpacing(10)
        layout.addLayout(self.list_container)
        layout.addStretch()
        layout.addWidget(summary_frame)

    def set_nickname(self, name: str) -> None:
        self._nickname = format_nickname(name)
        self.greet_label.setText(f"<b>{self._nickname}</b>님, 반갑습니다.")

    def _set_status(self, kind: str) -> None:
        """kind: 'paused' | 'tracking' | 'idle'"""
        text = {
            "paused": "⏸ 일시정지됨",
            "tracking": "● 추적 중",
            "idle": "● 추적 대기 중",
        }[kind]
        name = {
            "paused": "statusIdle",
            "tracking": "statusActive",
            "idle": "statusIdle",
        }[kind]
        self.status_label.setText(text)
        if self.status_label.objectName() != name:
            self.status_label.setObjectName(name)
            self.status_label.style().unpolish(self.status_label)
            self.status_label.style().polish(self.status_label)

    def set_paused(self, paused: bool) -> None:
        if paused:
            self._set_status("paused")

    def reload_apps(self) -> None:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        try:
            apps = list_active_apps(conn)
            today_str = datetime.now().date().isoformat()
            totals = total_seconds_by_date(conn, today_str)
        finally:
            conn.close()

        for row in self._rows.values():
            row.setParent(None)
        self._rows.clear()
        self._totals.clear()
        if self._empty_label is not None:
            self._empty_label.setParent(None)
            self._empty_label = None

        if not apps:
            empty = QLabel("추적할 앱을 추가해주세요 → '앱 추가' 탭")
            empty.setObjectName("muted")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.list_container.addWidget(empty)
            self._empty_label = empty
        else:
            for app in apps:
                row = _AppRow(app.display_name)
                self.list_container.addWidget(row)
                self._rows[app.id] = row
                self._totals[app.id] = totals.get(app.id, 0)
                row.set_seconds(self._totals[app.id])

        self._refresh_summary()

    def handle_tick(self, app_id, paused: bool) -> None:
        if self._active_app_id is not None and self._active_app_id in self._rows:
            self._rows[self._active_app_id].set_live(False)

        if paused:
            self._set_status("paused")
            self._active_app_id = None
        elif app_id is not None and app_id in self._rows:
            self._totals[app_id] = self._totals.get(app_id, 0) + 1
            self._rows[app_id].set_seconds(self._totals[app_id])
            self._rows[app_id].set_live(True)
            self._active_app_id = app_id
            self._set_status("tracking")
        else:
            self._active_app_id = None
            self._set_status("idle")

        self._refresh_summary()

    def _confirm_quit(self) -> None:
        ans = QMessageBox.question(
            self, "전체 종료", "앱을 완전히 종료하시겠습니까?\n추적도 함께 중단됩니다.",
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.quit_requested.emit()

    def _refresh_summary(self) -> None:
        total = sum(self._totals.values())
        count = len(self._rows)
        self.summary_label.setText(f"합계 {_format_hms(total)} · 등록된 앱 {count}개")


class _AppRow(QFrame):
    def __init__(self, display_name: str):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 10)
        self.name_label = QLabel(display_name)
        self.time_label = QLabel("0h 00m")
        self.time_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        layout.addWidget(self.name_label)
        layout.addStretch()
        layout.addWidget(self.time_label)

    def set_seconds(self, secs: int) -> None:
        self.time_label.setText(_format_hms(secs))

    def set_live(self, live: bool) -> None:
        self.time_label.setObjectName("liveTime" if live else "")
        self.time_label.style().unpolish(self.time_label)
        self.time_label.style().polish(self.time_label)
