#!/usr/bin/env python3
"""One-shot: write SCORES.json into miga run_scores as human evidence."""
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
    / "eth_bare_baseline"
    / "SCORES.json"
)


def main() -> int:
    data = json.loads(SCORES.read_text(encoding="utf-8"))
    for s in data["scores"]:
        note = f"eth_bare_baseline L0 | {s['key']} | {s['notes']}"
        ev = from_human(
            s["run_id"],
            s["overall"],
            traits={"ethnicity": float(s["eth"]), "pose": float(s["pose"])},
            notes=note,
            provenance=review_record_provenance(
                data, source_ref=SCORES.relative_to(_PIPELINE).as_posix()
            ),
        )
        rid = record_evidence(MIGA_DB, ev)
        print(s["run_id"], rid, s["overall"], s["key"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
