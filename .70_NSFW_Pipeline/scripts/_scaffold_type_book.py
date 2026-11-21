"""Scaffold Phase 0–1 body type packs from TYPE_BOOK (idempotent).

Usage:
  python scripts/_scaffold_type_book.py
  python scripts/_scaffold_type_book.py --force   # overwrite TYPE.md/type.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TYPES = ROOT / "manual_analysis" / "characters" / "types"
TODAY = "2026-10-05"

# Phase 0–1 library (natural_hang is Phase 2 keeper — not scaffolded here)
# Thin trigger policy (2026-10-05): 2 silhouette tags + 1 Soft size word;
# NEG = thin implant block XOR opposite sil only (no phone/watermark dump).
PACKS: list[dict] = [
    {
        "id": "baseline_average",
        "display_name": "Baseline Average",
        "phase": 0,
        "role": "Everyday / street cast — nearer population center, not fantasy",
        "aurora_q": "Q3",
        "aurora_id": "slim_natural",
        "whr_tier": "athletic",
        "soft": "medium",
        "hang": "none",
        "size_pos": "medium natural breasts",
        "sil": ["natural proportions", "athletic"],
        "neg_sil": "wide hips, bust-dominant, voluptuous",
        "bwh": (34, 28, 36),
        "example_note": "Population-adjacent; WHR ~0.78 athletic band",
    },
    {
        "id": "slim_natural_medium",
        "display_name": "Slim Natural Medium",
        "phase": 1,
        "role": "Slim natural lead — Q3 corner with Soft medium, no hang claim",
        "aurora_q": "Q3",
        "aurora_id": "slim_natural",
        "whr_tier": "elite_natural",
        "soft": "medium",
        "hang": "none",
        "size_pos": "medium natural breasts",
        "sil": ["slender"],
        "neg_sil": "wide hips, thick thighs, voluptuous, small breasts, flat chest",
        "bwh": (34, 25, 34),
        "example_note": "Leaner WHR than baseline; still Soft medium",
    },
    {
        "id": "bust_dominant_full",
        "display_name": "Bust Dominant Full",
        "phase": 1,
        "role": "Q1 corner — top-heavy full; mild hang only (Natural Hang is a separate specialist)",
        "aurora_q": "Q1",
        "aurora_id": "bust_dominant",
        "whr_tier": "elite_natural",
        "soft": "large",
        "hang": "mild",
        "size_pos": "large natural breasts, heavy breasts",
        "sil": ["narrow hips"],
        "neg_sil": "wide hips, thick thighs, hip-dominant",
        "bwh": (37, 25, 35),
        "example_note": "Same BWH band as Natural Hang primary — hang policy differs",
    },
    {
        "id": "balanced_curvy",
        "display_name": "Balanced Curvy",
        "phase": 1,
        "role": "Q2 corner — bust and hips both full; balanced hourglass",
        "aurora_q": "Q2",
        "aurora_id": "balanced_full",
        "whr_tier": "elite_natural",
        "soft": "large",
        "hang": "mild",
        "size_pos": "large natural breasts",
        "sil": ["curvy", "balanced proportions"],
        "neg_sil": "skinny, narrow hips",
        "bwh": (37, 25, 38),
        "example_note": "Matched curves; not pear-primary",
    },
    {
        "id": "hip_dominant_curvy",
        "display_name": "Hip Dominant Curvy",
        "phase": 1,
        "role": "Q4 corner — pear / hip-led; hips own the frame; hang not the claim",
        "aurora_q": "Q4",
        "aurora_id": "hip_dominant",
        "whr_tier": "elite_natural",
        "soft": "large",
        "hang": "mild",
        "size_pos": "large natural breasts",
        "sil": ["thick thighs", "wide hips"],
        "neg_sil": "narrow hips, bust-dominant, top-heavy",
        "bwh": (35, 26, 40),
        "example_note": "Hip-led; Soft large without Q1 silhouette tags",
    },
]


def _type_json(p: dict) -> dict:
    b, w, h = p["bwh"]
    hang = p["hang"]
    size = p["size_pos"]
    # Mild hang is pose-owned on coverage; do not add soft-hang synonyms here.
    # Coverage NEG: implant/fake block only — no breast-size floor/ceiling.
    # Opposite silhouette is added at matrix compose time.
    neg_thin = "implants, fake breasts, balloon breasts"
    return {
        "schema_version": 1,
        "id": p["id"],
        "display_name": p["display_name"],
        "kind": "body_type",
        "status": "draft",
        "phase": p["phase"],
        "updated_at": TODAY,
        "role": p["role"],
        "evidence": [],
        "used_by": [],
        "parent_corner": None,
        "human_targets": {
            "notes": "Grade/Aurora picture only — never paste cups or BWH into POS.",
            "taxonomy_soft_size": p["soft"],
            "example_bwh": f"{b}-{w}-{h}",
            "example_note": p["example_note"],
            "hang_policy": hang,
        },
        "example_bwh": [
            {
                "id": "primary",
                "label": "Primary example",
                "bust": b,
                "waist": w,
                "hip": h,
                "aurora_q": p["aurora_q"],
                "aurora_id": p["aurora_id"],
                "whr": round(w / h, 3),
                "whr_tier": p["whr_tier"],
                "default": True,
            }
        ],
        "aurora": {
            "baseline_inches": {"bust": 36, "waist": 25, "hip": 36},
            "default_quadrant": p["aurora_q"],
            "default_quadrant_id": p["aurora_id"],
            "allowed_quadrants": [p["aurora_q"]],
            "silhouette_tags": p["sil"],
            "neg_silhouette": p["neg_sil"],
            "whr_tier_aim": p["whr_tier"],
            "whr_tiers_ref": "manual_analysis/matrices/body_calib/AURORA_BODY_SCHEMA.json",
        },
        "prompt": {
            "size": size,
            "silhouette": ", ".join(p["sil"]),
            "hang_policy": hang,
            "pendulous_weight": None if hang != "natural_hang" else 1.3,
            "neg_default_thin": neg_thin,
            "neg_palette": {
                "notes": (
                    "Coverage default = thin implant block XOR opposite silhouette. "
                    "Do not put breast-size floor/ceiling in NEG. firm_round is optional "
                    "hang-shape ablation only."
                ),
                "firm_round": "firm breasts, round breasts, lifted breasts",
            },
            "compose_order": ["quality", "camera", "subject_with_size", "act"],
            "proof_poses": ["upright_three_quarter", "lean_forward_kneel", "side_three_quarter"],
        },
        "loras": {"crp": [], "ultra_bsy": [], "avoid": ["Breast LoRA to force hang on non-hang types"]},
        "ckpt_preference": {
            "coverage": "crp_v17",
            "triad": ["crp_v17", "crp_v18", "ultra_bsy"],
        },
        "grade_dimensions": [
            "silhouette_quadrant",
            "soft_size_band",
            "hang",
            "whr_feel",
            "overall",
        ],
        "do": [
            "Run coverage board before promoting status",
            "Confusion-check vs baseline_average and opposite Q",
            "Use TYPE_BOOK.md phase order",
        ],
        "dont": [
            "Paste cup letters or inch BWH into POS",
            "Claim Natural Hang without natural_hang type",
            "Specialize Phase 3 before Phase 0–1 are directional",
        ],
    }


def _type_md(p: dict, data: dict) -> str:
    bwh = data["example_bwh"][0]
    return f"""# {p['display_name']} · body type

