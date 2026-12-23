"""
Background launcher for Chain Book Forge.

Why this file exists:
    `pythonw.exe` started from `start ""` has sys.stdout / sys.stderr = None.
    run.py prints startup lines and uvicorn logs to stderr, so the process
    dies instantly with no window and no error message. This launcher
    redirects both streams to logs/server.log first, then runs run.py.

Usage:
    pythonw launch_bg.py --host 127.0.0.1 --port 7860
    pythonw launch_bg.py --host 127.0.0.1 --port 7860 --no-browser
"""
from __future__ import annotations

import datetime
import os
import socket
import sys
import threading
import time
import traceback
import webbrowser

BASE = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(BASE, "logs")
LOG_PATH = os.path.join(LOG_DIR, "server.log")


def _open_log():
    os.makedirs(LOG_DIR, exist_ok=True)
    fh = open(LOG_PATH, "a", encoding="utf-8", buffering=1)
    fh.write("\n" + "=" * 60 + "\n")
    fh.write(f"start {datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n")
    fh.write("=" * 60 + "\n")
    return fh


def _arg(name: str, default: str) -> str:
    try:
        i = sys.argv.index(name)
        return sys.argv[i + 1]
    except (ValueError, IndexError):
        return default


def _port_up(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except OSError:
        return False


def _open_browser_when_ready(host: str, port: int, timeout: float = 25.0) -> None:
    url = f"http://{host}:{port}/"
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _port_up(host, port):
            try:
                webbrowser.open(url)
            except Exception:                                  # noqa: BLE001
                pass
            return
        time.sleep(0.35)


def main() -> None:
    os.chdir(BASE)
    log = _open_log()
    sys.stdout = log
    sys.stderr = log

    host = _arg("--host", "127.0.0.1")
    port = int(_arg("--port", "7860"))
    want_browser = "--no-browser" not in sys.argv

    # Single instance: if the port already answers, just open the browser.
    if _port_up(host, port):
        print(f"[launcher] server already running on http://{host}:{port}/ - opening browser")
        if want_browser:
            try:
                webbrowser.open(f"http://{host}:{port}/")
            except Exception:                                  # noqa: BLE001
                pass
        return

    if want_browser:
        threading.Thread(target=_open_browser_when_ready, args=(host, port),
                         daemon=True).start()

    sys.argv = ["run.py", "--host", host, "--port", str(port)]
    try:
        import runpy
        runpy.run_path(os.path.join(BASE, "run.py"), run_name="__main__")
    except SystemExit:
        raise
    except BaseException:                                      # noqa: BLE001
        print("\n=== LAUNCHER CRASH ===")
        print(traceback.format_exc())
        log.flush()


if __name__ == "__main__":
    main()
