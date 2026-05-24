"""Tests token save/load/clear and is_expired logic. Uses Windows DPAPI on
disk under a tmp path so tests are isolated from the real user file."""
from __future__ import annotations

import time

import pytest

from desktop.gui import auth
from desktop.gui.auth import (
    StoredTokens,
    clear_tokens,
    is_expired,
    load_tokens,
    save_tokens,
)


@pytest.fixture(autouse=True)
def isolated_tokens_file(tmp_path, monkeypatch):
    fake = tmp_path / "tokens.bin"
    monkeypatch.setattr(auth, "_TOKENS_FILE", fake)
    yield fake


def test_save_then_load():
    tokens = StoredTokens(
        access_token="A" * 4000,  # exceeds Credential Manager blob limit
        refresh_token="R",
        expires_at=int(time.time()) + 3600,
    )
    save_tokens(tokens)
    loaded = load_tokens()
    assert loaded.access_token == tokens.access_token
    assert loaded.refresh_token == "R"
    assert loaded.expires_at == tokens.expires_at


def test_load_returns_none_when_missing():
    assert load_tokens() is None


def test_clear_removes_tokens():
    save_tokens(StoredTokens("A", "R", int(time.time()) + 3600))
    clear_tokens()
    assert load_tokens() is None


def test_clear_when_missing_is_noop():
    clear_tokens()


def test_is_expired_true_when_past():
    t = StoredTokens("A", "R", int(time.time()) - 10)
    assert is_expired(t) is True


def test_is_expired_true_when_within_buffer():
    t = StoredTokens("A", "R", int(time.time()) + 60)
    assert is_expired(t) is True


def test_is_expired_false_when_well_in_future():
    t = StoredTokens("A", "R", int(time.time()) + 3600)
    assert is_expired(t) is False
