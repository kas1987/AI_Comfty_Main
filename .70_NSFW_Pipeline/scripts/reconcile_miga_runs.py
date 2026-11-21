#!/usr/bin/env python3
"""Audit or reconcile Miga runs against exact terminal ComfyUI history IDs."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.run_completion import reconcile_finished_runs  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Persist exact terminal ComfyUI results to Miga and Run Index (default is report only)",
    )
    parser.add_argument(
        "--history-limit",
        type=int,
        default=100,
        help="Recent ComfyUI history entries to inspect (1–1000)",
    )
    args = parser.parse_args()
    try:
        result = reconcile_finished_runs(
            history_limit=args.history_limit,
            apply=args.apply,
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
