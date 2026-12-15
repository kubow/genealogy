#!/usr/bin/env python3
"""Run both dev servers from one command (for tools that allow a single dev command).

- Flask editor (read/write, auto-restarts on Python changes)
- Static site preview via serve_docs.py (rebuilds _site/ and reloads the tab)

Output of each is prefixed with [flask] / [site]. Ctrl+C, or either server
exiting, stops both.
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def pump(name: str, proc: subprocess.Popen) -> None:
    assert proc.stdout is not None
    for line in proc.stdout:
        sys.stdout.write(f"[{name}] {line}")
        sys.stdout.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Flask editor and the static site preview together")
    parser.add_argument("--host", default="127.0.0.1", help="Host both servers bind to")
    parser.add_argument("--flask-port", type=int, default=5000, help="Port for the Flask editor")
    parser.add_argument("--site-port", type=int, default=8000, help="Port for the static site preview")
    args = parser.parse_args()

    py = sys.executable
    commands = {
        "flask": [py, "-m", "flask", "--app", "app.flask_app", "run", "--debug",
                  "--host", args.host, "--port", str(args.flask_port)],
        "site": [py, str(ROOT / "scripts" / "serve_docs.py"),
                 "--host", args.host, "--port", str(args.site_port)],
    }
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}

    procs: dict[str, subprocess.Popen] = {}
    for name, cmd in commands.items():
        procs[name] = subprocess.Popen(
            cmd, cwd=ROOT, env=env, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            start_new_session=True,  # own process group, so Flask's reloader child dies too
        )
        threading.Thread(target=pump, args=(name, procs[name]), daemon=True).start()

    print(f"[dev] Flask editor:  http://{args.host}:{args.flask_port}", flush=True)
    print(f"[dev] Static site:   http://{args.host}:{args.site_port}", flush=True)

    def stop_all(*_args) -> None:
        for proc in procs.values():
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        for proc in procs.values():
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)

    def on_signal(*_args) -> None:
        raise KeyboardInterrupt

    # Handle INT/TERM/HUP the same way (IDE stop buttons send TERM or HUP, and
    # SIGINT is ignored by default when the launcher runs as a background job).
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, on_signal)
    try:
        # Return as soon as either server exits.
        done = threading.Event()
        for proc in procs.values():
            threading.Thread(target=lambda p=proc: (p.wait(), done.set()), daemon=True).start()
        done.wait()
        for name, proc in procs.items():
            if proc.poll() is not None:
                print(f"[dev] {name} exited with code {proc.returncode}; stopping the other server", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        stop_all()


if __name__ == "__main__":
    main()
