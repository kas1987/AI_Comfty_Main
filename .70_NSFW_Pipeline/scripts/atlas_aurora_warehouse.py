"""Full Atlas → Aurora metrics warehouse (all BWH profiles, not DD+ shortlist).

Reuses viewer math from atlas_body_targets (baseline 36-25-36).
Formula file: D:/.104_Chromatic_Apps/.02_Zceleb/aurora-viewer/src/js/core/aurora-core.js.
Sqlite lands at D:/.101_Persona_Metadata_Atlas/.80_DBs/atlas_aurora_metrics.db.

Usage:
  python scripts/atlas_aurora_warehouse.py           # print rollup only
  python scripts/atlas_aurora_warehouse.py --write    # jsonl + sqlite + rollup MD
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from comfyui_harness.atlas_profile_paths import canonical_profile_files  # noqa: E402

from atlas_body_targets import (  # noqa: E402
    ATLAS,
    BASELINE,
    CUP_RANK,
    _parse_inches,
    _soft_size,
    aurora_metrics,
)
from db_paths import ATLAS_AURORA_METRICS_DB  # noqa: E402

OUT_DIR = Path(__file__).resolve().parents[1] / "manual_analysis" / "matrices" / "body_calib"
JSONL = OUT_DIR / "atlas_aurora_metrics.jsonl"
ROLLUP_MD = OUT_DIR / "ATLAS_AURORA_ROLLUP.md"


def _cup_rank(letter: str, cup_class: str) -> int | None:
    letter = (letter or "").lower().strip()
    if letter in CUP_RANK:
        return CUP_RANK[letter]
    # some profiles only have class like "dd cup natural"
    for key, rank in sorted(CUP_RANK.items(), key=lambda kv: -len(kv[0])):
        if key and key in (cup_class or "").lower():
            return rank
    return None


# Profile aurora.tier (viewer short labels) → computed WHR tier ids
PROFILE_TIER_MAP = {
    "elite": "elite_natural",
    "elite_natural": "elite_natural",
    "standard": "standard_natural",
    "standard_natural": "standard_natural",
    "athletic": "athletic",
    "enhanced": "enhanced",
    "below_range": "enhanced",
    "below range": "enhanced",
    "extreme": "extreme_fantasy",
    "extreme_fantasy": "extreme_fantasy",
}


def _normalize_profile_tier(raw) -> str | None:
    if raw is None or raw == "":
        return None
    key = str(raw).strip().lower().replace("-", "_")
    return PROFILE_TIER_MAP.get(key) or PROFILE_TIER_MAP.get(key.replace("_", " "))


def _natural_hang_affinity(row: dict) -> bool:
    """Heuristic candidate for Natural Hang type population (not a grade claim)."""
    a = row["aurora"]
    if a["quadrant"] not in ("Q1", "Q2"):
        return False
    if a["tier"] != "elite_natural":
        return False
    if row.get("soft_size") not in ("large", "very_large"):
        return False
    cup_class = (row.get("cup_size_class") or "").lower()
    if cup_class and "natural" not in cup_class and "implant" in cup_class:
        return False
    return True


def scan_all() -> list[dict]:
    rows: list[dict] = []
    for path in canonical_profile_files(ATLAS):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        phys = data.get("physical") or {}
        bust = _parse_inches(phys.get("bust"))
        waist = _parse_inches(phys.get("waist"))
        hip = _parse_inches(phys.get("hips") or phys.get("hip"))
        letter = str(phys.get("cup_letter") or "").lower().strip()
        cup_class = str(phys.get("cup_size_class") or "")
        rank = _cup_rank(letter, cup_class)
        soft = _soft_size(rank) if rank is not None else None
        profile_aurora = data.get("aurora") or {}
        slug = path.parent.name
        row: dict = {
            "slug": slug,
            "name": data.get("character_name") or slug,
            "has_bwh": bust is not None and waist is not None and hip is not None,
            "bust": bust,
            "waist": waist,
            "hip": hip,
            "cup_letter": letter.upper() if letter else None,
            "cup_size_class": cup_class or None,
            "soft_size": soft,
            "body_type": phys.get("body_type"),
            "ethnicity": phys.get("ethnicity"),
            "nationality": phys.get("nationality"),
            "profile_aurora_quadrant": profile_aurora.get("aurora_quadrant")
            or profile_aurora.get("quadrant"),
            "profile_aurora_tier": profile_aurora.get("tier"),
            "profile_confidence_grade": profile_aurora.get("confidence_grade"),
            "aurora": None,
            "tier_reconcile": None,
            "natural_hang_affinity": False,
        }
        if row["has_bwh"]:
            m = aurora_metrics(bust, waist, hip)  # type: ignore[arg-type]
            row["aurora"] = m
            pt_norm = _normalize_profile_tier(row["profile_aurora_tier"])
            ct = m["tier"]
            if pt_norm is None:
                row["tier_reconcile"] = "missing_profile"
            elif pt_norm == ct:
                row["tier_reconcile"] = "match"
            else:
                row["tier_reconcile"] = "mismatch"
            row["natural_hang_affinity"] = _natural_hang_affinity(row)
        rows.append(row)
    return rows


def rollup(rows: list[dict]) -> dict:
    with_bwh = [r for r in rows if r["has_bwh"]]
    q = Counter(r["aurora"]["quadrant"] for r in with_bwh)
    tier = Counter(r["aurora"]["tier"] for r in with_bwh)
    soft = Counter(r["soft_size"] or "unknown" for r in with_bwh)
    hang = [r for r in with_bwh if r["natural_hang_affinity"]]
    hang_q = Counter(r["aurora"]["quadrant"] for r in hang)
    reconcile = Counter(r["tier_reconcile"] or "n/a" for r in with_bwh)
    q1_elite_large = sum(
        1
        for r in with_bwh
        if r["aurora"]["quadrant"] == "Q1"
        and r["aurora"]["tier"] == "elite_natural"
        and r.get("soft_size") == "large"
    )
    return {
        "profiles_scanned": len(rows),
        "with_bwh": len(with_bwh),
        "missing_bwh": len(rows) - len(with_bwh),
        "with_soft_size": sum(1 for r in with_bwh if r.get("soft_size")),
        "by_quadrant": dict(q),
        "by_whr_tier": dict(tier),
        "by_soft_size": dict(soft),
        "tier_reconcile": dict(reconcile),
        "natural_hang_affinity_count": len(hang),
        "natural_hang_by_q": dict(hang_q),
        "q1_elite_natural_soft_large": q1_elite_large,
        "baseline_inches": list(BASELINE),
    }


def render_md(summary: dict, hang_sample: list[dict]) -> str:
    lines = [
        "# Atlas Aurora metrics rollup",
        "",
        f"Scanned **{summary['profiles_scanned']}** profiles · "
        f"**{summary['with_bwh']}** with BWH · baseline `{summary['baseline_inches']}`.",
        "",
        "Generated by `python scripts/atlas_aurora_warehouse.py --write`.",
        "",
        "## Quadrants (computed)",
        "",
        "| Q | count |",
        "|---|---|",
    ]
    for q in ("Q1", "Q2", "Q3", "Q4"):
        lines.append(f"| {q} | {summary['by_quadrant'].get(q, 0)} |")
    lines += [
        "",
        "## WHR tier (computed)",
        "",
        "| tier | count |",
        "|---|---|",
    ]
    for t, n in sorted(summary["by_whr_tier"].items(), key=lambda x: -x[1]):
        lines.append(f"| `{t}` | {n} |")
    lines += [
        "",
        "## Soft Size (from cup letter/class)",
        "",
        "| soft_size | count |",
        "|---|---|",
    ]
    for t, n in sorted(summary["by_soft_size"].items(), key=lambda x: -x[1]):
        lines.append(f"| `{t}` | {n} |")
    lines += [
        "",
        "## Profile tier vs computed",
        "",
        "| reconcile | count |",
        "|---|---|",
    ]
    for t, n in sorted(summary["tier_reconcile"].items(), key=lambda x: -x[1]):
        lines.append(f"| `{t}` | {n} |")
    lines += [
        "",
        "## Natural Hang affinity (heuristic)",
        "",
        "Q1|Q2 · `elite_natural` · soft_size `large`|`very_large` · not implant-class.",
        "",
        f"**Count:** {summary['natural_hang_affinity_count']} "
        f"(by Q: {summary['natural_hang_by_q']})",
        "",
        f"**Q1 · elite_natural · soft_size large:** {summary['q1_elite_natural_soft_large']}",
        "",
        "### Sample slugs",
        "",
    ]
    for r in hang_sample[:24]:
        a = r["aurora"]
        lines.append(
            f"- `{r['slug']}` — {a['bwh']} · {a['quadrant']} · {a['whr']} / {a['tier']} · "
            f"soft `{r.get('soft_size')}` · cup `{r.get('cup_letter') or '-'}`"
        )
    lines += [
        "",
        "## Rarity note",
        "",
        "Aurora Elite Natural (WHR 0.65–0.73) plus bust-dominant Q1 and Soft Size `large` "
        "is a **narrow band** of physiques. Atlas itself already leans toward curated adult "
        "performer / influencer bodies — not population averages. Use this warehouse to "
        "measure *our library*, then compare against external body-shape research when "
        "building contrast types (Q3 slim, Q4 pear, athletic WHR, smaller soft_size).",
        "",
        "## Files",
        "",
        f"- JSONL: `{JSONL.as_posix()}`",
        f"- SQLite: `{ATLAS_AURORA_METRICS_DB.as_posix()}`",
        "",
    ]
    return "\n".join(lines)


def write_jsonl(rows: list[dict]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with JSONL.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def write_sqlite(rows: list[dict]) -> None:
    ATLAS_AURORA_METRICS_DB.parent.mkdir(parents=True, exist_ok=True)
    if ATLAS_AURORA_METRICS_DB.exists():
        ATLAS_AURORA_METRICS_DB.unlink()
    con = sqlite3.connect(ATLAS_AURORA_METRICS_DB)
    con.execute(
        """
        CREATE TABLE metrics (
            slug TEXT PRIMARY KEY,
            name TEXT,
            has_bwh INTEGER,
            bust REAL, waist REAL, hip REAL,
            cup_letter TEXT, cup_size_class TEXT, soft_size TEXT,
            body_type TEXT, ethnicity TEXT, nationality TEXT,
            quadrant TEXT, whr REAL, whr_tier TEXT,
            delta_bust REAL, delta_hip REAL, curve_driver TEXT, bwh TEXT,
            profile_aurora_quadrant TEXT, profile_aurora_tier TEXT,
            profile_confidence_grade TEXT,
            tier_reconcile TEXT,
            natural_hang_affinity INTEGER
        )
        """
    )
    for r in rows:
        a = r.get("aurora") or {}
        con.execute(
            """
            INSERT INTO metrics VALUES (
              ?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?
            )
            """,
            (
                r["slug"],
                r["name"],
                1 if r["has_bwh"] else 0,
                r.get("bust"),
                r.get("waist"),
                r.get("hip"),
                r.get("cup_letter"),
                r.get("cup_size_class"),
                r.get("soft_size"),
                r.get("body_type"),
                r.get("ethnicity"),
                r.get("nationality"),
                a.get("quadrant"),
                a.get("whr"),
                a.get("tier"),
                a.get("delta_bust"),
                a.get("delta_hip"),
                a.get("curve_driver"),
                a.get("bwh"),
                r.get("profile_aurora_quadrant"),
                r.get("profile_aurora_tier"),
                r.get("profile_confidence_grade"),
                r.get("tier_reconcile"),
                1 if r.get("natural_hang_affinity") else 0,
            ),
        )
    con.commit()
    con.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    rows = scan_all()
    summary = rollup(rows)
    print(json.dumps(summary, indent=2))
    if args.write:
        write_jsonl(rows)
        write_sqlite(rows)
        hang = [r for r in rows if r.get("natural_hang_affinity")]
        hang.sort(key=lambda r: (r["aurora"]["quadrant"], -(r["aurora"]["whr"] or 0)))
        ROLLUP_MD.write_text(render_md(summary, hang), encoding="utf-8")
        # also stash summary next to schema
        (OUT_DIR / "atlas_aurora_summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        print("wrote", JSONL)
        print("wrote", ATLAS_AURORA_METRICS_DB)
        print("wrote", ROLLUP_MD)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
