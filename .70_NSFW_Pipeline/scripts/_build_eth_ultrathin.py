#!/usr/bin/env python3
"""Build eth_bare_ultrathin MATRIX from eth_bare_baseline subjects."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "manual_analysis" / "matrices" / "eth_bare_baseline" / "MATRIX.json"
OUT = ROOT / "manual_analysis" / "matrices" / "eth_bare_ultrathin"


def ultrathin(subj: str) -> str:
    s = re.sub(r"\([^)]+:[0-9.]+\)\s*,?\s*", "", subj)
    parts = [p.strip() for p in s.split(",") if p.strip()]
    drop = {
        "1girl",
        "asian woman",
        "hispanic woman",
        "african american woman",
        "south asian woman",
        "biracial woman",
        "mixed race woman",
        "arab woman",
        "persian woman",
        "filipino woman",
        "high cheekbones",
        "defined cheekbones",
        "full lips",
        "strong cheekbones",
        "delicate features",
        "small nose",
        "soft features",
        "defined jawline",
        "almond eyes",
        "strong brows",
        "defined brows",
        "natural makeup",
        "wide nose",
        "sharp jaw",
    }
    kept: list[str] = []
    for p in parts:
        low = p.lower()
        if low in drop:
            continue
        if "complexion" in low or "sun-kissed" in low:
            continue
        if "porcelain" in low and any("skin" in k.lower() for k in kept):
            continue
        if "skin" in low and any("skin" in k.lower() for k in kept):
            continue
        kept.append(p)
    return ", ".join(["1girl"] + [p for p in kept if p.lower() != "1girl"])


def main() -> None:
    m = json.loads(SRC.read_text(encoding="utf-8"))
    subjects = []
    for s in m["subjects"]:
        subjects.append(
            {
                "key": s["key"],
                "label": s.get("label", s["key"]),
                "subject": ultrathin(s["subject"]),
                "neg_opposite": "",
            }
        )
    matrix = {
        "id": "eth_bare_ultrathin",
        "version": 1,
        "updated_at": "2026-10-03",
        "hypothesis": (
            "Ultra-thin bare eth: all 15 cards, no opposite NEGs, no weighted skin stacks — "
            "minimal subject + shared short NEG. Hold test without counter-forcing."
        ),
        "related": {
            "parent": "eth_bare_baseline",
            "scored_baseline": "manual_analysis/matrices/eth_bare_baseline/GRADES.md",
        },
        "lock": m["lock"],
        "quality": "raw photo, photorealistic, nsfw",
        "camera": "beach, golden hour, 50mm",
        "neg_base": "worst quality, anime, cartoon, man, penis, clothes, bikini, watermark",
        "subjects": subjects,
        "phases": [
            {
                "id": "L0_ultrathin",
                "axis": "subject",
                "act": "1girl, solo, nude, kneeling, hands on thighs, looking at viewer, full body",
                "breast_token": None,
                "use_opposite_neg": False,
                "per_subject_neg": True,
                "as_exercise": False,
                "grade": "ethnicity_readable_ultrathin",
                "notes": "No per-card opposite NEG. No perky/implants NEG. Weights stripped from subject.",
            }
        ],
        "run": {
            "script": "scripts/run_focus_matrix.py",
            "session_prefix": "eth_bare_ultrathin",
            "default_phases": ["L0_ultrathin"],
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "MATRIX.json").write_text(
        json.dumps(matrix, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (OUT / "README.md").write_text(
        "# eth_bare_ultrathin\n\n"
        "Strip test vs `eth_bare_baseline`: no opposite NEGs, no `(skin:1.x)` weights.\n\n"
        "```text\n"
        "python scripts/run_focus_matrix.py "
        "--matrix manual_analysis/matrices/eth_bare_ultrathin/MATRIX.json --queue --wait\n"
        "```\n",
        encoding="utf-8",
    )
    for s in subjects:
        print(f"{s['key']:22} {s['subject']}")


if __name__ == "__main__":
    main()
