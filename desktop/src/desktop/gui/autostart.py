"""Toggle the HKCU Run registry key so the app launches at user login.

Per design spec §4.7.3 — no admin rights required; user-scope key only.
"""

from __future__ import annotations

import sys
import winreg

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
DEFAULT_VALUE_NAME = "AITimeTracker"


def enable(value_name: str = DEFAULT_VALUE_NAME, *, command: str) -> None:
    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
    ) as k:
        winreg.SetValueEx(k, value_name, 0, winreg.REG_SZ, command)


def disable(value_name: str = DEFAULT_VALUE_NAME) -> None:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as k:
            winreg.DeleteValue(k, value_name)
    except FileNotFoundError:
        pass


def is_enabled(value_name: str = DEFAULT_VALUE_NAME) -> bool:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ
        ) as k:
            winreg.QueryValueEx(k, value_name)
            return True
    except FileNotFoundError:
        return False


def read_command(value_name: str = DEFAULT_VALUE_NAME) -> str | None:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ
        ) as k:
            value, _ = winreg.QueryValueEx(k, value_name)
            return value
    except FileNotFoundError:
        return None


def current_command() -> str:
    """Return the canonical command line to register: 'python -m desktop.cli gui'
    via the current Python executable. Quoted for spaces in paths."""
    return f'"{sys.executable}" -m desktop.cli gui'
