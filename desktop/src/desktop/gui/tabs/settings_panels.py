from __future__ import annotations

import sqlite3
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from desktop.gui import autostart, settings_store
from desktop.repositories import list_active_apps, update_app_display_name

MAX_NAME_LEN = 50


class ProfilePanel(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        h3 = QLabel("프로필")
        h3.setObjectName("h3")
        layout.addWidget(h3)

        card = QFrame()
        card.setObjectName("card")
        h = QHBoxLayout(card)
        h.setContentsMargins(14, 12, 14, 12)
        h.setSpacing(14)
        self.avatar = QLabel("?")
        self.avatar.setFixedSize(40, 40)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.avatar.setStyleSheet(
            "background: qlineargradient(x1:0 y1:0 x2:1 y2:1, stop:0 #7d8cf2, stop:1 #5a6fd8);"
            "color: white; border-radius: 20px; font-weight: 600; font-size: 14px;"
        )
        info = QVBoxLayout()
        info.setSpacing(2)
        self.name_label = QLabel("(로그인 정보 로딩 중)")
        self.email_label = QLabel("")
        self.email_label.setObjectName("muted")
        info.addWidget(self.name_label)
        info.addWidget(self.email_label)
        h.addWidget(self.avatar)
        h.addLayout(info)
        h.addStretch()
        layout.addWidget(card)
        layout.addStretch()

    def set_profile(self, display_name: str, email: str, avatar_initial: str) -> None:
        self.name_label.setText(display_name)
        self.email_label.setText(email)
        self.avatar.setText(avatar_initial)


class DisplayPanel(QWidget):
    theme_changed = Signal(str)

    def __init__(self):
        super().__init__()
        from desktop.gui.theme_card import ThemeCard

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        h3 = QLabel("화면")
        h3.setObjectName("h3")
        layout.addWidget(h3)
        layout.addSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(20)
        row.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.light_card = ThemeCard("light", "Light")
        self.dark_card = ThemeCard("dark", "Dark")
        self.light_card.clicked.connect(self._select)
        self.dark_card.clicked.connect(self._select)
        row.addWidget(self.light_card)
        row.addWidget(self.dark_card)
        layout.addLayout(row)
        layout.addStretch()

        self._select(settings_store.load().theme, emit=False)

    def _select(self, theme: str, emit: bool = True) -> None:
        self.light_card.set_selected(theme == "light")
        self.dark_card.set_selected(theme == "dark")
        if emit:
            s = settings_store.load()
            settings_store.save(
                settings_store.Settings(theme=theme, autostart=s.autostart)
            )
            self.theme_changed.emit(theme)


class FeaturesPanel(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        h3 = QLabel("기능")
        h3.setObjectName("h3")
        layout.addWidget(h3)

        row = QHBoxLayout()
        row.setSpacing(14)
        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        title = QLabel("Windows 시작 시 자동 실행")
        desc = QLabel("컴퓨터 켜질 때 트레이로 자동 진입")
        desc.setObjectName("muted")
        text_col.addWidget(title)
        text_col.addWidget(desc)
        row.addLayout(text_col)
        row.addStretch()
        self.toggle = QCheckBox()
        self.toggle.setChecked(autostart.is_enabled())
        self.toggle.stateChanged.connect(self._on_toggle)
        row.addWidget(self.toggle)
        layout.addLayout(row)
        layout.addStretch()

    def _on_toggle(self, state: int) -> None:
        on = state == Qt.CheckState.Checked.value
        if on:
            autostart.enable(command=autostart.current_command())
        else:
            autostart.disable()
        s = settings_store.load()
        settings_store.save(settings_store.Settings(theme=s.theme, autostart=on))


class RegisteredAppsPanel(QWidget):
    apps_changed = Signal()

    def __init__(self, db_path: Path):
        super().__init__()
        self._db_path = db_path
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        self.h3 = QLabel("등록된 앱")
        self.h3.setObjectName("h3")
        layout.addWidget(self.h3)

        self.list_layout = QVBoxLayout()
        self.list_layout.setSpacing(6)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        list_wrapper = QWidget()
        list_wrapper.setObjectName("registeredAppsWrapper")
        list_wrapper.setLayout(self.list_layout)

        scroll = QScrollArea()
        scroll.setObjectName("registeredAppsScroll")
        scroll.setWidget(list_wrapper)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(scroll, stretch=1)

    def showEvent(self, e):
        super().showEvent(e)
        self.reload()

    def reload(self) -> None:
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)

        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        try:
            apps = list_active_apps(conn)
        finally:
            conn.close()

        self.h3.setText(f"등록된 앱 · {len(apps)}개")
        for app in apps:
            row = _RegisteredAppRow(
                app_id=app.id,
                display_name=app.display_name,
                on_save=self._save_name,
                on_remove=self._remove,
            )
            self.list_layout.addWidget(row)
        # Stretch fills remaining viewport so rows stack at top, not stretched.
        self.list_layout.addStretch()

    def _save_name(self, app_id: int, new_name: str) -> None:
        conn = sqlite3.connect(self._db_path)
        try:
            update_app_display_name(conn, app_id, new_name)
        finally:
            conn.close()
        self.reload()
        self.apps_changed.emit()

    def _remove(self, app_id: int) -> None:
        conn = sqlite3.connect(self._db_path)
        try:
            conn.execute("UPDATE apps SET is_active = 0 WHERE id = ?", (app_id,))
            conn.commit()
        finally:
            conn.close()
        self.reload()
        self.apps_changed.emit()


class _RegisteredAppRow(QFrame):
    def __init__(self, app_id: int, display_name: str, on_save, on_remove):
        super().__init__()
        self.setObjectName("card")
        self._app_id = app_id
        self._original_name = display_name
        self._on_save = on_save
        self._on_remove = on_remove

        h = QHBoxLayout(self)
        h.setContentsMargins(11, 9, 11, 9)
        h.setSpacing(6)

        self.name_label = QLabel(display_name)
        self.name_edit = QLineEdit(display_name)
        self.name_edit.setMaxLength(MAX_NAME_LEN)
        self.name_edit.textChanged.connect(self._update_save_enabled)
        self.name_edit.returnPressed.connect(self._on_save_clicked)
        self.name_edit.hide()
        h.addWidget(self.name_label, stretch=1)
        h.addWidget(self.name_edit, stretch=1)

        self.rename_btn = QPushButton("이름 변경")
        self.rename_btn.setObjectName("link")
        self.rename_btn.clicked.connect(self._enter_edit_mode)
        self.remove_btn = QPushButton("제거")
        self.remove_btn.setObjectName("link")
        self.remove_btn.clicked.connect(lambda: self._on_remove(self._app_id))

        self.save_btn = QPushButton("저장")
        self.save_btn.setObjectName("link")
        self.save_btn.clicked.connect(self._on_save_clicked)
        self.cancel_btn = QPushButton("취소")
        self.cancel_btn.setObjectName("link")
        self.cancel_btn.clicked.connect(self._exit_edit_mode)
        self.save_btn.hide()
        self.cancel_btn.hide()

        h.addWidget(self.rename_btn)
        h.addWidget(self.remove_btn)
        h.addWidget(self.save_btn)
        h.addWidget(self.cancel_btn)

    def _enter_edit_mode(self) -> None:
        self.name_edit.setText(self._original_name)
        self.name_label.hide()
        self.name_edit.show()
        self.rename_btn.hide()
        self.remove_btn.hide()
        self.save_btn.show()
        self.cancel_btn.show()
        self.name_edit.setFocus()
        self.name_edit.selectAll()
        self._update_save_enabled()

    def _exit_edit_mode(self) -> None:
        self.name_edit.hide()
        self.name_label.show()
        self.save_btn.hide()
        self.cancel_btn.hide()
        self.rename_btn.show()
        self.remove_btn.show()

    def _update_save_enabled(self) -> None:
        self.save_btn.setEnabled(self.name_edit.text().strip() != "")

    def _on_save_clicked(self) -> None:
        new_name = self.name_edit.text().strip()
        if new_name == "":
            return
        self._on_save(self._app_id, new_name)
