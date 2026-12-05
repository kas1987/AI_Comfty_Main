"""Launch, inspect, ensure, or stop one declared ComfyUI profile."""
from __future__ import annotations
import argparse
from dataclasses import asdict
import json
import os
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from comfyui.profiles import build_argv, get_profile
from comfyui.lifecycle import check, ensure, stop

def main(argv=None):
    parser = argparse.ArgumentParser(description='Manage a CUI ComfyUI profile.')
    parser.add_argument('profile', choices=('art', 'audio', 'studio'))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--print-argv', action='store_true')
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--ensure', action='store_true')
    mode.add_argument('--stop', action='store_true')
    mode.add_argument('--port', action='store_true')
    parser.add_argument('--timeout', type=float, default=180.0)
    args = parser.parse_args(argv)
    os.environ["CHROMATIC_ROUTER_DISABLED"] = "1"
    profile = get_profile(args.profile)
    if args.port:
        print(profile.port)
        return 0
    if args.print_argv:
        print(json.dumps({'profile': profile.name, 'argv': build_argv(profile, interactive=True)}, indent=2))
        return 0
    if args.check:
        report = check(profile, timeout=min(args.timeout, 10.0))
        print(json.dumps(asdict(report), indent=2))
        return 0 if report.ready else 1
    if args.stop:
        code, result = stop(profile)
        print(json.dumps(result, indent=2))
        return code
    code, result, proc = ensure(profile, interactive=not args.ensure, timeout=args.timeout)
    print(json.dumps(result, indent=2), flush=True)
    if not args.ensure and code == 0 and proc is not None:
        return proc.wait()
    return code

if __name__ == '__main__':
    raise SystemExit(main())
