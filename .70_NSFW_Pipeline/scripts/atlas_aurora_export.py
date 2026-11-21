"""Export Atlas Aurora metrics for Excel / Power Query review.

CPA-friendly path: SQLite warehouse → CSV (and optional filtered slices).
Excel opens CSV natively; Power Query can refresh from the same folder.

Usage:
  python scripts/atlas_aurora_export.py              # full + presets
  python scripts/atlas_aurora_export.py --full-only
  python scripts/atlas_aurora_export.py --preset hang_core
"""
from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from db_paths import ATLAS_AURORA_METRICS_DB  # noqa: E402

EXPORT_DIR = (
    Path(__file__).resolve().parents[1]
    / "manual_analysis"
    / "matrices"
    / "body_calib"
    / "excel_exports"
)

# Columns in Excel-friendly order (inches / labels first)
COLUMNS = [
    "slug",
    "name",
    "has_bwh",
    "bust",
    "waist",
    "hip",
    "bwh",
    "whr",
    "whr_tier",
    "quadrant",
    "delta_bust",
    "delta_hip",
    "curve_driver",
    "soft_size",
    "cup_letter",
    "cup_size_class",
    "natural_hang_affinity",
    "body_type",
    "ethnicity",
    "nationality",
    "profile_aurora_quadrant",
    "profile_aurora_tier",
    "profile_confidence_grade",
    "tier_reconcile",
]

PRESETS: dict[str, tuple[str, str]] = {
    # name → (filename stem, WHERE clause; empty = all rows with optional has_bwh)
    "full": ("atlas_aurora_full", ""),
    "bwh_only": ("atlas_aurora_bwh", "has_bwh = 1"),
    "hang_affinity": (
        "atlas_hang_affinity",
        "has_bwh = 1 AND natural_hang_affinity = 1",
    ),
    "hang_core": (
        "atlas_hang_core_q1_elite_large",
        "has_bwh = 1 AND quadrant = 'Q1' AND whr_tier = 'elite_natural' "
        "AND soft_size = 'large'",
    ),
    "q3_medium": (
        "atlas_q3_medium",
        "has_bwh = 1 AND quadrant = 'Q3' AND soft_size = 'medium'",
    ),
    "q4_large": (
        "atlas_q4_large",
        "has_bwh = 1 AND quadrant = 'Q4' AND soft_size = 'large'",
    ),
    "athletic_whr": (
        "atlas_athletic_whr",
        "has_bwh = 1 AND whr_tier = 'athletic'",
    ),
    "tier_mismatch": (
        "atlas_tier_mismatch",
        "has_bwh = 1 AND tier_reconcile = 'mismatch'",
    ),
}


def _export(con: sqlite3.Connection, stem: str, where: str) -> Path:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = EXPORT_DIR / f"{stem}.csv"
    cols = ", ".join(COLUMNS)
    sql = f"SELECT {cols} FROM metrics"
    if where:
        sql += f" WHERE {where}"
    sql += " ORDER BY quadrant, whr_tier, soft_size, slug"
    cur = con.execute(sql)
    rows = cur.fetchall()
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        w.writerows(rows)
    print(f"wrote {path} ({len(rows)} rows)")
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", choices=sorted(PRESETS), help="Export one preset")
    ap.add_argument("--full-only", action="store_true", help="Only full table CSV")
    args = ap.parse_args()
    if not ATLAS_AURORA_METRICS_DB.is_file():
        print(
            "Missing warehouse DB. Run: python scripts/atlas_aurora_warehouse.py --write",
            file=sys.stderr,
        )
        return 1
    con = sqlite3.connect(ATLAS_AURORA_METRICS_DB)
    if args.preset:
        stem, where = PRESETS[args.preset]
        _export(con, stem, where)
    elif args.full_only:
        _export(con, *PRESETS["full"])
    else:
        for stem, where in PRESETS.values():
            _export(con, stem, where)
    con.close()
    print("folder", EXPORT_DIR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
