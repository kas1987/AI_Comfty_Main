"""Sync Seed Library + Run Index from miga (authoritative).

PNG metadata is recovery only — prefer GenerationRuns so miga has matrix_id /
seed_categories. Use this after orphan repairs or anytime indexes look stale.

  python scripts/hub_indexes.py sync
  python scripts/hub_indexes.py index 3451
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
for p in (_PIPELINE, _SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from comfyui_harness.hub_indexes import index_run, sync_all  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sync", help="Full rebuild from miga")
    p.add_argument("--miga")
    p = sub.add_parser("index", help="Incremental upsert one miga_run_id")
    p.add_argument("miga_run_id", type=int)
    args = ap.parse_args()
    if args.cmd == "sync":
        out = sync_all(miga_path=Path(args.miga) if args.miga else None)
        print(json.dumps(out, indent=2))
        return 0
    print(json.dumps(index_run(int(args.miga_run_id)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
