from __future__ import annotations

import sqlite3
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from desktop.repositories import add_app, get_app_by_process_name
from desktop.windows_api import get_active_window

MAX_NAME_LEN = 50


class AddAppTab(QWidget):
    apps_registered = Signal(int)

    def __init__(self, db_path: Path):
        super().__init__()
        self._db_path = db_path
        self._candidates: dict[str, dict] = {}
        self._rename_rows: list[dict] = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack)

        self.stack.addWidget(self._build_candidate_view())
        self.stack.addWidget(self._build_rename_view())

        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._poll)

    # ---- candidate view (empty state ↔ list state) ----

    def _build_candidate_view(self) -> QWidget:
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(22, 18, 22, 14)
        outer.setSpacing(0)

        self.content_stack = QStackedWidget()
        self.content_stack.addWidget(self._build_empty_state())  # idx 0
        self.content_stack.addWidget(self._build_list_state())   # idx 1
        outer.addWidget(self.content_stack, stretch=1)

        action_row = QHBoxLayout()
        action_row.addStretch()
        self.register_btn = QPushButton("선택한 앱 등록 (0)")
        self.register_btn.setObjectName("primary")
        self.register_btn.setEnabled(False)
        self.register_btn.clicked.connect(self._on_register_clicked)
        action_row.addWidget(self.register_btn)
        outer.addLayout(action_row)
        return w

    def _build_empty_state(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)
        v.addStretch()

        illus_row = QHBoxLayout()
        illus_row.addStretch()
        illus_row.addWidget(self._build_mock_window())
        illus_row.addStretch()
        v.addLayout(illus_row)

        headline = QLabel("추적할 앱을 띄워주세요")
        headline.setObjectName("emptyHeadline")
        headline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(headline)

        sub = QLabel(
            "앱 창을 띄우거나 클릭하면 자동으로 감지돼서\n이 곳에 후보로 표시됩니다."
        )
        sub.setObjectName("muted")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(sub)

        v.addStretch()
        return w

    def _build_mock_window(self) -> QFrame:
        """Small illustrative window mockup: titlebar with 3 dots + content bars.
        All styling lives in light.qss / dark.qss under #mockWin etc."""
        f = QFrame()
        f.setObjectName("mockWin")
        f.setFixedSize(120, 80)

        shadow = QGraphicsDropShadowEffect(f)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(90, 111, 216, 50))
        f.setGraphicsEffect(shadow)

        v = QVBoxLayout(f)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        titlebar = QFrame()
        titlebar.setObjectName("mockTitlebar")
        titlebar.setFixedHeight(16)
        th = QHBoxLayout(titlebar)
        th.setContentsMargins(7, 0, 7, 0)
        th.setSpacing(4)
        for name in ("mockDotR", "mockDotY", "mockDotG"):
            dot = QLabel()
            dot.setObjectName(name)
            dot.setFixedSize(6, 6)
            th.addWidget(dot)
        th.addStretch()
        v.addWidget(titlebar)

        body = QFrame()
        body.setObjectName("mockBody")
        bv = QVBoxLayout(body)
        bv.setContentsMargins(10, 10, 10, 10)
        bv.setSpacing(6)
        for short in (False, True, False):
            bar = QFrame()
            bar.setObjectName("mockBar")
            bar.setFixedHeight(4)
            if short:
                bar.setFixedWidth(50)
            bv.addWidget(bar)
        bv.addStretch()
        v.addWidget(body, stretch=1)

        return f

    def _build_list_state(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)

        hint = QLabel("추적할 앱의 창을 띄우면 자동으로 감지됩니다.")
        hint.setObjectName("muted")
        v.addWidget(hint)

        self.list_layout = QVBoxLayout()
        self.list_layout.setSpacing(6)
        v.addLayout(self.list_layout)
        v.addStretch()
        return w

    # ---- rename view ----

    def _build_rename_view(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(22, 20, 22, 14)

        h3 = QLabel("표시할 이름 설정")
        h3.setObjectName("h3")
        layout.addWidget(h3)
        subtitle = QLabel(
            "이 앱들을 어떻게 부를지 정해주세요. 비워둘 수 없습니다."
        )
        subtitle.setObjectName("muted")
        layout.addWidget(subtitle)
        layout.addSpacing(16)

        self.rename_layout = QVBoxLayout()
        self.rename_layout.setSpacing(12)
        layout.addLayout(self.rename_layout)
        layout.addStretch()

        action_row = QHBoxLayout()
        action_row.addStretch()
        self.back_btn = QPushButton("뒤로")
        self.back_btn.setObjectName("link")
        self.back_btn.clicked.connect(self._on_back_clicked)
        self.confirm_btn = QPushButton("확인")
        self.confirm_btn.setObjectName("primary")
        self.confirm_btn.clicked.connect(self._on_confirm_clicked)
        action_row.addWidget(self.back_btn)
        action_row.addWidget(self.confirm_btn)
        layout.addLayout(action_row)
        return w

    # ---- lifecycle ----

    def showEvent(self, e):
        super().showEvent(e)
        self._candidates.clear()
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            ww = item.widget()
            if ww is not None:
                ww.setParent(None)
        self._update_button_count()
        self.stack.setCurrentIndex(0)
        self.content_stack.setCurrentIndex(0)
        self._timer.start()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._timer.stop()

    # ---- candidate polling ----

    def _poll(self) -> None:
        active = get_active_window()
        if active is None or not active.process_name:
            return
        proc = active.process_name
        if proc in self._candidates:
            return

        if proc in ("explorer.exe", "python.exe", "pythonw.exe"):
            return

        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        try:
            existing = get_app_by_process_name(conn, proc)
        finally:
            conn.close()

        already = existing is not None and existing.is_active
        row = self._build_candidate_row(proc, already)
        self.list_layout.addWidget(row["frame"])
        self._candidates[proc] = {
            "display": proc,
            "checkbox": row["checkbox"],
            "already": already,
        }

        if self.content_stack.currentIndex() == 0:
            self.content_stack.setCurrentIndex(1)

    def _build_candidate_row(self, proc: str, already: bool) -> dict:
        frame = QFrame()
        frame.setObjectName("card")
        h = QHBoxLayout(frame)
        h.setContentsMargins(11, 9, 11, 9)
        h.setSpacing(12)

        cb = QCheckBox()
        cb.stateChanged.connect(self._update_button_count)

        icon = QLabel(proc[:1].upper() if proc else "?")
        icon.setObjectName("appIconPh")
        icon.setFixedSize(28, 28)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        name = QLabel(proc)

        h.addWidget(cb)
        h.addWidget(icon)
        h.addWidget(name)
        h.addStretch()

        if already:
            cb.setEnabled(False)
            cb.setChecked(True)
            icon.setProperty("dim", True)
            badge = QLabel("이미 등록됨")
            badge.setObjectName("appBadge")
            h.addWidget(badge)

        return {"frame": frame, "checkbox": cb}

    def _update_button_count(self) -> None:
        count = sum(
            1 for c in self._candidates.values()
            if c["checkbox"].isChecked() and not c["already"]
        )
        self.register_btn.setText(f"선택한 앱 등록 ({count})")
        self.register_btn.setEnabled(count > 0)

    # ---- register → rename ----

    def _on_register_clicked(self) -> None:
        selected = [
            (proc, c["display"]) for proc, c in self._candidates.items()
            if c["checkbox"].isChecked() and not c["already"]
        ]
        if not selected:
            return
        self._populate_rename_view(selected)
        self.stack.setCurrentIndex(1)

    def _populate_rename_view(self, selected: list[tuple[str, str]]) -> None:
        while self.rename_layout.count():
            item = self.rename_layout.takeAt(0)
            ww = item.widget()
            if ww is not None:
                ww.setParent(None)
        self._rename_rows = []
        for proc, default in selected:
            row = QWidget()
            v = QVBoxLayout(row)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(4)
            edit = QLineEdit(default)
            edit.setMaxLength(MAX_NAME_LEN)
            edit.textChanged.connect(self._update_confirm_enabled)
            exe_label = QLabel(proc)
            exe_label.setObjectName("renameExeCaption")
            v.addWidget(edit)
            v.addWidget(exe_label)
            self.rename_layout.addWidget(row)
            self._rename_rows.append({"proc": proc, "edit": edit})
        self._update_confirm_enabled()

    def _update_confirm_enabled(self) -> None:
        all_valid = all(
            r["edit"].text().strip() != "" for r in self._rename_rows
        )
        n = len(self._rename_rows)
        self.confirm_btn.setText(f"확인 ({n})" if all_valid else "확인")
        self.confirm_btn.setEnabled(all_valid and n > 0)

    def _on_back_clicked(self) -> None:
        self.stack.setCurrentIndex(0)

    def _on_confirm_clicked(self) -> None:
        entries = [
            (r["proc"], r["edit"].text().strip()) for r in self._rename_rows
        ]
        if any(name == "" for _, name in entries):
            return
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        added = 0
        try:
            for proc, display in entries:
                try:
                    add_app(conn, process_name=proc, display_name=display)
                    added += 1
                except Exception:
                    pass
        finally:
            conn.close()
        self.apps_registered.emit(added)
