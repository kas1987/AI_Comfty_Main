#!/usr/bin/env python3
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.db import MIGA_DB
from comfyui_harness.score_evidence import from_human, record_evidence, review_record_provenance

SCORES = (
    _PIPELINE
    / "manual_analysis"
    / "matrices"
    / "breast_cup_ladder_lora"
    / "SCORES.json"
)

# overall matches ultra soft pattern (soft≈cup on CRP too)
ROWS = [
    ("nordic_b", "B", 8.5, 9.0, 8.5, "Soft≈cup; B holds"),
    ("nordic_c", "C", 7.5, 9.0, 8.0, "Soft≈cup"),
    ("nordic_d", "D", 8.0, 8.5, 8.0, "Soft≈cup"),
    ("nordic_dd", "DD", 8.5, 6.0, 6.5, "Soft≈cup; over edge"),
    ("nordic_f", "F", 8.0, 5.0, 6.0, "Soft≈cup; too large"),
    ("nordic_g", "G", 8.5, 5.0, 5.5, "Soft≈cup; too large"),
    ("latina_b", "B", 8.0, 8.5, 8.5, "Soft≈cup"),
    ("latina_c", "C", 8.0, 8.5, 8.5, "Soft≈cup"),
    ("latina_d", "D", 8.0, 8.5, 8.5, "Soft≈cup"),
    ("latina_dd", "DD", 8.5, 6.0, 7.0, "Soft≈cup; edge"),
    ("latina_f", "F", 8.0, 5.5, 6.5, "Soft≈cup; too large"),
    ("latina_g", "G", 8.5, 5.0, 6.0, "Soft≈cup; too large"),
]


def main() -> int:
    con = sqlite3.connect(MIGA_DB)
    ids = [
        r[0]
        for r in con.execute(
            """SELECT id FROM generation_runs
               WHERE session_name='breast_cup_ladder_lora_crp_v17_L1_soft_lora'
               ORDER BY id"""
        )
    ]
    if len(ids) != 12:
        raise SystemExit(f"expected 12 soft CRP runs, got {len(ids)}")

    data = json.loads(SCORES.read_text(encoding="utf-8"))
    existing = {s["run_id"] for s in data["scores"]}
    for rid, (key, cup, size, anat, overall, notes) in zip(ids, ROWS, strict=True):
        if rid in existing:
            continue
        row = {
            "run_id": rid,
            "ckpt": "crp_v17",
            "phase": "L1_soft_lora",
            "key": key,
            "cup": cup,
            "size": size,
            "anatomy": anat,
            "pose": 9.0,
            "overall": overall,
            "notes": notes,
        }
        data["scores"].append(row)
        note = (
            f"breast_cup_ladder_lora L1_soft_lora | crp_v17 | {key} | "
            f"size={size} anat={anat} | {notes}"
        )
        ev = from_human(
            rid,
            overall,
            traits={"size": size, "anatomy": anat, "pose": 9.0},
            notes=note,
            provenance=review_record_provenance(
                data, source_ref=SCORES.relative_to(_PIPELINE).as_posix()
            ),
        )
        print(rid, record_evidence(MIGA_DB, ev), overall, key)

    data["means"]["crp_soft"] = 7.2
    data["note"] = (
        "All Yogi arms graded. Soft≈cup on ultra+CRP. "
        "LoRA does not crush B; pushes DD+ over edge; F/G not fixed."
    )
    SCORES.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
