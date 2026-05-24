"""Read/write the small user-settings JSON."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from desktop.gui.paths import settings_path

Theme = Literal["light", "dark"]


@dataclass(frozen=True)
class Settings:
    theme: Theme = "light"
    autostart: bool = False


def _path() -> Path:
    return settings_path()


def load() -> Settings:
    p = _path()
    if not p.exists():
        return Settings()
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return Settings()
    theme = raw.get("theme", "light")
    if theme not in ("light", "dark"):
        theme = "light"
    autostart = bool(raw.get("autostart", False))
    return Settings(theme=theme, autostart=autostart)


def save(settings: Settings) -> None:
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")
