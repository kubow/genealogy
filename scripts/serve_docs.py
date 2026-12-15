#!/usr/bin/env python3
"""Dev preview of the read-only static site (_site/).

By default it builds _site/, serves it, rebuilds whenever the app, scripts or
canonical data change, and reloads open browser tabs after each rebuild.
Use --no-watch to only serve an existing _site/ as-is.
"""

from __future__ import annotations

import argparse
import http.server
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = ROOT / "_site"

# What the static build reads (see build_static_site in genealogy_builder.py).
WATCH_PATHS = [
    ROOT / "app" / "static",
    ROOT / "app" / "templates",
    ROOT / "scripts" / "genealogy_builder.py",
    ROOT / "data" / "genealogy.json",
    ROOT / "data" / "media",
]

VERSION_PATH = "/__dev/version"
RELOAD_SCRIPT = f"""
<script>
(() => {{
  let seen = null;
  setInterval(async () => {{
    try {{
      const v = await (await fetch("{VERSION_PATH}", {{cache: "no-store"}})).text();
      if (seen !== null && v !== seen) location.reload();
      seen = v;
    }} catch (e) {{}}
  }}, 1000);
}})();
</script>
"""


class BuildState:
    def __init__(self) -> None:
        self.version = 0
        self.lock = threading.Lock()  # held while _site/ is being rewritten

    def build(self) -> bool:
        with self.lock:
            started = time.monotonic()
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "genealogy_builder.py"), "site"],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                print(f"[dev] build FAILED:\n{result.stderr or result.stdout}", flush=True)
                return False
            self.version += 1
            print(f"[dev] rebuilt _site/ in {time.monotonic() - started:.2f}s (v{self.version})", flush=True)
            return True


def snapshot() -> dict[Path, float]:
    mtimes: dict[Path, float] = {}
    for path in WATCH_PATHS:
        if path.is_file():
            mtimes[path] = path.stat().st_mtime
        elif path.is_dir():
            for child in path.rglob("*"):
                if child.is_file() and "__pycache__" not in child.parts:
                    mtimes[child] = child.stat().st_mtime
    return mtimes


def watch(state: BuildState, interval: float) -> None:
    last = snapshot()
    while True:
        time.sleep(interval)
        current = snapshot()
        if current != last:
            changed = sorted({p for p in current.keys() | last.keys() if current.get(p) != last.get(p)})
            names = ", ".join(str(p.relative_to(ROOT)) for p in changed[:3])
            more = f" (+{len(changed) - 3} more)" if len(changed) > 3 else ""
            print(f"[dev] changed: {names}{more}", flush=True)
            last = current
            state.build()


def make_handler(state: BuildState | None):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(SITE_DIR), **kwargs)

        def end_headers(self) -> None:
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, format: str, *args) -> None:
            if state is None:
                super().log_message(format, *args)

        def do_GET(self) -> None:
            if state is None:
                return super().do_GET()
            if self.path == VERSION_PATH:
                return self._send(str(state.version).encode(), "text/plain")
            with state.lock:  # don't serve a half-written _site/
                if self.path.split("?")[0] in ("/", "/index.html"):
                    html = (SITE_DIR / "index.html").read_text(encoding="utf-8")
                    html = html.replace("</body>", RELOAD_SCRIPT + "</body>", 1)
                    return self._send(html.encode("utf-8"), "text/html; charset=utf-8")
                return super().do_GET()

        def _send(self, body: bytes, content_type: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description="Dev preview of the static site in _site/")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind")
    parser.add_argument("--no-watch", action="store_true", help="Only serve the existing _site/; no build, rebuild or reload")
    parser.add_argument("--interval", type=float, default=1.0, help="Seconds between change checks")
    args = parser.parse_args()

    state = None
    if not args.no_watch:
        state = BuildState()
        if not state.build():
            sys.exit(1)
        threading.Thread(target=watch, args=(state, args.interval), daemon=True).start()
    elif not (SITE_DIR / "index.html").is_file():
        sys.exit("_site/ is not built; run scripts/genealogy_builder.py site or drop --no-watch")

    http.server.ThreadingHTTPServer.allow_reuse_address = True
    with http.server.ThreadingHTTPServer((args.host, args.port), make_handler(state)) as httpd:
        mode = "watching for changes, auto-reload on" if state else "static"
        print(f"Serving {SITE_DIR} at http://{args.host}:{args.port} ({mode})", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    main()
