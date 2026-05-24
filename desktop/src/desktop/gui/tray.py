from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

_RESOURCES = Path(__file__).parent / "resources"


class Tray(QObject):
    show_window_requested = Signal()
    pause_toggled = Signal(bool)
    quit_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._paused = False
        self._tray = QSystemTrayIcon(parent)
        self._tray.setIcon(QIcon(str(_RESOURCES / "icon_active.png")))
        self._tray.setToolTip("AI Time Tracker")

        menu = QMenu()
        self._show_action = QAction("오늘 보기")
        self._show_action.triggered.connect(self.show_window_requested.emit)
        menu.addAction(self._show_action)

        self._pause_action = QAction("일시정지")
        self._pause_action.triggered.connect(self._on_pause_clicked)
        menu.addAction(self._pause_action)

        menu.addSeparator()

        self._quit_action = QAction("종료")
        self._quit_action.triggered.connect(self.quit_requested.emit)
        menu.addAction(self._quit_action)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_activated)
        self._tray.show()

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_window_requested.emit()

    def _on_pause_clicked(self):
        self._paused = not self._paused
        self._pause_action.setText("재개" if self._paused else "일시정지")
        self._tray.setIcon(QIcon(str(
            _RESOURCES / ("icon_paused.png" if self._paused else "icon_active.png")
        )))
        self.pause_toggled.emit(self._paused)
