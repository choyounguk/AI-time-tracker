from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class LoginWaitingWindow(QWidget):
    retry_clicked = Signal()
    cancel_clicked = Signal()

    def __init__(self):
        super().__init__()
        self._cancelled_via_button = False
        self.setWindowTitle("AI Time Tracker")
        self.setFixedSize(480, 380)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 36, 28, 36)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        brand = QLabel("AI Time Tracker")
        brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f = QFont("Titan One")
        f.setPixelSize(16)
        brand.setFont(f)

        self.spinner = QLabel("◴")
        self.spinner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sf = QFont()
        sf.setPixelSize(28)
        self.spinner.setFont(sf)
        self._frames = ["◴", "◷", "◶", "◵"]
        self._frame_idx = 0
        self._timer = QTimer(self)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

        title = QLabel("브라우저에서 로그인을 진행해주세요")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tf = QFont()
        tf.setPixelSize(15)
        tf.setBold(True)
        title.setFont(tf)
        body = QLabel("로그인이 완료되면 자동으로 추적이 시작됩니다.")
        body.setObjectName("muted")
        body.setAlignment(Qt.AlignmentFlag.AlignCenter)

        row = QHBoxLayout()
        row.setSpacing(6)
        row.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        retry = QPushButton("브라우저 다시 열기")
        retry.setObjectName("link")
        cancel = QPushButton("취소")
        cancel.setObjectName("link")
        retry.clicked.connect(self.retry_clicked.emit)
        cancel.clicked.connect(self._on_cancel_button)
        row.addWidget(retry)
        row.addWidget(cancel)

        layout.addWidget(brand)
        layout.addSpacing(22)
        layout.addWidget(self.spinner)
        layout.addSpacing(10)
        layout.addWidget(title)
        layout.addWidget(body)
        layout.addSpacing(18)
        layout.addLayout(row)

    def _tick(self):
        self._frame_idx = (self._frame_idx + 1) % len(self._frames)
        self.spinner.setText(self._frames[self._frame_idx])

    def _on_cancel_button(self):
        self._cancelled_via_button = True
        self.cancel_clicked.emit()

    def closeEvent(self, event):
        if not self._cancelled_via_button:
            self.cancel_clicked.emit()
        super().closeEvent(event)
