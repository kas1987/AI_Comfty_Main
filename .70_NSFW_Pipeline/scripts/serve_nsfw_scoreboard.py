#!/usr/bin/env python3
"""Serve NSFW challenge scoreboard + images over HTTP (file:// blocks images)."""
from __future__ import annotations

import argparse
import functools
import json
import mimetypes
import sys
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

SCRIPT_DIR = Path(__file__).resolve().parent
ART_OUTPUT = Path(r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot")
PIPE_OUTPUT = Path(r"D:\.000_AI_Studio_Lib\media\archive\pipeline_migration_2026-10-13")
DEFAULT_PORT = 8788


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, script_dir: Path, **kwargs):
        self.script_dir = script_dir
        super().__init__(*args, directory=str(script_dir), **kwargs)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path in ("/", "/scoreboard", "/scoreboard.html"):
            return self._send_file(self.script_dir / "nsfw_scoreboard.html", "text/html; charset=utf-8")

        if path in ("/manifest.json", "/nsfw_batch_manifest.json"):
            return self._send_file(self.script_dir / "nsfw_batch_manifest.json", "application/json")

        if path == "/nsfw_vlm_scores.json":
            p = self.script_dir / "nsfw_vlm_scores.json"
            if not p.is_file():
                data = b"{}"
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            return self._send_file(p, "application/json")

        if path.startswith("/media/"):
            rel = path[len("/media/") :]
            for root in (ART_OUTPUT, PIPE_OUTPUT):
                target = (root / rel).resolve()
                try:
                    target.relative_to(root.resolve())
                except ValueError:
                    continue
                if target.is_file():
                    ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
                    return self._send_file(target, ctype)
            self.send_error(404, f"Missing image: {rel}")
            return

        return super().do_GET()

    def _send_file(self, path: Path, content_type: str):
        if not path.is_file():
            self.send_error(404, f"Not found: {path.name}")
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args()

    html = SCRIPT_DIR / "nsfw_scoreboard.html"
    manifest = SCRIPT_DIR / "nsfw_batch_manifest.json"
    if not html.is_file() or not manifest.is_file():
        print("Run queue_nsfw_challenges.py first.", file=sys.stderr)
        return 1

    # Refresh HTML embed with latest VLM scores if present
    vlm = {}
    vlm_path = SCRIPT_DIR / "nsfw_vlm_scores.json"
    if vlm_path.is_file():
        vlm = json.loads(vlm_path.read_text(encoding="utf-8"))
    man = json.loads(manifest.read_text(encoding="utf-8"))
    sys.path.insert(0, str(SCRIPT_DIR))
    from queue_nsfw_challenges import write_scoreboard  # noqa: E402

    write_scoreboard(man, vlm)

    handler = functools.partial(Handler, script_dir=SCRIPT_DIR)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"NSFW scoreboard: {url}")
    print(f"Images from: {ART_OUTPUT} (and {PIPE_OUTPUT})")
    print("Ctrl+C to stop.")

    if not args.no_open:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
