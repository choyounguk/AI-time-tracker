"""Tests the autostart helper using a per-test registry key name."""
from __future__ import annotations

import sys
import uuid

import pytest

if sys.platform != "win32":
    pytest.skip("autostart is Windows-only", allow_module_level=True)

from desktop.gui import autostart


@pytest.fixture
def unique_key():
    return f"TimeTrackerTest_{uuid.uuid4().hex[:8]}"


def test_enable_then_is_enabled(unique_key):
    autostart.enable(unique_key, command='"C:\\dummy\\path.exe"')
    try:
        assert autostart.is_enabled(unique_key) is True
    finally:
        autostart.disable(unique_key)


def test_disable_then_is_not_enabled(unique_key):
    autostart.enable(unique_key, command='"C:\\dummy\\path.exe"')
    autostart.disable(unique_key)
    assert autostart.is_enabled(unique_key) is False


def test_disable_when_not_present_is_noop(unique_key):
    autostart.disable(unique_key)
    assert autostart.is_enabled(unique_key) is False


def test_enable_overwrites_previous(unique_key):
    autostart.enable(unique_key, command='"C:\\first.exe"')
    autostart.enable(unique_key, command='"C:\\second.exe"')
    try:
        value = autostart.read_command(unique_key)
        assert value == '"C:\\second.exe"'
    finally:
        autostart.disable(unique_key)
