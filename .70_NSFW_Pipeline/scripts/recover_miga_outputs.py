#!/usr/bin/env python3
"""Report or attach retained PNG paths to exact matching nonterminal Miga runs."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.output_recovery import (  # noqa: E402
    apply_recovered_outputs,
    discover_recoverable_outputs,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Attach exact output paths; preserve run status")
    parser.add_argument("--json", action="store_true", help="Include candidate run IDs and paths")
    args = parser.parse_args()
    plan = discover_recoverable_outputs()
    result = plan.summary()
    if args.apply:
        result["apply"] = apply_recovered_outputs(plan.candidates)
    else:
        result["apply"] = {"applied_count": 0, "dry_run": True}
    if not args.json:
        result.pop("candidates", None)
        if "apply" in result:
            result["apply"].pop("applied_run_ids", None)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
