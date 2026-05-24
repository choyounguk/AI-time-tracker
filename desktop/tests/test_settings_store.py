import json

import pytest

from desktop.gui import settings_store


@pytest.fixture
def tmp_settings_path(tmp_path, monkeypatch):
    fake = tmp_path / "settings.json"
    monkeypatch.setattr(settings_store, "_path", lambda: fake)
    return fake


def test_load_returns_defaults_when_missing(tmp_settings_path):
    s = settings_store.load()
    assert s.theme == "light"
    assert s.autostart is False


def test_save_then_load_roundtrip(tmp_settings_path):
    settings_store.save(settings_store.Settings(theme="dark", autostart=True))
    loaded = settings_store.load()
    assert loaded.theme == "dark"
    assert loaded.autostart is True


def test_load_with_corrupt_file_returns_defaults(tmp_settings_path):
    tmp_settings_path.write_text("{ not valid json", encoding="utf-8")
    s = settings_store.load()
    assert s.theme == "light"
    assert s.autostart is False


def test_load_ignores_unknown_keys(tmp_settings_path):
    tmp_settings_path.write_text(
        json.dumps({"theme": "dark", "future_key": 123}), encoding="utf-8"
    )
    s = settings_store.load()
    assert s.theme == "dark"


def test_save_creates_parent_dir(tmp_path, monkeypatch):
    nested = tmp_path / "subdir" / "settings.json"
    monkeypatch.setattr(settings_store, "_path", lambda: nested)
    settings_store.save(settings_store.Settings(theme="dark", autostart=False))
    assert nested.exists()