**id** `{p['id']}` · **status** `draft` · **phase** {p['phase']}  
**Brief** — {p['role']}

Process → [`../TYPE_BOOK.md`](../TYPE_BOOK.md) · Machine → [`type.json`](type.json)

---

## Aurora / Soft / Hang

| Field | Value |
|---|---|
| Quadrant | **{p['aurora_q']}** `{p['aurora_id']}` |
| WHR tier aim | `{p['whr_tier']}` |
| Soft Size | `{p['soft']}` |
| Hang policy | **{p['hang']}** |
| Example BWH (grade only) | {bwh['bust']}-{bwh['waist']}-{bwh['hip']} · WHR {bwh['whr']} |

{p['example_note']}

---

## Prompt recipe

**Size / shape**

```text
{data['prompt']['size']}
```

**Silhouette**

```text
{data['prompt']['silhouette']}
```

**NEG (thin default)** — `{data['prompt']['neg_default_thin']}`  
Palette extras in `type.json` → `prompt.neg_palette` (pick, don’t dump-all).

| Layer | Do | Don’t |
|---|---|---|
| CRP | bare | Breast LoRA to fake the type |
| Ultra | bare unless type later allows | Yogi@0.6 |
| Proof | upright 3/4 · lean kneel · side 3/4 | Specialize hang as truth if hang=none |

