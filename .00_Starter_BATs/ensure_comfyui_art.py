"""Compatibility adapter for headless Art profile startup."""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from comfyui.lifecycle import ensure
from comfyui.profiles import ART, build_argv


def art_argv():
    return build_argv(ART, interactive=False)

def _router_holder_blocks_art() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8795/status", timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return str(data.get("holder") or "").lower() in {"lmstudio", "ollama", "mixed"}
    except (OSError, urllib.error.URLError, ValueError):
        return False


def main(argv=None):
    parser = argparse.ArgumentParser(description='Ensure ComfyUI-Art is up, headless.')
    parser.add_argument('--print-argv', action='store_true')
    parser.add_argument('--status', action='store_true')
    parser.add_argument('--watchdog', action='store_true')
    parser.add_argument('--timeout', type=float, default=180.0)
    args = parser.parse_args(argv)
    os.environ["CHROMATIC_ROUTER_DISABLED"] = "1"
    if args.print_argv:
        command = art_argv()
        print(json.dumps({'argv': command, 'auto_launch': '--auto-launch' in command}, indent=2))
        return 0
    if args.watchdog and _router_holder_blocks_art():
        print(json.dumps({'ready': False, 'spawned': False, 'detail': 'skipped: GPU held by lmstudio/ollama'}))
        return 0
    code, result, _ = ensure(ART, timeout=args.timeout, status_only=args.status)
    result['url'] = ART.url
    result['log'] = str(ROOT / 'ComfyUI-Art' / 'user' / 'comfyui_art_headless.log')
    print(json.dumps(result, indent=2))
    return code

if __name__ == '__main__':
    raise SystemExit(main())
