#!/usr/bin/env python3
"""Generate kira_queen_act_prefs_board from characters/kira_queen/character.json."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "manual_analysis"
pack = json.loads((ROOT / "characters" / "kira_queen" / "character.json").read_text(encoding="utf-8"))
lock = pack["prompt_lock"]
subj_base = lock["subject"]
neg_id = lock["neg_identity"]
glue = pack["size_defaults"]["lived_in_glue"]
# Atlas F → very large; keep common size across Triad for this first act board
size_common = "very large natural breasts"

phases_src = [
    {
        "id": "A0_cold_warm_portrait",
        "atlas_act": "non_sexual",
        "axis": "kira_pref_nonsexual",
        "camera": "eye level, upper body, soft window light, 85mm, simple bedroom, candid",
        "act": (
            "1girl, solo, looking at viewer, subtle smile, cold then warm expression, "
            "upper body, portrait"
        ),
        "nude": False,
        "outfit": "wearing elegant black lingerie, sheer robe open",
    },
    {
        "id": "A1_masturbation",
        "atlas_act": "masturbation_only",
        "axis": "kira_pref_masturbation",
        "camera": "eye level, cowboy shot, soft bedroom lamp, candid snapshot",
        "act": (
            "1girl, solo, nude, masturbation, touching herself, looking at viewer, "
            "parted lips, bedroom, cowboy shot"
        ),
        "nude": True,
        "outfit": "",
    },
    {
        "id": "A2_facial_pov",
        "atlas_act": "facial",
        "axis": "kira_pref_facial",
        "camera": "pov, from above, close upper body, soft bedroom light, candid",
        "act": (
            "1girl, solo, nude, pov, facial, cum on face, looking at viewer, "
            "satisfied expression, kneeling, upper body"
        ),
        "nude": True,
        "outfit": "",
    },
    {
        "id": "A3_creampie_afterglow",
        "atlas_act": "creampie",
        "axis": "kira_pref_creampie",
        "camera": "eye level, cowboy shot, messy bed, warm lamp light, candid snapshot",
        "act": (
            "1girl, solo, nude, after sex, creampie, cum drip, lying on bed, "
            "looking at viewer, satisfied, cowboy shot"
        ),
        "nude": True,
        "outfit": "",
    },
    {
        "id": "A4_lesbian_focus",
        "atlas_act": "lesbian_only",
        "axis": "kira_pref_lesbian",
        "camera": "eye level, cowboy shot, soft bedroom light, candid",
        "act": (
            "2girls, lesbian, kissing, nude, primary subject long black hair blue eyes "
            "looking at viewer, cowboy shot"
        ),
        "nude": True,
        "outfit": "",
        "notes": "Second woman under-specified — grade Kira face/body hold",
    },
]

ck_out = []
for ad in pack["ckpt_adapters"].values():
    ck_out.append(
        {
            "id": ad["id"],
            "label": f"{ad['id']} — Kira Queen act prefs",
            "family": ad["family"],
            "checkpoint": ad["checkpoint"],
            "quality": ad["quality"],
            "neg_base": ad["neg_base"],
            "steps": ad["steps"],
            "cfg": ad["cfg"],
            "sampler": ad["sampler"],
            "scheduler": ad["scheduler"],
            "loras": [],
        }
    )

matrix_phases = []
default_ids = []
for ph in phases_src:
    default_ids.append(ph["id"])
    bits = [subj_base]
    if ph.get("outfit"):
        bits.append(ph["outfit"])
    bits.extend([size_common, glue])
    subject = ", ".join(bits)
    neg = neg_id
    if not ph["nude"]:
        neg = neg + ", nude, topless, naked"
    row = {
        "id": ph["id"],
        "axis": ph["axis"],
        "atlas_act": ph["atlas_act"],
        "camera": ph["camera"],
        "act": ph["act"],
        "use_opposite_neg": True,
        "per_subject_neg": True,
        "as_exercise": False,
        "allow_clothes": not ph["nude"],
        "grade": "kira_act",
        "subjects": [
            {
                "key": "kira_queen",
                "subject": subject,
                "neg_opposite": neg,
            }
        ],
    }
    if ph.get("notes"):
        row["notes"] = ph["notes"]
    matrix_phases.append(row)

matrix = {
    "id": "kira_queen_act_prefs_board",
    "version": 1,
    "updated_at": "2026-10-03",
    "hypothesis": (
        "Atlas Kira Queen (age-26 era lock) × top preferred acts × Screening Triad. "
        "Solo-first then facial/creampie/lesbian signature."
    ),
    "related": {
        "character": "manual_analysis/characters/kira_queen/",
        "atlas": "kira_queen",
        "bridge": "scripts/atlas_character_bridge.py",
    },
    "part_order": ["quality", "camera", "subject", "act"],
    "lock": {
        "seed": 130100,
        "seed_mode": "grid",
        "grid_count": 1,
        "grid_stride": 1000,
        "width": 832,
        "height": 1216,
        "loras": [],
        "stack_id": "ms_kira_queen_acts",
    },
    "camera": "candid snapshot",
    "checkpoints": ck_out,
    "subjects": [
        {
            "key": "kira_queen",
            "subject": f"{subj_base}, {size_common}, {glue}",
            "neg_opposite": neg_id,
        }
    ],
    "phases": matrix_phases,
    "run": {
        "session_prefix": "kira_queen_act_prefs_board",
        "default_phases": default_ids,
        "script": "scripts/run_focus_matrix.py",
        "expected_jobs": f"{len(default_ids)} acts × 3 triad = {len(default_ids) * 3}",
    },
}

out = ROOT / "matrices" / "kira_queen_act_prefs_board"
out.mkdir(parents=True, exist_ok=True)
(out / "MATRIX.json").write_text(json.dumps(matrix, indent=2) + "\n", encoding="utf-8")
(out / "README.md").write_text(
    """# kira_queen_act_prefs_board

Atlas-bridged **Kira Queen** (era age 26) × preferred acts × Screening Triad.

| Phase | Atlas act |
|---|---|
| A0 | non_sexual (cold-to-warm portrait) |
| A1 | masturbation_only |
| A2 | facial |
| A3 | creampie (afterglow) |
| A4 | lesbian_only |

```text
cd D:\\.000_AI\\.70_NSFW_Pipeline
python scripts/run_focus_matrix.py --matrix manual_analysis/matrices/kira_queen_act_prefs_board/MATRIX.json --queue
```
""",
    encoding="utf-8",
)
(out / "GRADES.md").write_text(
    "# kira_queen_act_prefs_board — grades\n\nSeed `130100`. Pending drain.\n",
    encoding="utf-8",
)
print("wrote", out, "jobs", len(default_ids) * 3)
