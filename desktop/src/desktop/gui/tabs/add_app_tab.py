from __future__ import annotations

import sqlite3
from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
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

    # ---- candidate view ----

    def _build_candidate_view(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(22, 18, 22, 14)

        self.hint = QLabel(
            "추적할 앱의 창을 띄우거나 클릭해주세요.\n감지된 앱이 아래에 표시됩니다."
        )
        layout.addWidget(self.hint)

        self.list_layout = QVBoxLayout()
        self.list_layout.setSpacing(2)
        layout.addLayout(self.list_layout)
        layout.addStretch()

        action_row = QHBoxLayout()
        action_row.addStretch()
        self.register_btn = QPushButton("선택한 앱 등록 (0)")
        self.register_btn.setObjectName("primary")
        self.register_btn.setEnabled(False)
        self.register_btn.clicked.connect(self._on_register_clicked)
        action_row.addWidget(self.register_btn)
        layout.addLayout(action_row)
        return w

    # ---- rename view ----

    def _build_rename_view(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(22, 18, 22, 14)

        layout.addWidget(QLabel("표시할 이름을 정해주세요. 비워둘 수 없습니다."))

        self.rename_layout = QVBoxLayout()
        self.rename_layout.setSpacing(8)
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

        display = active.process_name
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 6, 0, 6)
        cb = QCheckBox(display)
        if existing is not None and existing.is_active:
            cb.setEnabled(False)
            cb.setChecked(True)
            cb.setText(f"{display} — 이미 등록됨")
        cb.stateChanged.connect(self._update_button_count)
        h.addWidget(cb)
        h.addStretch()
        self.list_layout.addWidget(row)

        self._candidates[proc] = {
            "display": display,
            "checkbox": cb,
            "already": existing is not None and existing.is_active,
        }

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
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(10)
            exe_label = QLabel(proc)
            exe_label.setObjectName("muted")
            exe_label.setFixedWidth(140)
            edit = QLineEdit(default)
            edit.setMaxLength(MAX_NAME_LEN)
            edit.textChanged.connect(self._update_confirm_enabled)
            h.addWidget(exe_label)
            h.addWidget(edit, stretch=1)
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
