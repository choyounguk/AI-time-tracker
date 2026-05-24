from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from desktop.gui.paths import db_path

SECTION_PROFILE = "profile"
SECTION_DISPLAY = "display"
SECTION_FEATURES = "features"
SECTION_APPS = "apps"


class _Footer(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("footer")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 9, 20, 9)
        left = QLabel(f"📁 {db_path()} · <a href='open-db'>열기</a>")
        left.setObjectName("footerText")
        left.setOpenExternalLinks(False)
        left.linkActivated.connect(self._open_db_folder)
        right = QLabel("v0.2.0")
        right.setObjectName("footerText")
        layout.addWidget(left)
        layout.addStretch()
        layout.addWidget(right)

    def _open_db_folder(self, _link: str) -> None:
        os.startfile(db_path().parent)


class SettingsTab(QWidget):
    logout_requested = Signal()

    def __init__(self, db_path: Path):
        super().__init__()
        self._db_path = db_path
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(165)
        sb_layout = QVBoxLayout(self.sidebar)
        sb_layout.setContentsMargins(10, 12, 10, 12)
        sb_layout.setSpacing(2)

        self.nav_buttons: dict[str, QPushButton] = {}
        for key, label in [
            (SECTION_PROFILE, "프로필"),
            (SECTION_DISPLAY, "화면"),
            (SECTION_FEATURES, "기능"),
            (SECTION_APPS, "등록된 앱"),
        ]:
            btn = QPushButton(label)
            btn.setObjectName("navItem")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _checked, k=key: self._show(k))
            self.nav_buttons[key] = btn
            sb_layout.addWidget(btn)

        sb_layout.addStretch()
        self.logout_btn = QPushButton("로그아웃")
        self.logout_btn.setObjectName("navItem")
        self.logout_btn.setProperty("danger", True)
        self.logout_btn.clicked.connect(self._confirm_logout)
        sb_layout.addWidget(self.logout_btn)

        right = QWidget()
        r_layout = QVBoxLayout(right)
        r_layout.setContentsMargins(0, 0, 0, 0)
        r_layout.setSpacing(0)

        self.stack = QStackedWidget()
        from desktop.gui.tabs.settings_panels import (
            ProfilePanel, DisplayPanel, FeaturesPanel, RegisteredAppsPanel,
        )
        self.profile_panel = ProfilePanel()
        self.display_panel = DisplayPanel()
        self.features_panel = FeaturesPanel()
        self.apps_panel = RegisteredAppsPanel(db_path=self._db_path)
        self.panels: dict[str, QWidget] = {
            SECTION_PROFILE: self.profile_panel,
            SECTION_DISPLAY: self.display_panel,
            SECTION_FEATURES: self.features_panel,
            SECTION_APPS: self.apps_panel,
        }
        for w in self.panels.values():
            self.stack.addWidget(w)

        r_layout.addWidget(self.stack, stretch=1)
        r_layout.addWidget(_Footer())

        root.addWidget(self.sidebar)
        root.addWidget(right, stretch=1)

        self._show(SECTION_PROFILE)

    def _show(self, key: str) -> None:
        for k, btn in self.nav_buttons.items():
            active = (k == key)
            btn.setProperty("active", active)
            btn.setChecked(active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.stack.setCurrentWidget(self.panels[key])

    def _confirm_logout(self) -> None:
        ans = QMessageBox.question(
            self, "로그아웃", "로그아웃하시겠습니까?\n추적도 함께 멈춥니다.",
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.logout_requested.emit()
