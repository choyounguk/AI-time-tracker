"""Loads and applies the QSS stylesheet for the chosen theme."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from PySide6.QtWidgets import QApplication

Theme = Literal["light", "dark"]

_RESOURCES = Path(__file__).parent / "resources"


def apply(app: QApplication, theme: Theme) -> None:
    qss_file = _RESOURCES / f"{theme}.qss"
    if not qss_file.exists():
        return
    qss = qss_file.read_text(encoding="utf-8")
    # QSS url() needs a plain absolute path with forward slashes — not file:// URLs.
    def _u(name: str) -> str:
        return str(_RESOURCES / name).replace("\\", "/")

    qss = (
        qss.replace("__CHECK_URL__", _u("check.svg"))
        .replace("__CB_UNCHECKED__", _u(f"checkbox_unchecked_{theme}.svg"))
        .replace("__CB_CHECKED__", _u(f"checkbox_checked_{theme}.svg"))
    )
    app.setStyleSheet(qss)
