#!/usr/bin/env python3
"""Run pending intake batches until none remain (or --max N)."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
BATCH_DIR = Path(r"D:\.101_Persona_Metadata_Atlas\_intake_cohorts\batches")
PY = sys.executable
LOG = BATCH_DIR / "loop_log.jsonl"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--max", type=int, default=0, help="Max batches this run (0=all pending)")
    args = ap.parse_args()

    done = 0
    while True:
        idx = json.loads((BATCH_DIR / "index.json").read_text(encoding="utf-8"))
        pending = [b for b in idx["batches"] if b.get("status") == "pending"]
        print(
            f"[{datetime.now(timezone.utc).isoformat()}] "
            f"pending={len(pending)} done_this_run={done}",
            flush=True,
        )
        if not pending:
            print("All batches complete.", flush=True)
            return 0
        if args.max and done >= args.max:
            print(f"Hit --max {args.max}", flush=True)
            return 0

        bid = pending[0]["batch_id"]
        rc = subprocess.call(
            [PY, str(_PIPELINE / "scripts" / "run_intake_batch.py"), "--batch", bid],
            cwd=str(_PIPELINE),
        )
        entry = {
            "at": datetime.now(timezone.utc).isoformat(),
            "batch_id": bid,
            "exit_code": rc,
        }
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        if rc != 0:
            print(f"Batch {bid} failed rc={rc}; stopping loop", flush=True)
            return rc
        done += 1


if __name__ == "__main__":
    raise SystemExit(main())