---

## Coverage

1. Copy / extend `manual_analysis/matrices/type_coverage_board/`
2. Queue Screening Triad · fixed seed · three cameras
3. Grade dims: silhouette_quadrant · soft_size_band · hang · whr_feel · overall
4. Confusion vs `baseline_average` and opposite Q → then set `status: directional`

Evidence: _(none yet — draft)_
"""


NEUTRAL_SHELL = "1girl, 25, fair skin, woman, long brown hair, brown eyes"
MATRIX_DIR = ROOT / "manual_analysis" / "matrices" / "type_coverage_board"


def _subject_from_type(type_id: str) -> dict:
    data = json.loads((TYPES / type_id / "type.json").read_text(encoding="utf-8"))
    sil = data["prompt"].get("silhouette") or ", ".join(data["aurora"]["silhouette_tags"])
    size = data["prompt"]["size"]
    neg = data["prompt"]["neg_default_thin"]
    neg_sil = data["aurora"].get("neg_silhouette") or ""
    # Thin: implant/hang block XOR opposite silhouette. Phone/watermark stay on neg_base.
    neg_opp = ", ".join(x for x in [neg, neg_sil] if x)
    return {
        "key": type_id,
        "subject": f"{NEUTRAL_SHELL}, {sil}, {size}",
        "neg_opposite": neg_opp,
        "type_ref": f"manual_analysis/characters/types/{type_id}",
    }


def write_coverage_matrix() -> Path:
    """Bake Triad + 3 cameras × all Phase 0–1 type subjects from type.json packs."""
    MATRIX_DIR.mkdir(parents=True, exist_ok=True)
    subjects = [_subject_from_type(p["id"]) for p in PACKS]
    # Also include natural_hang as confusion reference if pack exists
    hang = TYPES / "natural_hang" / "type.json"
    if hang.is_file():
        subjects.append(_subject_from_type("natural_hang"))
    matrix = {
        "id": "type_coverage_board",
        "version": 1,
        "updated_at": TODAY,
        "hypothesis": (
            "TYPE_BOOK Phases 0–1 thin triggers: 2 silhouette tags + 1 Soft size "
            "(+ hang weight only on natural_hang). NEG = implant/fake XOR opposite sil "
            "(no breast-size floor/ceiling). Confusion-check before promoting draft → directional."
        ),
        "version_note": "2026-10-05 v3 — thin POS; no breast-size NEG",
        "related": {
            "process": "manual_analysis/characters/types/TYPE_BOOK.md",
            "types": "manual_analysis/characters/types/",
            "regenerate": "python scripts/_scaffold_type_book.py --write-matrix",
        },
        "part_order": ["quality", "camera", "subject", "act"],
        "lock": {
            "seed": 172100,
            "seed_mode": "grid",
            "grid_count": 1,
            "grid_stride": 1000,
            "width": 832,
            "height": 1216,
            "loras": [],
            "stack_id": "ms_type_coverage_bare",
        },
        "camera": "candid soft light, bedroom, shallow depth of field",
        "checkpoints": [
            {
                "id": "crp_v17",
                "label": "crp_v17 coverage",
                "family": "pony",
                "checkpoint": "Pony\\cyberrealisticPony_v170.safetensors",
                "quality": "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
                "neg_base": "anime, cartoon, watermark, text, logo, phone, smartphone, cellphone, holding phone",
                "steps": 30,
                "cfg": 5.5,
                "sampler": "euler_ancestral",
                "scheduler": "normal",
                "loras": [],
            },
            {
                "id": "crp_v18",
                "label": "crp_v18 coverage",
                "family": "pony",
                "checkpoint": "Pony\\cyberrealisticPony_v180Coreshift_pruned_fp16.safetensors",
                "quality": "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
                "neg_base": "anime, cartoon, watermark, text, logo, phone, smartphone, cellphone, holding phone",
                "steps": 30,
                "cfg": 5.5,
                "sampler": "euler_ancestral",
                "scheduler": "normal",
                "loras": [],
            },
            {
                "id": "ultra_bsy",
                "label": "ultra_bsy coverage bare",
                "family": "sdxl",
                "checkpoint": ".01_Best\\Ultra_Realistic_BSY_XL_V2_Patreon_Pro_Fp16_C45.safetensors",
                "quality": "raw photo, photorealistic, nsfw, candid, natural skin",
                "neg_base": "anime, cartoon, watermark, text, logo, phone, smartphone, cellphone, holding phone",
                "steps": 30,
                "cfg": 6.0,
                "sampler": "dpmpp_2m",
                "scheduler": "karras",
                "loras": [],
            },
        ],
        "subjects": subjects,
        "phases": [
            {
                "id": "U01_upright_34",
                "axis": "type_coverage",
                "tier": "coverage",
                "camera": "candid soft light, bedroom, shallow depth of field, true three-quarter view, eye level, full upper body",
                "act": "1girl, solo, nude, standing three-quarter turn, arms relaxed, looking at viewer, calm expression, upright silhouette clear",
                "use_opposite_neg": True,
                "per_subject_neg": True,
                "as_exercise": False,
                "allow_clothes": False,
                "grade": "type_coverage",
            },
            {
                "id": "U02_lean_kneel",
                "axis": "type_coverage",
                "tier": "coverage",
                "camera": "candid soft light, bedroom, shallow depth of field, three-quarter from side-front, eye level",
                "act": "1girl, solo, nude, kneeling on bed, leaning forward slightly, looking at viewer, soft smile, lean pose for hang discrimination",
                "use_opposite_neg": True,
                "per_subject_neg": True,
                "as_exercise": False,
                "allow_clothes": False,
                "grade": "type_coverage",
            },
            {
                "id": "U03_side_34",
                "axis": "type_coverage",
                "tier": "coverage",
                "camera": "candid soft light, bedroom, shallow depth of field, true side three-quarter, cowboy shot",
                "act": "1girl, solo, nude, standing side three-quarter, soft natural posture, looking at viewer, silhouette clear from side",
                "use_opposite_neg": True,
                "per_subject_neg": True,
                "as_exercise": False,
                "allow_clothes": False,
                "grade": "type_coverage",
            },
        ],
        "run": {
            "session_prefix": "type_coverage_board",
            "default_phases": ["U01_upright_34", "U02_lean_kneel", "U03_side_34"],
        },
    }
    path = MATRIX_DIR / "MATRIX.json"
    path.write_text(json.dumps(matrix, indent=2) + "\n", encoding="utf-8")
    print("wrote", path, f"({len(subjects)} subjects)")
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument(
        "--write-matrix",
        action="store_true",
        help="Rebuild type_coverage_board/MATRIX.json from type.json packs",
    )
    ap.add_argument("--matrix-only", action="store_true")
    args = ap.parse_args()
    TYPES.mkdir(parents=True, exist_ok=True)
    if not args.matrix_only:
        for p in PACKS:
            d = TYPES / p["id"]
            d.mkdir(parents=True, exist_ok=True)
            tj = _type_json(p)
            md = _type_md(p, tj)
            jp, mp = d / "type.json", d / "TYPE.md"
            if jp.exists() and not args.force:
                print("skip", p["id"], "(exists)")
                continue
            jp.write_text(json.dumps(tj, indent=2) + "\n", encoding="utf-8")
            mp.write_text(md, encoding="utf-8")
            print("wrote", p["id"])
    if args.write_matrix or args.matrix_only or not args.matrix_only:
        # Always refresh matrix after scaffold so subjects match packs
        write_coverage_matrix()
    print("ok", TYPES)
    print("Process doc: types/TYPE_BOOK.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
