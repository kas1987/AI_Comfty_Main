#!/usr/bin/env python3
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
    / "breast_hang_lora_seeds"
    / "SCORES.json"
)


def main() -> int:
    data = json.loads(SCORES.read_text(encoding="utf-8"))
    for s in data["scores"]:
        note = (
            f"breast_hang_lora_seeds {s['phase']} | {s['ckpt']} | {s['key']} | "
            f"size={s['size']} hang={s['hang']} eth={s['eth']} anat={s['anatomy']} | {s['notes']}"
        )
        ev = from_human(
            s["run_id"],
            s["overall"],
            traits={
                "size": float(s["size"]),
                "hang": float(s["hang"]),
                "anatomy": float(s["anatomy"]),
                "eth": float(s["eth"]),
                "pose": float(s["pose"]),
            },
            notes=note,
            provenance=review_record_provenance(
                data, source_ref=SCORES.relative_to(_PIPELINE).as_posix()
            ),
        )
        print(
            s["run_id"],
            record_evidence(MIGA_DB, ev),
            s["overall"],
            s["phase"],
            s["key"],
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
