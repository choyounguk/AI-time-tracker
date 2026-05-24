"""Subcommand dispatcher for the desktop tracker.

Usage:
    uv run python -m desktop.cli register
    uv run python -m desktop.cli run
    uv run python -m desktop.cli list-apps
    uv run python -m desktop.cli today
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from desktop.db import connect
from desktop.repositories import (
    add_app,
    list_active_apps,
    total_seconds_by_date,
    get_app_by_id,
)
from desktop.tracker import Tracker

DEFAULT_DB_PATH = Path(__file__).parent.parent.parent / "data" / "tracker.db"


def cmd_register(args: argparse.Namespace) -> int:
    from desktop.windows_api import list_running_processes

    processes = list_running_processes()
    if not processes:
        print("실행 중인 프로세스를 찾을 수 없습니다.")
        return 1

    for i, (proc_name, display) in enumerate(processes, 1):
        print(f"{i:4}. {proc_name:30}  ({display})")

    raw = input(
        "\n등록할 번호 (콤마로 여러 개, 빈 값이면 취소): "
    ).strip()
    if not raw:
        print("취소됨.")
        return 0

    try:
        indices = [int(x.strip()) for x in raw.split(",")]
    except ValueError:
        print("숫자만 입력하세요.")
        return 1

    conn = connect(DEFAULT_DB_PATH)
    try:
        for idx in indices:
            if not (1 <= idx <= len(processes)):
                print(f"범위를 벗어남: {idx}")
                continue
            proc_name, display = processes[idx - 1]
            try:
                add_app(conn, process_name=proc_name, display_name=display)
                print(f"등록됨: {proc_name} ({display})")
            except Exception as e:
                print(f"실패 ({proc_name}): {e}")
    finally:
        conn.close()
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    conn = connect(DEFAULT_DB_PATH)
    try:
        tracker = Tracker(conn)
        tracker.run()
    finally:
        conn.close()
    return 0


def cmd_list_apps(args: argparse.Namespace) -> int:
    conn = connect(DEFAULT_DB_PATH)
    try:
        apps = list_active_apps(conn)
        if not apps:
            print("등록된 앱이 없습니다.")
            return 0
        for app in apps:
            print(f"{app.id:4}  {app.process_name:30}  {app.display_name}")
    finally:
        conn.close()
    return 0


def cmd_gui(args: argparse.Namespace) -> int:
    from desktop.gui.app import run
    return run()


def cmd_today(args: argparse.Namespace) -> int:
    conn = connect(DEFAULT_DB_PATH)
    try:
        today_str = date.today().isoformat()
        totals = total_seconds_by_date(conn, today_str)
        if not totals:
            print(f"오늘({today_str}) 기록 없음.")
            return 0

        print(f"=== 오늘 사용 시간 ({today_str}) ===")
        for app_id, secs in sorted(totals.items(), key=lambda x: -x[1]):
            app = get_app_by_id(conn, app_id)
            name = app.display_name if app else f"app_id={app_id}"
            mins, ssecs = divmod(secs, 60)
            print(f"{name:30}  {mins:3}분 {ssecs:2}초")
    finally:
        conn.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    # Make Korean output render correctly on Windows consoles (cp949 default).
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(prog="desktop.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("register", help="실행 중인 프로세스에서 추적할 앱 선택")
    sub.add_parser("run", help="트래커 시작 (Ctrl+C로 종료)")
    sub.add_parser("list-apps", help="등록된 앱 목록")
    sub.add_parser("today", help="오늘 사용 시간 요약")
    sub.add_parser("gui", help="GUI 모드로 실행")

    args = parser.parse_args(argv)

    handlers = {
        "register": cmd_register,
        "run": cmd_run,
        "list-apps": cmd_list_apps,
        "today": cmd_today,
        "gui": cmd_gui,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
