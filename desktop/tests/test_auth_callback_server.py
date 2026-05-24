"""Tests the loopback OAuth callback server."""
from __future__ import annotations

import time
import urllib.error
import urllib.request

from desktop.gui.auth import CallbackServer, StoredTokens

CALLBACK_PORT = 53682


def test_server_receives_tokens_via_query():
    received: dict = {}

    def on_tokens(t: StoredTokens) -> None:
        received["tokens"] = t

    server = CallbackServer(port=CALLBACK_PORT, on_tokens=on_tokens)
    server.start()
    try:
        time.sleep(0.1)
        url = (
            f"http://localhost:{CALLBACK_PORT}/callback"
            f"?access_token=AAA&refresh_token=RRR&expires_at=9999999999"
        )
        with urllib.request.urlopen(url, timeout=2) as resp:
            body = resp.read().decode("utf-8")
        time.sleep(0.1)
        assert "로그인 완료" in body
        assert received["tokens"].access_token == "AAA"
        assert received["tokens"].refresh_token == "RRR"
        assert received["tokens"].expires_at == 9999999999
    finally:
        server.stop()


def test_server_ignores_non_callback_paths():
    received: dict = {}

    def on_tokens(t: StoredTokens) -> None:
        received["tokens"] = t

    server = CallbackServer(port=CALLBACK_PORT, on_tokens=on_tokens)
    server.start()
    try:
        time.sleep(0.1)
        try:
            urllib.request.urlopen(
                f"http://localhost:{CALLBACK_PORT}/other", timeout=2
            )
        except urllib.error.HTTPError as e:
            assert e.code == 404
        assert "tokens" not in received
    finally:
        server.stop()
