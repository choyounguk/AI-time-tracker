"""Apple-style theme picker card. Shows a mini window mockup; clickable;
draws an indigo selection ring when checked."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

# Outer ring colors per the global theme (kept in sync with QSS accents).
_RING_LIGHT = QColor("#5a6fd8")
_RING_DARK = QColor("#8a9bff")


class _Preview(QWidget):
    """Paints the mini window mockup inside the card."""

    def __init__(self, variant: str):
        super().__init__()
        self.variant = variant  # "light" or "dark"
        self.setFixedSize(120, 86)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0, 0, self.width(), self.height())

        if self.variant == "light":
            wallpaper_top = QColor("#dee6ff")
            wallpaper_bot = QColor("#a7c0ff")
            window_bg = QColor("#fafafa")
            title_bar = QColor("#f0f0f0")
            accent = QColor("#4a6cf7")
        else:
            wallpaper_top = QColor("#1f3a8a")
            wallpaper_bot = QColor("#3b1d6b")
            window_bg = QColor("#2a2a2a")
            title_bar = QColor("#1f1f1f")
            accent = QColor("#5a6fd8")

        # Wallpaper background (rounded)
        from PySide6.QtGui import QLinearGradient
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0, wallpaper_top)
        grad.setColorAt(1, wallpaper_bot)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(rect, 8, 8)

        # Inner window
        win = QRectF(14, 18, self.width() - 28, self.height() - 32)
        p.setBrush(window_bg)
        p.drawRoundedRect(win, 5, 5)

        # Title bar
        title_h = 14
        title = QRectF(win.x(), win.y(), win.width(), title_h)
        p.setBrush(title_bar)
        p.drawRoundedRect(title, 5, 5)
        # Mask the bottom corners of the title bar (re-draw lower half flat)
        p.drawRect(QRectF(title.x(), title.y() + 5, title.width(), title_h - 5))

        # Traffic light dots
        dot_y = title.y() + title_h / 2
        for i, color_hex in enumerate(("#ff6058", "#ffbd2e", "#28ca42")):
            cx = title.x() + 7 + i * 8
            p.setBrush(QColor(color_hex))
            p.drawEllipse(int(cx) - 3, int(dot_y) - 3, 6, 6)

        # Accent pill in the content area
        pill = QRectF(win.x() + 6, win.y() + title_h + 4, win.width() - 12, 9)
        p.setBrush(accent)
        p.drawRoundedRect(pill, 3, 3)

        p.end()


class ThemeCard(QWidget):
    clicked = Signal(str)  # emits "light" or "dark"

    def __init__(self, variant: str, label: str):
        super().__init__()
        self.variant = variant
        self._selected = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 6)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.preview = _Preview(variant)
        self.label = QLabel(label)
        self.label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        font = QFont()
        font.setPixelSize(13)
        self.label.setFont(font)

        layout.addWidget(self.preview, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.label)

        self._apply_label_style()

    def set_selected(self, selected: bool) -> None:
        if selected == self._selected:
            return
        self._selected = selected
        self._apply_label_style()
        self.update()

    def _apply_label_style(self) -> None:
        if self._selected:
            self.label.setObjectName("themeLabelSelected")
        else:
            self.label.setObjectName("themeLabelMuted")
        self.label.style().unpolish(self.label)
        self.label.style().polish(self.label)

    def sizeHint(self):
        from PySide6.QtCore import QSize
        return QSize(140, 130)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.variant)
        super().mousePressEvent(e)

    def paintEvent(self, _e):
        if not self._selected:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Ring just around the preview area.
        pv = self.preview.geometry()
        ring = QRectF(pv.x() - 4, pv.y() - 4, pv.width() + 8, pv.height() + 8)
        from PySide6.QtWidgets import QApplication
        is_dark = "background: #1a1a1a" in (QApplication.instance().styleSheet() or "")
        pen = QPen(_RING_DARK if is_dark else _RING_LIGHT)
        pen.setWidth(3)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(ring, 11, 11)
        p.end()
