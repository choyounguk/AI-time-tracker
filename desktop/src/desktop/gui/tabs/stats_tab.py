"""기간별 앱 사용시간 통계 탭. 탭이 보일 때/기간 토글 변경 시 집계를 다시 읽는다."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from desktop.gui.format_duration import format_duration
from desktop.repositories import list_active_apps, total_seconds_by_app_in_range
from desktop.stats import percentage, period_range

_PRESETS = [("today", "오늘"), ("week", "이번 주"), ("month", "이번 달"), ("all", "전체")]


class StatsTab(QWidget):
    def __init__(self, db_path: Path):
        super().__init__()
        self._db_path = db_path
        self._preset = "today"
        self._rows: dict[int, _StatRow] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # 기간 프리셋 토글
        toggle = QHBoxLayout()
        toggle.setSpacing(6)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        for key, label in _PRESETS:
            btn = QPushButton(label)
            btn.setObjectName("navItem")
            btn.setCheckable(True)
            btn.setProperty("active", key == self._preset)
            btn.clicked.connect(lambda _checked, k=key: self._on_preset(k))
            self._group.addButton(btn)
            toggle.addWidget(btn)
        toggle.addStretch()
        root.addLayout(toggle)

        self.summary_label = QLabel()
        self.summary_label.setObjectName("muted")
        root.addWidget(self.summary_label)

        # 스크롤 가능한 막대 리스트 (today 탭 패턴 재사용)
        self.list_container = QVBoxLayout()
        self.list_container.setSpacing(0)
        wrapper = QWidget()
        wrapper.setObjectName("appListWrapper")
        wrapper.setLayout(self.list_container)
        scroll = QScrollArea()
        scroll.setObjectName("appListScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(wrapper)
        root.addWidget(scroll, stretch=1)

        self.empty_label = QLabel(
            "등록한 앱이 없습니다. '앱 추가'에서 추적할 앱을 등록해 보세요."
        )
        self.empty_label.setObjectName("muted")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.hide()
        root.addWidget(self.empty_label)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def _on_preset(self, key: str) -> None:
        self._preset = key
        for btn in self._group.buttons():
            is_active = btn.text() == dict(_PRESETS)[key]
            btn.setProperty("active", is_active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.refresh()

    def refresh(self) -> None:
        start, end = period_range(self._preset, date.today())
        with sqlite3.connect(self._db_path) as conn:
            conn.row_factory = sqlite3.Row
            apps = list_active_apps(conn)
            totals = total_seconds_by_app_in_range(conn, start, end)

        # 리스트 비우기
        while self.list_container.count():
            item = self.list_container.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._rows.clear()

        if not apps:
            self.empty_label.show()
            self.summary_label.setText("합계 0m 00s · 앱 0개")
            return
        self.empty_label.hide()

        total = sum(totals.values())
        count = len(totals)
        self.summary_label.setText(f"합계 {format_duration(total)} · 앱 {count}개")

        ordered = sorted(apps, key=lambda a: totals.get(a.id, 0), reverse=True)
        for i, app in enumerate(ordered):
            secs = totals.get(app.id, 0)
            row = _StatRow(app.display_name, secs, percentage(secs, total), total)
            self._rows[app.id] = row
            self.list_container.addWidget(row)
            if i < len(ordered) - 1:
                sep = QFrame()
                sep.setObjectName("appRowSep")
                sep.setFixedHeight(1)
                self.list_container.addWidget(sep)
        self.list_container.addStretch()


class _StatRow(QFrame):
    def __init__(self, display_name: str, secs: int, pct: int, total: int):
        super().__init__()
        self.setObjectName("appRow")
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 9, 0, 9)
        v.setSpacing(4)

        top = QHBoxLayout()
        name = QLabel(display_name)
        meta = QLabel(f"{pct}%   {format_duration(secs)}")
        meta.setObjectName("muted")
        meta.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(name)
        top.addStretch()
        top.addWidget(meta)
        v.addLayout(top)

        bar = QProgressBar()
        bar.setObjectName("appBar")
        bar.setFixedHeight(6)
        bar.setTextVisible(False)
        bar.setRange(0, 1000)
        bar.setValue(int((secs / total) * 1000) if total > 0 else 0)
        v.addWidget(bar)
