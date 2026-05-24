"""OAuth helpers — token storage in Windows Credential Manager via `keyring`,
expiry check, loopback callback server, and browser launcher."""

from __future__ import annotations

import http.server
import json
import os
import socketserver
import threading
import time
import urllib.parse
import webbrowser
from dataclasses import dataclass
from typing import Callable

import keyring
import keyring.errors

from desktop.gui.paths import data_dir

SERVICE = "ai-time-tracker"
USERNAME = "default"
REFRESH_BUFFER_SECONDS = 5 * 60

# Supabase JWT access tokens can exceed the Windows Credential Manager blob
# limit (~2.5KB). We store tokens to a file encrypted with Windows DPAPI
# (CurrentUser scope) — only the same Windows user account can decrypt them.
_TOKENS_FILE = data_dir() / "tokens.bin"
CALLBACK_PORT = 53682

AUTH_BASE_URL = os.environ.get(
    "AI_TIME_TRACKER_AUTH_BASE", "http://localhost:3000/auth"
)
SUPABASE_URL = os.environ.get(
    "AI_TIME_TRACKER_SUPABASE_URL",
    "https://lylipvxfjaxtjrgbnyoi.supabase.co",
)
SUPABASE_ANON_KEY = os.environ.get(
    "AI_TIME_TRACKER_SUPABASE_ANON_KEY",
    "sb_publishable_kM4wCCjqBDmxOWfJBD8LkQ_2nRXbCch",
)


@dataclass(frozen=True)
class StoredTokens:
    access_token: str
    refresh_token: str
    expires_at: int


def _dpapi_encrypt(data: bytes) -> bytes:
    import win32crypt
    return win32crypt.CryptProtectData(data, None, None, None, None, 0)


def _dpapi_decrypt(data: bytes) -> bytes:
    import win32crypt
    _desc, plain = win32crypt.CryptUnprotectData(data, None, None, None, 0)
    return plain


def save_tokens(t: StoredTokens) -> None:
    payload = json.dumps({
        "access_token": t.access_token,
        "refresh_token": t.refresh_token,
        "expires_at": t.expires_at,
    }).encode("utf-8")
    blob = _dpapi_encrypt(payload)
    _TOKENS_FILE.parent.mkdir(parents=True, exist_ok=True)
    _TOKENS_FILE.write_bytes(blob)
    # Remove legacy keyring entries from older versions, if any.
    for legacy in (USERNAME, "default-access", "default-refresh", "default-expires"):
        try:
            keyring.delete_password(SERVICE, legacy)
        except keyring.errors.PasswordDeleteError:
            pass


def load_tokens() -> StoredTokens | None:
    if not _TOKENS_FILE.exists():
        return None
    try:
        plain = _dpapi_decrypt(_TOKENS_FILE.read_bytes())
        d = json.loads(plain.decode("utf-8"))
        return StoredTokens(
            access_token=d["access_token"],
            refresh_token=d["refresh_token"],
            expires_at=int(d["expires_at"]),
        )
    except Exception:
        return None


def clear_tokens() -> None:
    try:
        _TOKENS_FILE.unlink()
    except FileNotFoundError:
        pass


def is_expired(t: StoredTokens) -> bool:
    return t.expires_at <= int(time.time()) + REFRESH_BUFFER_SECONDS


class CallbackServer:
    """Tiny loopback HTTP server that accepts /callback?access_token=...
    and forwards parsed tokens to the supplied callback. Bind only to 127.0.0.1."""

    def __init__(self, port: int, on_tokens: Callable[[StoredTokens], None]):
        self._port = port
        self._on_tokens = on_tokens
        self._httpd: socketserver.TCPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        srv = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urllib.parse.urlparse(self.path)
                if parsed.path != "/callback":
                    self.send_response(404)
                    self.end_headers()
                    return
                params = urllib.parse.parse_qs(parsed.query)
                try:
                    access = params["access_token"][0]
                    refresh = params["refresh_token"][0]
                    expires_at = int(params["expires_at"][0])
                except (KeyError, IndexError, ValueError):
                    self.send_response(400)
                    self.end_headers()
                    return
                tokens = StoredTokens(access, refresh, expires_at)
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(
                    "<!doctype html><meta charset='utf-8'>"
                    "<h2>✓ 로그인 완료</h2><p>이 창을 닫으셔도 됩니다.</p>"
                    .encode("utf-8")
                )
                srv._on_tokens(tokens)

            def log_message(self, fmt, *args):
                pass

        class _ReusableServer(socketserver.TCPServer):
            allow_reuse_address = True

        self._httpd = _ReusableServer(("127.0.0.1", self._port), Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        httpd = self._httpd
        self._httpd = None
        self._thread = None
        if httpd is None:
            return
        # Run shutdown in a separate thread — calling shutdown() from the
        # server thread itself (e.g. inside a request handler) would deadlock.
        threading.Thread(
            target=lambda: (httpd.shutdown(), httpd.server_close()),
            daemon=True,
        ).start()


def open_login_browser() -> None:
    callback = f"http://localhost:{CALLBACK_PORT}/callback"
    url = (
        f"{AUTH_BASE_URL}?desktop=1&callback={urllib.parse.quote(callback, safe='')}"
    )
    webbrowser.open(url)


@dataclass(frozen=True)
class Profile:
    display_name: str
    email: str

    @property
    def initial(self) -> str:
        return self.display_name[:1].upper() if self.display_name else "?"


def fetch_profile(tokens: StoredTokens) -> Profile:
    """Decode user info from the JWT access token. Supabase access tokens are
    JWTs with `email` and `user_metadata` claims."""
    import base64

    parts = tokens.access_token.split(".")
    if len(parts) < 2:
        return Profile(display_name="사용자", email="")
    payload_b64 = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(payload_b64))
    except Exception:
        return Profile(display_name="사용자", email="")
    email = payload.get("email", "")
    meta = payload.get("user_metadata", {}) or {}
    full_name = meta.get("full_name") or email.split("@")[0] or "사용자"
    return Profile(display_name=full_name, email=email)


def refresh_tokens(t: StoredTokens) -> StoredTokens | None:
    """POST to Supabase /auth/v1/token?grant_type=refresh_token."""
    import urllib.error
    import urllib.request

    if not SUPABASE_ANON_KEY:
        return None
    req = urllib.request.Request(
        f"{SUPABASE_URL}/auth/v1/token?grant_type=refresh_token",
        method="POST",
        headers={
            "apikey": SUPABASE_ANON_KEY,
            "Authorization": f"Bearer {SUPABASE_ANON_KEY}",
            "Content-Type": "application/json",
        },
        data=json.dumps({"refresh_token": t.refresh_token}).encode("utf-8"),
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError):
        return None
    try:
        return StoredTokens(
            access_token=body["access_token"],
            refresh_token=body["refresh_token"],
            expires_at=int(body["expires_at"]),
        )
    except (KeyError, ValueError):
        return None
