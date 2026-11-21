"""Shortlist Atlas personas for body calibration (Aurora quadrants + soft size).

Computes Aurora metrics with the same baseline/quadrant rules as
D:/.02_Zceleb/aurora-viewer/src/js/core/aurora-core.js (36-25-36 inches).

Usage:
  python scripts/atlas_body_targets.py
  python scripts/atlas_body_targets.py --write
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

_PIPELINE = Path(__file__).resolve().parents[1]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas")

from comfyui_harness.atlas_profile_paths import profile_metadata_path, images_root, metadata_root, stage_dir, canonical_profile_files
OUT_DIR = Path(__file__).resolve().parents[1] / "manual_analysis" / "matrices" / "body_calib"
SCHEMA = OUT_DIR / "AURORA_BODY_SCHEMA.json"

BASELINE = (36.0, 25.0, 36.0)  # bust, waist, hip inches
CUP_RANK = {
    "a": 1, "b": 2, "c": 3, "d": 4, "dd": 5, "ddd": 6, "e": 6,
    "f": 7, "ff": 8, "g": 8, "gg": 9, "h": 9, "i": 10, "j": 11, "k": 12,
}
def _soft_size(rank: int) -> str:
    if rank <= 2:
        return "small"
    if rank == 3:
        return "medium"
    if rank <= 5:
        return "large"
    return "very_large"


def _parse_inches(v) -> float | None:
    if v is None or v == "" or v == "unknown":
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    # Atlas stores inches in bust/waist/hips for most profiles; cm would be >> 50
    if x > 60:
        return x / 2.54
    return x


def aurora_metrics(bust: float, waist: float, hip: float) -> dict:
    db, dw, dh = bust - BASELINE[0], waist - BASELINE[1], hip - BASELINE[2]
    whr = waist / hip if hip else 0.0
    if db >= 0 and dh < 0:
        q = "Q1"
    elif db >= 0 and dh >= 0:
        q = "Q2"
    elif db < 0 and dh < 0:
        q = "Q3"
    else:
        q = "Q4"
    if 0.65 <= whr <= 0.73:
        tier = "elite_natural"
    elif 0.74 <= whr <= 0.79:
        tier = "standard_natural"
    elif whr >= 0.80:
        tier = "athletic"
    elif 0.53 <= whr <= 0.64:
        tier = "enhanced"
    else:
        tier = "extreme_fantasy"
    if abs(db) > abs(dh) + 2:
        driver = "Bust"
    elif abs(dh) > abs(db) + 2:
        driver = "Hip"
    else:
        driver = "Balanced"
    return {
        "quadrant": q,
        "whr": round(whr, 3),
        "tier": tier,
        "delta_bust": round(db, 1),
        "delta_hip": round(dh, 1),
        "curve_driver": driver,
        "bwh": f"{bust:.0f}-{waist:.0f}-{hip:.0f}",
    }


def load_profiles() -> list[dict]:
    rows = []
    for path in canonical_profile_files(ATLAS):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        phys = data.get("physical") or {}
        cup_class = str(phys.get("cup_size_class") or "").lower()
        letter = str(phys.get("cup_letter") or "").lower().strip()
        if "natural" not in cup_class:
            continue
        rank = CUP_RANK.get(letter)
        if rank is None or rank < 5:  # DD+
            continue
        bust = _parse_inches(phys.get("bust"))
        waist = _parse_inches(phys.get("waist"))
        hip = _parse_inches(phys.get("hips") or phys.get("hip"))
        if bust is None or waist is None or hip is None:
            continue
        m = aurora_metrics(bust, waist, hip)
        slug = path.parent.name
        rows.append(
            {
                "slug": slug,
                "name": data.get("character_name") or slug,
                "cup_letter": letter.upper(),
                "cup_size_class": phys.get("cup_size_class"),
                "body_type": phys.get("body_type"),
                "ethnicity": phys.get("ethnicity"),
                "nationality": phys.get("nationality"),
                "soft_size": _soft_size(rank),
                "aurora": m,
                "hair": phys.get("hair_color"),
                "eyes": phys.get("eye_color"),
            }
        )
    return rows


def pick_targets(rows: list[dict], per_q: int = 3) -> list[dict]:
    """Prefer Elite/Standard natural WHR; fill each quadrant."""
    tier_pref = {"elite_natural": 0, "standard_natural": 1, "enhanced": 2, "athletic": 3, "extreme_fantasy": 4}
    picked: list[dict] = []
    for q in ("Q1", "Q2", "Q3", "Q4"):
        pool = [r for r in rows if r["aurora"]["quadrant"] == q]
        pool.sort(key=lambda r: (tier_pref.get(r["aurora"]["tier"], 9), -CUP_RANK.get(r["cup_letter"].lower(), 0)))
        # diversify nationality a bit
        seen_nat: set[str] = set()
        for r in pool:
            nat = str(r.get("nationality") or "")
            if nat in seen_nat and len([p for p in picked if p["aurora"]["quadrant"] == q]) >= 1:
                continue
            picked.append(r)
            seen_nat.add(nat)
            if sum(1 for p in picked if p["aurora"]["quadrant"] == q) >= per_q:
                break
    return picked


def render_md(targets: list[dict], schema: dict) -> str:
    lines = [
        "# Atlas body targets (body_calib)",
        "",
        "Natural DD+ with full BWH. Aurora computed via viewer baseline 36-25-36.",
        "Soft size is Soft Size Ladder mapping — **do not paste cup letters into prompts**.",
        "",
        "| slug | Q | soft_size | cup_class | BWH | WHR/tier | body | eth/nat |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for t in targets:
        a = t["aurora"]
        qinfo = (schema.get("quadrants") or {}).get(a["quadrant"], {})
        lines.append(
            f"| `{t['slug']}` | {a['quadrant']} {qinfo.get('id','')} | `{t['soft_size']}` | "
            f"{t['cup_size_class']} | {a['bwh']} | {a['whr']} / {a['tier']} | "
            f"{t.get('body_type') or '-'} | {t.get('ethnicity') or '-'} / {t.get('nationality') or '-'} |"
        )
    lines += [
        "",
        "## Prompt recipe stubs (silhouette only)",
        "",
    ]
    for t in targets:
        q = t["aurora"]["quadrant"]
        tags = (schema.get("quadrants") or {}).get(q, {}).get("silhouette_tags") or []
        size = t["soft_size"].replace("_", " ")
        glue = f"{size} natural breasts, heavy breasts" if size in ("large", "very large") else f"{size} natural breasts"
        lines.append(f"### {t['slug']} ({q})")
        lines.append("")
        lines.append(f"- silhouette: `{', '.join(tags)}`")
        lines.append(f"- size: `{glue}`")
        lines.append(f"- neg silhouette: `{(schema.get('quadrants') or {}).get(q, {}).get('neg_silhouette', '')}`")
        lines.append("")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--per-q", type=int, default=3)
    args = ap.parse_args()
    schema = json.loads(SCHEMA.read_text(encoding="utf-8")) if SCHEMA.exists() else {}
    rows = load_profiles()
    targets = pick_targets(rows, per_q=args.per_q)
    payload = {
        "count_candidates": len(rows),
        "count_targets": len(targets),
        "baseline_inches": list(BASELINE),
        "targets": targets,
    }
    print(json.dumps({"candidates": len(rows), "targets": len(targets), "by_q": {
        q: sum(1 for t in targets if t["aurora"]["quadrant"] == q) for q in ("Q1", "Q2", "Q3", "Q4")
    }}, indent=2))
    if args.write:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "ATLAS_TARGETS.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        (OUT_DIR / "ATLAS_TARGETS.md").write_text(render_md(targets, schema), encoding="utf-8")
        print(f"wrote {OUT_DIR / 'ATLAS_TARGETS.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
