#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.db import MIGA_DB
from comfyui_harness.score_evidence import from_human, record_evidence, review_record_provenance

SCORES = (
    _PIPELINE / "manual_analysis" / "matrices" / "eth_bare_ultrathin" / "SCORES.json"
)


def score_plan(data: dict, miga_db: Path = MIGA_DB) -> dict:
    score_rows = data.get("scores", [])
    run_ids = sorted({int(score["run_id"]) for score in score_rows})
    conn = sqlite3.connect(str(miga_db))
    try:
        runs = {
            int(row[0]): (row[1], row[2])
            for row in conn.execute(
                f"SELECT id, status, output_path FROM generation_runs WHERE id IN ({','.join('?' for _ in run_ids)})",
                run_ids,
            )
        } if run_ids else {}
        existing = {
            int(row[0])
            for row in conn.execute(
                f"SELECT DISTINCT run_id FROM run_scores WHERE run_id IN ({','.join('?' for _ in run_ids)})",
                run_ids,
            )
        } if run_ids else set()
    finally:
        conn.close()

    candidates = []
    skipped: dict[str, int] = {}
    for score in score_rows:
        run_id = int(score["run_id"])
        if run_id in existing:
            reason = "already_scored"
        elif run_id not in runs:
            reason = "missing_run"
        elif runs[run_id][0] != "completed" or not runs[run_id][1]:
            reason = "run_not_completed_with_output"
        else:
            candidates.append(score)
            continue
        skipped[reason] = skipped.get(reason, 0) + 1
    return {"candidates": candidates, "skipped": dict(sorted(skipped.items()))}


def apply_score_plan(data: dict, plan: dict, miga_db: Path = MIGA_DB) -> list[int]:
    added: list[int] = []
    for s in plan["candidates"]:
        note = f"eth_bare_ultrathin L0 | {s['key']} | {s['notes']}"
        ev = from_human(
            s["run_id"],
            s["overall"],
            traits={"ethnicity": float(s["eth"]), "pose": float(s["pose"])},
            notes=note,
            provenance=review_record_provenance(
                data, source_ref=SCORES.relative_to(_PIPELINE).as_posix()
            ),
        )
        added.append(record_evidence(miga_db, ev))
    return added


def main() -> int:
    parser = argparse.ArgumentParser(description="Import missing ultrathin score evidence from SCORES.json")
    parser.add_argument("--apply", action="store_true", help="Write missing Miga Score Evidence; default is dry-run")
    args = parser.parse_args()
    data = json.loads(SCORES.read_text(encoding="utf-8"))
    plan = score_plan(data)
    added = apply_score_plan(data, plan) if args.apply else []
    print(json.dumps({
        "mode": "apply" if args.apply else "dry_run",
        "score_records": len(data.get("scores", [])),
        "would_import": len(plan["candidates"]),
        "imported": len(added),
        "miga_score_ids": added,
        "skipped": plan["skipped"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
