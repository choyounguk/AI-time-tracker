"""Thin wrappers around pywin32 + psutil for the foreground-window query
and the running-process listing. Windows-only."""

from __future__ import annotations

from dataclasses import dataclass

import psutil
import win32gui
import win32process


@dataclass(frozen=True)
class ActiveWindow:
    process_name: str  # normalized lowercase, e.g. "chrome.exe"
    window_title: str  # raw title, e.g. "GitHub — Mozilla Firefox"
    pid: int


def get_active_window() -> ActiveWindow | None:
    """Return info about the current foreground window, or None if it cannot
    be determined (e.g., lock screen, desktop)."""
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        return None
    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if not pid:
            return None
        proc = psutil.Process(pid)
        process_name = proc.name().lower()
        window_title = win32gui.GetWindowText(hwnd) or ""
        return ActiveWindow(process_name=process_name, window_title=window_title, pid=pid)
    except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
        return None


def list_running_processes() -> list[tuple[str, str]]:
    """Return a deduplicated, sorted list of (process_name, display_name).
    process_name is lowercase. display_name is the original casing (e.g.,
    'Code.exe' becomes display 'Code.exe', process 'code.exe').
    Used by the `register` CLI."""
    seen: dict[str, str] = {}
    for proc in psutil.process_iter(["name"]):
        try:
            name = proc.info["name"]
            if not name:
                continue
            key = name.lower()
            if key not in seen:
                seen[key] = name  # preserve first-seen casing as display
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return sorted(seen.items())  # [("chrome.exe", "Chrome.exe"), ...]
