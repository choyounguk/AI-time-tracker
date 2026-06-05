from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QMainWindow, QTabWidget

from desktop.gui.tabs.add_app_tab import AddAppTab
from desktop.gui.tabs.settings_tab import SettingsTab
from desktop.gui.tabs.stats_tab import StatsTab
from desktop.gui.tabs.today_tab import TodayTab


class MainWindow(QMainWindow):
    """540x480 fixed, hides to tray on close."""

    def __init__(self, db_path: Path):
        super().__init__()
        self.setWindowTitle("AI Time Tracker")
        self.setFixedSize(540, 480)
        self.tabs = QTabWidget()
        self.today_tab = TodayTab(db_path=db_path)
        self.stats_tab = StatsTab(db_path=db_path)
        self.add_app_tab = AddAppTab(db_path=db_path)
        self.settings_tab = SettingsTab(db_path=db_path)
        self.tabs.addTab(self.today_tab, "오늘")
        self.tabs.addTab(self.stats_tab, "통계")
        self.tabs.addTab(self.add_app_tab, "앱 추가")
        self.tabs.addTab(self.settings_tab, "설정")
        self.setCentralWidget(self.tabs)

    def closeEvent(self, event):
        event.ignore()
        self.hide()
