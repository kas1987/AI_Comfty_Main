#!/usr/bin/env python3
"""Manage Manual Analysis Packs (separate from Hub Generation Runs)."""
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

from comfyui_harness.manual_analysis import (  # noqa: E402
    link_pack_to_hub,
    log_manual_output,
    new_manual_pack,
)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_new = sub.add_parser("new", help="Create a blank or Hub-scaffolded pack")
    p_new.add_argument("--pack-id", default=None)
    p_new.add_argument("--hypothesis", default="")
    p_new.add_argument("--tier", default="easy", choices=["easy", "standard", "advanced"])
    p_new.add_argument("--checkpoint", default="")
    p_new.add_argument("--seed", type=int, default=42100)
    p_new.add_argument("--from-exercise", default=None, help="Scaffold from Hub exercise id")

    p_log = sub.add_parser("log", help="Append a manual output path to a pack")
    p_log.add_argument("pack_id")
    p_log.add_argument("output_path")
    p_log.add_argument("--note", default="")

    p_link = sub.add_parser("link", help="Write Hub notes linking pack ↔ exercise/runs")
    p_link.add_argument("pack_id")
    p_link.add_argument("--exercise-id", default=None)
    p_link.add_argument("--run-ids", nargs="*", type=int, default=None)

    args = ap.parse_args()
    if args.cmd == "new":
        out = new_manual_pack(
            pack_id=args.pack_id,
            hypothesis=args.hypothesis,
            tier=args.tier,
            checkpoint=args.checkpoint,
            seed=args.seed,
            from_exercise=args.from_exercise,
        )
    elif args.cmd == "log":
        out = log_manual_output(args.pack_id, output_path=args.output_path, note=args.note)
    else:
        out = link_pack_to_hub(
            args.pack_id,
            exercise_id=args.exercise_id,
            run_ids=args.run_ids,
        )
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
