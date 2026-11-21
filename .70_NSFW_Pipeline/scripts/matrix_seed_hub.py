#!/usr/bin/env python3
"""Matrix Seeding Hub — cockpit + exercise ops on one local server.

Usage:
  python matrix_seed_hub.py serve [--port 8791] [--no-open]
  python matrix_seed_hub.py serve --pane walkthrough
"""
from __future__ import annotations

import argparse
import sys
import webbrowser
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from comfyui_harness.hub_server import DEFAULT_PORT, create_server  # noqa: E402
from comfyui_harness.run_completion import RunCompletionMonitor  # noqa: E402
from db_paths import EXERCISES_DB, HUB_NOTES_DB, MIGA_DB  # noqa: E402

HUB_HTML = _SCRIPTS / "matrix_seed_hub.html"


def cmd_serve(args: argparse.Namespace) -> int:
    if not HUB_HTML.is_file():
        print(f"missing {HUB_HTML}", file=sys.stderr)
        return 2
    server = create_server(args.port)
    completion_monitor = RunCompletionMonitor()
    completion_monitor.start()
    url = f"http://127.0.0.1:{args.port}/"
    if args.pane:
        url += f"?pane={args.pane}"
    if args.exercise:
        sep = "&" if "?" in url else "?"
        url += f"{sep}id={args.exercise}"
    print(f"Matrix Seeding Hub at {url}")
    print(f"exercises db: {EXERCISES_DB}")
    print(f"notes db: {HUB_NOTES_DB}")
    print(f"miga db: {MIGA_DB}")
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped")
    finally:
        completion_monitor.stop()
        server.server_close()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Matrix Seeding Hub")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="Serve cockpit + exercise ops")
    s.add_argument("--port", type=int, default=DEFAULT_PORT)
    s.add_argument("--no-open", action="store_true")
    s.add_argument("--pane", help="Initial pane (walkthrough, glossary, ...)")
    s.add_argument("--exercise", help="Open exercise board with this id")
    s.set_defaults(func=cmd_serve)
    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
