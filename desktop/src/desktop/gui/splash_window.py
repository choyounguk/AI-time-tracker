from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget


class SplashWindow(QWidget):
    start_clicked = Signal()
    closed_without_start = Signal()

    def __init__(self):
        super().__init__()
        self._started = False
        self.setWindowTitle("AI Time Tracker")
        self.setFixedSize(480, 380)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 40, 28, 40)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        brand = QLabel("AI Time Tracker")
        brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f = QFont("Titan One")
        f.setPixelSize(28)
        brand.setFont(f)

        start_btn = QPushButton("시작하기")
        start_btn.setObjectName("primary")
        start_btn.clicked.connect(self._on_start)

        layout.addWidget(brand)
        layout.addSpacing(36)
        wrap = QVBoxLayout()
        wrap.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        wrap.addWidget(start_btn, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addLayout(wrap)

    def _on_start(self):
        self._started = True
        self.start_clicked.emit()

    def closeEvent(self, event):
        if not self._started:
            self.closed_without_start.emit()
        super().closeEvent(event)
