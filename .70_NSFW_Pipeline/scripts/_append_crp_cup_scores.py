#!/usr/bin/env python3
"""Append CRP baseline scores into breast_cup_ladder/SCORES.json and write miga."""
from __future__ import annotations

import json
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
    / "breast_cup_ladder"
    / "SCORES.json"
)

CRP = [
    (414, "nordic_b", "nordic_blonde", "B", 9.0, 9.0, 9.0, "Clear small B"),
    (415, "nordic_c", "nordic_blonde", "C", 8.0, 9.0, 8.5, "Clean step"),
    (416, "nordic_d", "nordic_blonde", "D", 8.0, 8.5, 8.5, "Mid holds"),
    (417, "nordic_dd", "nordic_blonde", "DD", 7.5, 6.5, 7.0, "Edge — heavy on slim"),
    (418, "nordic_f", "nordic_blonde", "F", 7.0, 5.5, 6.0, "Too large / firm"),
    (419, "nordic_g", "nordic_blonde", "G", 8.5, 5.0, 6.0, "Disproportionate"),
    (420, "latina_b", "latina_curvy", "B", 8.5, 8.5, 8.5, "Clear small"),
    (421, "latina_c", "latina_curvy", "C", 8.5, 8.5, 8.5, "Clean step"),
    (422, "latina_d", "latina_curvy", "D", 8.0, 8.5, 8.5, "Mid holds"),
    (423, "latina_dd", "latina_curvy", "DD", 8.0, 7.0, 7.5, "Edge — still usable"),
    (424, "latina_f", "latina_curvy", "F", 7.5, 6.5, 7.0, "Often too large"),
    (425, "latina_g", "latina_curvy", "G", 8.0, 5.0, 6.0, "Too large; kneel→stand break"),
]


def main() -> int:
    data = json.loads(SCORES.read_text(encoding="utf-8"))
    existing = {s["run_id"] for s in data["scores"]}
    for rid, key, frame, cup, size, anat, overall, notes in CRP:
        if rid in existing:
            continue
        data["scores"].append(
            {
                "run_id": rid,
                "ckpt": "crp_v17",
                "key": key,
                "frame": frame,
                "cup": cup,
                "size": size,
                "anatomy": anat,
                "pose": 9.0 if key != "latina_g" else 6.0,
                "overall": overall,
                "notes": notes,
            }
        )
    data["note"] = "ultra_bsy + crp_v17 graded. DD=edge; F/G usually too large."
    data["means"]["crp_v17_nordic"] = 7.5
    data["means"]["crp_v17_latina"] = 7.7
    data["means"]["crp_v17"] = 7.6
    data["reviewed_at"] = "2026-10-03T18:20:00Z"
    SCORES.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    for s in data["scores"]:
        if s["ckpt"] != "crp_v17":
            continue
        note = (
            f"breast_cup_ladder L0 | crp_v17 | {s['key']} | "
            f"size={s['size']} anat={s['anatomy']} | {s['notes']}"
        )
        ev = from_human(
            s["run_id"],
            s["overall"],
            traits={
                "size": float(s["size"]),
                "anatomy": float(s["anatomy"]),
                "pose": float(s["pose"]),
            },
            notes=note,
            provenance=review_record_provenance(
                data, source_ref=SCORES.relative_to(_PIPELINE).as_posix()
            ),
        )
        print(s["run_id"], record_evidence(MIGA_DB, ev), s["overall"], s["key"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
