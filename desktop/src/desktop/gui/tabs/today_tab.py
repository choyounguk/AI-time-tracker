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
    QProgressBar,
    QPushButton,
    QScrollArea,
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
        self._separators: list[QFrame] = []
        self._current_order: list[int] = []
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
        self.list_container.setContentsMargins(0, 0, 0, 0)
        list_wrapper = QWidget()
        list_wrapper.setObjectName("appListWrapper")
        list_wrapper.setLayout(self.list_container)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("appListScroll")
        self.scroll.setWidget(list_wrapper)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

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
        layout.addWidget(self.scroll, stretch=1)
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

        # Detach everything currently in list_container (rows, separators, empty label).
        while self.list_container.count():
            item = self.list_container.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
        self._rows.clear()
        self._totals.clear()
        self._separators.clear()
        self._current_order = []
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
                self._rows[app.id] = row
                self._totals[app.id] = totals.get(app.id, 0)
                row.set_seconds(self._totals[app.id])
            # Layout (with separators) is built by _reorder_rows via _refresh_summary.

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
        # Each row's share changes whenever any total changes — refresh all.
        for app_id, row in self._rows.items():
            ratio = (self._totals.get(app_id, 0) / total) if total > 0 else 0.0
            row.set_share(ratio)
        self._reorder_rows()

    def _reorder_rows(self) -> None:
        """Lay out rows in descending total time. Stable on ties — when all are
        zero, insertion order (alphabetical from list_active_apps) is preserved."""
        if not self._rows:
            return
        desired = sorted(
            self._rows.keys(),
            key=lambda aid: self._totals.get(aid, 0),
            reverse=True,
        )
        if desired == self._current_order:
            return

        # Take everything out — rows stay alive (we still own them in self._rows),
        # separators get destroyed, any trailing stretch item is dropped.
        while self.list_container.count():
            item = self.list_container.takeAt(0)
            w = item.widget()
            if w is not None and w not in self._rows.values():
                w.setParent(None)
        self._separators.clear()

        for i, app_id in enumerate(desired):
            self.list_container.addWidget(self._rows[app_id])
            if i < len(desired) - 1:
                sep = QFrame()
                sep.setObjectName("appRowSep")
                sep.setFixedHeight(1)
                self.list_container.addWidget(sep)
                self._separators.append(sep)
        # Stretch fills remaining viewport so rows stack at top, not stretched.
        self.list_container.addStretch()

        self._current_order = desired


class _AppRow(QFrame):
    def __init__(self, display_name: str):
        super().__init__()
        self.setObjectName("appRow")
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 11, 0, 11)
        v.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(10)
        self.icon = QLabel(display_name[:1].upper() if display_name else "?")
        self.icon.setObjectName("appIconPh")
        self.icon.setProperty("size", "sm")
        self.icon.setFixedSize(22, 22)
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name_label = QLabel(display_name)
        self.time_label = QLabel("0h 00m")
        self.time_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        top.addWidget(self.icon)
        top.addWidget(self.name_label)
        top.addStretch()
        top.addWidget(self.time_label)
        v.addLayout(top)

        self.bar = QProgressBar()
        self.bar.setObjectName("appBar")
        self.bar.setFixedHeight(4)
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        v.addWidget(self.bar)

    def set_seconds(self, secs: int) -> None:
        self.time_label.setText(_format_hms(secs))

    def set_share(self, ratio: float) -> None:
        self.bar.setValue(int(round(max(0.0, min(1.0, ratio)) * 1000)))

    def set_live(self, live: bool) -> None:
        self.time_label.setObjectName("liveTime" if live else "")
        self.time_label.style().unpolish(self.time_label)
        self.time_label.style().polish(self.time_label)
        self.bar.setProperty("live", live)
        self.bar.style().unpolish(self.bar)
        self.bar.style().polish(self.bar)
