#!/usr/bin/env python3
"""Probe + consensus-apply one Atlas intake batch (default size 100)."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas")
BATCH_DIR = ATLAS / "_intake_cohorts" / "batches"
PY = sys.executable


def load_index() -> dict:
    path = BATCH_DIR / "index.json"
    if not path.is_file():
        raise SystemExit(f"Missing {path} — run build_intake_batches.py first")
    return json.loads(path.read_text(encoding="utf-8"))


def save_index(index: dict) -> None:
    (BATCH_DIR / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")


def resolve_batch(batch: str | None, *, next_pending: bool) -> tuple[str, Path]:
    index = load_index()
    if next_pending:
        for b in index["batches"]:
            if b.get("status") == "pending":
                return b["batch_id"], Path(b["path"])
        raise SystemExit("No pending batches left")
    if not batch:
        raise SystemExit("Pass --batch batch_00N or --next")
    bid = batch if batch.startswith("batch_") else f"batch_{int(batch):03d}"
    path = BATCH_DIR / f"{bid}.json"
    if not path.is_file():
        raise SystemExit(f"Missing {path}")
    return bid, path


def run(cmd: list[str]) -> int:
    print("+", " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=str(_PIPELINE))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--batch", default=None, help="batch_001 or 1")
    ap.add_argument("--next", action="store_true", help="First pending batch in index")
    ap.add_argument("--probe-only", action="store_true")
    ap.add_argument("--apply-only", action="store_true")
    ap.add_argument("--limit", type=int, default=None, help="Probe only first N of batch")
    args = ap.parse_args()

    bid, cohort = resolve_batch(args.batch, next_pending=args.next)
    print(f"Batch {bid} -> {cohort}")

    index = load_index()
    for b in index["batches"]:
        if b["batch_id"] == bid:
            b["status"] = "running"
            b["started_at"] = datetime.now(timezone.utc).isoformat()
    save_index(index)

    rc = 0
    if not args.apply_only:
        cmd = [
            PY,
            str(_PIPELINE / "scripts" / "atlas_source_probe.py"),
            "--cohort",
            str(cohort),
            "--no-fixtures",
        ]
        if args.limit is not None:
            cmd.extend(["--limit", str(args.limit)])
        rc = run(cmd)
        if rc not in (0, 2):
            _mark(bid, "failed", rc)
            return rc

    if not args.probe_only:
        rc = run(
            [
                PY,
                str(_PIPELINE / "scripts" / "apply_intake_consensus.py"),
                "--cohort",
                str(cohort),
            ]
        )
        if rc != 0:
            _mark(bid, "failed", rc)
            return rc
        run(
            [
                PY,
                str(_PIPELINE / "scripts" / "score_intake_cohort.py"),
                "--cohort",
                str(cohort),
            ]
        )

    _mark(bid, "done", 0)
    # copy score report note into batch status
    apply_latest = ATLAS / "_intake_cohorts" / "CONSENSUS_APPLY_latest.json"
    note = {}
    if apply_latest.is_file():
        a = json.loads(apply_latest.read_text(encoding="utf-8"))
        note = {
            "n_profiles_updated": a.get("n_profiles_updated"),
            "n_field_keys_touched": a.get("n_field_keys_touched"),
        }
    index = load_index()
    for b in index["batches"]:
        if b["batch_id"] == bid:
            b["last_apply"] = note
    save_index(index)
    print(f"Done {bid}", note)
    return 0


def _mark(bid: str, status: str, rc: int) -> None:
    index = load_index()
    for b in index["batches"]:
        if b["batch_id"] == bid:
            b["status"] = status
            b["finished_at"] = datetime.now(timezone.utc).isoformat()
            b["exit_code"] = rc
    save_index(index)


if __name__ == "__main__":
    raise SystemExit(main())
