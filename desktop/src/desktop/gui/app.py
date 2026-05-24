"""QApplication bootstrap and top-level wiring."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from desktop.db import connect
from desktop.gui import auth, settings_store, theme
from desktop.gui.login_waiting import LoginWaitingWindow
from desktop.gui.main_window import MainWindow
from desktop.gui.paths import db_path
from desktop.gui.splash_window import SplashWindow
from desktop.gui.tracker_worker import make_worker_thread
from desktop.gui.tray import Tray


def _load_titan_font() -> str | None:
    font_file = Path(__file__).parent / "fonts" / "TitanOne-Regular.ttf"
    if not font_file.exists():
        return None
    font_id = QFontDatabase.addApplicationFont(str(font_file))
    if font_id < 0:
        return None
    families = QFontDatabase.applicationFontFamilies(font_id)
    return families[0] if families else None


class _AppController(QObject):
    """Holds references and orchestrates the splash → login → main transitions."""

    _tokens_received = Signal(object)  # auth.StoredTokens — emitted from any thread

    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self._tokens_received.connect(self._handle_tokens, Qt.ConnectionType.QueuedConnection)
        self.splash: SplashWindow | None = None
        self.waiting: LoginWaitingWindow | None = None
        self.callback_server: auth.CallbackServer | None = None
        self.main_window: MainWindow | None = None
        self.tracker_thread = None
        self.tracker_worker = None
        self.tray: Tray | None = None
        self.timeout_timer: QTimer | None = None

    # ---- Entry ----

    def start(self) -> None:
        tokens = auth.load_tokens()
        if tokens is None:
            self._show_splash()
            return
        if auth.is_expired(tokens):
            refreshed = auth.refresh_tokens(tokens)
            if refreshed is None:
                auth.clear_tokens()
                self._show_splash()
                return
            auth.save_tokens(refreshed)
        self._enter_main()

    # ---- Splash ----

    def _show_splash(self) -> None:
        self.splash = SplashWindow()
        self.splash.start_clicked.connect(self._on_start_clicked)
        self.splash.closed_without_start.connect(self.app.quit)
        self.splash.show()

    def _on_start_clicked(self) -> None:
        if self.splash is not None:
            self.splash.close()
            self.splash = None
        self._show_waiting_and_start_login()

    # ---- Login waiting ----

    def _show_waiting_and_start_login(self) -> None:
        self.waiting = LoginWaitingWindow()
        self.waiting.retry_clicked.connect(auth.open_login_browser)
        self.waiting.cancel_clicked.connect(self._cancel_login)
        self.waiting.show()

        self.callback_server = auth.CallbackServer(
            port=auth.CALLBACK_PORT, on_tokens=self._on_tokens_received
        )
        self.callback_server.start()
        auth.open_login_browser()

        self.timeout_timer = QTimer(self.app)
        self.timeout_timer.setSingleShot(True)
        self.timeout_timer.setInterval(5 * 60 * 1000)
        self.timeout_timer.timeout.connect(self._on_login_timeout)
        self.timeout_timer.start()

    def _on_tokens_received(self, tokens: auth.StoredTokens) -> None:
        # Called from the callback-server thread — marshal to GUI via signal.
        self._tokens_received.emit(tokens)

    def _handle_tokens(self, tokens) -> None:
        try:
            auth.save_tokens(tokens)
            if self.callback_server:
                self.callback_server.stop()
                self.callback_server = None
            if self.timeout_timer:
                self.timeout_timer.stop()
                self.timeout_timer = None
            if self.waiting:
                self.waiting.close()
                self.waiting = None
            self._enter_main()
        except Exception as e:
            import traceback
            print("ERROR in _handle_tokens:", e)
            traceback.print_exc()

    def _cancel_login(self) -> None:
        if self.callback_server:
            self.callback_server.stop()
            self.callback_server = None
        if self.timeout_timer:
            self.timeout_timer.stop()
            self.timeout_timer = None
        if self.waiting:
            self.waiting.close()
            self.waiting = None
        self._show_splash()

    def _on_login_timeout(self) -> None:
        self._cancel_login()

    # ---- Main ----

    def _enter_main(self) -> None:
        db = db_path()
        connect(db).close()

        self.main_window = MainWindow(db_path=db)
        self.tracker_thread, self.tracker_worker = make_worker_thread(db)
        self.tracker_worker.tick.connect(self.main_window.today_tab.handle_tick)
        # stop() must run on the GUI thread synchronously — the worker thread is
        # blocked in start_loop() and won't process queued slot calls.
        self.app.aboutToQuit.connect(
            self.tracker_worker.stop, Qt.ConnectionType.DirectConnection
        )
        self.app.aboutToQuit.connect(self.tracker_thread.quit)
        self.app.aboutToQuit.connect(self.tracker_thread.wait)
        self.tracker_thread.start()

        win = self.main_window

        def _on_apps_added(_n: int):
            win.today_tab.reload_apps()
            win.tabs.setCurrentWidget(win.today_tab)
            win.settings_tab.apps_panel.reload()

        win.add_app_tab.apps_registered.connect(_on_apps_added)
        win.settings_tab.display_panel.theme_changed.connect(
            lambda t: theme.apply(self.app, t)
        )
        win.settings_tab.apps_panel.apps_changed.connect(win.today_tab.reload_apps)
        win.settings_tab.logout_requested.connect(self._logout)
        win.today_tab.quit_requested.connect(self.app.quit)

        self.tray = Tray()
        self.tray.show_window_requested.connect(self._toggle_main_window)
        self.tray.pause_toggled.connect(self._on_pause_toggled)
        self.tray.quit_requested.connect(self.app.quit)

        tokens = auth.load_tokens()
        if tokens is not None:
            profile = auth.fetch_profile(tokens)
            win.today_tab.set_nickname(profile.display_name)
            win.settings_tab.profile_panel.set_profile(
                display_name=profile.display_name,
                email=profile.email,
                avatar_initial=profile.initial,
            )
        else:
            win.today_tab.set_nickname("사용자")

        win.today_tab.reload_apps()
        win.show()

    def _toggle_main_window(self) -> None:
        w = self.main_window
        if not w:
            return
        if w.isVisible():
            w.hide()
        else:
            w.showNormal()
            w.raise_()
            w.activateWindow()

    def _on_pause_toggled(self, paused: bool) -> None:
        if not self.tracker_worker:
            return
        if paused:
            self.tracker_worker.pause()
        else:
            self.tracker_worker.resume()
        if self.main_window:
            self.main_window.today_tab.set_paused(paused)

    # ---- Logout ----

    def _logout(self) -> None:
        auth.clear_tokens()
        if self.tracker_worker:
            self.tracker_worker.stop()
        if self.tracker_thread:
            self.tracker_thread.quit()
            self.tracker_thread.wait()
        self.tracker_worker = None
        self.tracker_thread = None
        if self.tray:
            self.tray._tray.hide()
            self.tray = None
        if self.main_window:
            self.main_window.close()
            self.main_window = None
        self._show_splash()


def run() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    _load_titan_font()
    theme.apply(app, settings_store.load().theme)
    controller = _AppController(app)
    controller.start()
    return app.exec()
