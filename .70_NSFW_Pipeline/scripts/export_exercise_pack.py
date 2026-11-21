#!/usr/bin/env python3
"""Export a Hub Prompt Exercise into a Manual Analysis Pack (API graphs + CARD)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from comfyui_harness.manual_analysis import export_exercise_pack  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("exercise_id", help="Prompt Exercise id from exercises.db / miga metadata")
    ap.add_argument("--pack-id", default=None, help="Destination pack folder name")
    ap.add_argument(
        "--char-keys",
        nargs="*",
        default=None,
        help="Optional labels for axis values (same order as runs)",
    )
    args = ap.parse_args()
    result = export_exercise_pack(
        args.exercise_id,
        pack_id=args.pack_id,
        char_keys=args.char_keys,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
