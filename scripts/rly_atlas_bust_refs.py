#!/usr/bin/env python3
"""Census, validate, and stage Atlas band/cup references for RLY comparison.

This hub owns the RLY comparison roster and the staged Comfy plates
(ADR 0031). Atlas owns declared measurements, CBA artifacts, and Stage 1.
This script reads sibling files. It does not compute a bust metric.

Usage:
    python scripts/rly_atlas_bust_refs.py census
    python scripts/rly_atlas_bust_refs.py validate
    python scripts/rly_atlas_bust_refs.py validate --no-workstation
    python scripts/rly_atlas_bust_refs.py stage
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = REPO_ROOT / "docs" / "rly" / "atlas_bust_references.json"
DEFAULT_INPUT = REPO_ROOT / "ComfyUI-Art" / "input"
SCHEMA = "rly.atlas_bust_references.v1"
REQUIRED_CELLS = ("32C", "32D", "34C", "34D", "36C", "36D")


def sibling_atlas_root(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit
    env = os.environ.get("ATLAS_ROOT")
    if env:
        return Path(env)
    return REPO_ROOT.parent / ".101_Persona_Metadata_Atlas"


def load_catalog(path: Path = CATALOG_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _finding(code: str, message: str) -> dict[str, str]:
    return {"code": code, "message": message}


def profile_measurements(atlas_root: Path, slug: str) -> dict[str, Any] | None:
    path = (
        atlas_root
        / ".01_Active_Atlas_Profiles"
        / slug
        / "metadata"
        / "profile"
        / "CHARACTER_PROFILE.v2.json"
    )
    if not path.is_file():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    physical = payload.get("physical") or {}
    measurements = physical.get("measurements") or {}
    appearance = physical.get("appearance") or {}
    return {
        "bra_band": measurements.get("bra_band"),
        "cup_letter": measurements.get("cup_letter"),
        "cup_status": measurements.get("cup_status"),
        "breast_status": appearance.get("breast_status_reported"),
        "bust_cm": measurements.get("bust_cm"),
    }


def plate_path(atlas_root: Path, slug: str, rel_path: str) -> Path:
    return atlas_root / ".01_Active_Atlas_Profiles" / slug / rel_path


def ledger_counts(atlas_root: Path, slug: str) -> dict[str, int] | None:
    db = atlas_root / ".80_DBs" / "atlas_cpu_wave_ledger.db"
    if not db.is_file():
        return None
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        total = con.execute(
            "SELECT COUNT(*) FROM cpu_wave_ledger WHERE slug=?", (slug,)
        ).fetchone()[0]
        keepers = con.execute(
            "SELECT COUNT(*) FROM cpu_wave_ledger WHERE slug=? AND is_keeper=1",
            (slug,),
        ).fetchone()[0]
    finally:
        con.close()
    return {"rows": int(total), "keepers": int(keepers)}


def artifact_presence(atlas_root: Path, slug: str) -> dict[str, bool]:
    profile = atlas_root / ".01_Active_Atlas_Profiles" / slug
    derived = profile / "metadata" / "derived"
    return {
        "profile": (profile / "metadata" / "profile" / "CHARACTER_PROFILE.v2.json").is_file(),
        "locks": (profile / "metadata" / "locks" / "CHARACTER_LOCKS.json").is_file(),
        "cba_shortlist": (derived / "cba_anchor_shortlist_v1.csv").is_file(),
        "cba_overlays": (derived / "cba_overlays").is_dir(),
    }


def validate_catalog(
    catalog: dict[str, Any],
    *,
    atlas_root: Path | None = None,
    workstation: bool = True,
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    if catalog.get("schema") != SCHEMA:
        findings.append(_finding("schema", f"schema must be {SCHEMA}"))
    cells = catalog.get("cells")
    if not isinstance(cells, list) or not cells:
        findings.append(_finding("cells", "cells must be a non-empty list"))
        return findings
    seen = []
    for entry in cells:
        if not isinstance(entry, dict):
            findings.append(_finding("cell_shape", "each cell must be an object"))
            continue
        cell = entry.get("cell")
        seen.append(cell)
        for key in ("cell", "tissue", "primary", "backup", "bra_band", "cup_letter"):
            if key not in entry:
                findings.append(_finding("cell_field", f"{cell!r} missing {key}"))
        if entry.get("tissue") != "natural":
            findings.append(_finding("tissue", f"{cell!r} must stay natural for RLY"))
    missing = [cell for cell in REQUIRED_CELLS if cell not in seen]
    if missing:
        findings.append(_finding("required_cells", f"missing cells: {', '.join(missing)}"))

    plates = catalog.get("starter_plates")
    if not isinstance(plates, list) or not plates:
        findings.append(_finding("starter_plates", "starter_plates must be a non-empty list"))
        plates = []
    for plate in plates:
        if not isinstance(plate, dict):
            findings.append(_finding("plate_shape", "each starter plate must be an object"))
            continue
        for key in ("id", "slug", "cell", "rel_path", "staged_name"):
            if not plate.get(key):
                findings.append(_finding("plate_field", f"starter plate missing {key}"))

    if not workstation:
        return findings

    root = sibling_atlas_root(atlas_root)
    if not root.is_dir():
        findings.append(_finding("atlas_root", f"Atlas root missing: {root}"))
        return findings

    for entry in cells:
        if not isinstance(entry, dict):
            continue
        slug = entry.get("primary")
        live = profile_measurements(root, str(slug))
        if live is None:
            findings.append(_finding("missing_profile", f"{slug} has no v2 profile"))
            continue
        if live.get("bra_band") != entry.get("bra_band"):
            findings.append(
                _finding(
                    "band_drift",
                    f"{slug} band {live.get('bra_band')!r} != catalog {entry.get('bra_band')!r}",
                )
            )
        if str(live.get("cup_letter") or "") != str(entry.get("cup_letter") or ""):
            findings.append(
                _finding(
                    "cup_drift",
                    f"{slug} cup {live.get('cup_letter')!r} != catalog {entry.get('cup_letter')!r}",
                )
            )
        tissue = live.get("cup_status") or live.get("breast_status")
        if tissue and tissue != entry.get("tissue"):
            findings.append(
                _finding("tissue_drift", f"{slug} tissue {tissue!r} != catalog {entry.get('tissue')!r}")
            )

    for plate in plates:
        if not isinstance(plate, dict):
            continue
        path = plate_path(root, str(plate.get("slug")), str(plate.get("rel_path")))
        if not path.is_file():
            findings.append(_finding("missing_plate", f"missing plate {path}"))
    return findings


def census(catalog: dict[str, Any], atlas_root: Path | None = None) -> dict[str, Any]:
    root = sibling_atlas_root(atlas_root)
    rows = []
    for entry in catalog.get("cells") or []:
        slug = entry["primary"]
        live = profile_measurements(root, slug) if root.is_dir() else None
        rows.append(
            {
                "cell": entry["cell"],
                "slug": slug,
                "declared": {
                    "bra_band": entry["bra_band"],
                    "cup_letter": entry["cup_letter"],
                    "tissue": entry["tissue"],
                },
                "live": live,
                "artifacts": artifact_presence(root, slug) if root.is_dir() else None,
                "ledger": ledger_counts(root, slug) if root.is_dir() else None,
            }
        )
    plates = []
    for plate in catalog.get("starter_plates") or []:
        path = plate_path(root, plate["slug"], plate["rel_path"])
        plates.append(
            {
                "id": plate["id"],
                "path": str(path),
                "present": path.is_file(),
            }
        )
    return {"atlas_root": str(root), "cells": rows, "starter_plates": plates}


def stage(
    catalog: dict[str, Any],
    *,
    atlas_root: Path | None = None,
    input_dir: Path = DEFAULT_INPUT,
) -> list[Path]:
    root = sibling_atlas_root(atlas_root)
    input_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for plate in catalog.get("starter_plates") or []:
        src = plate_path(root, plate["slug"], plate["rel_path"])
        dest = input_dir / plate["staged_name"]
        if not src.is_file():
            raise FileNotFoundError(src)
        shutil.copy2(src, dest)
        written.append(dest)
    rly = catalog.get("rly_still") or {}
    source = Path(str(rly.get("source") or ""))
    staged_name = rly.get("staged_name")
    if source.is_file() and staged_name:
        dest = input_dir / str(staged_name)
        shutil.copy2(source, dest)
        written.append(dest)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("census", "validate", "stage"))
    parser.add_argument("--catalog", default=str(CATALOG_PATH))
    parser.add_argument("--atlas-root", default="")
    parser.add_argument("--input-dir", default=str(DEFAULT_INPUT))
    parser.add_argument("--no-workstation", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    catalog = load_catalog(Path(args.catalog))
    atlas_root = Path(args.atlas_root) if args.atlas_root else None

    if args.command == "census":
        report = census(catalog, atlas_root)
        print(json.dumps(report, indent=2))
        return 0

    if args.command == "validate":
        findings = validate_catalog(
            catalog,
            atlas_root=atlas_root,
            workstation=not args.no_workstation,
        )
        if args.json:
            print(json.dumps({"ok": not findings, "findings": findings}, indent=2))
        elif findings:
            for item in findings:
                print(f"[{item['code']}] {item['message']}")
        else:
            print("atlas bust references: clean")
        return 1 if findings else 0

    written = stage(catalog, atlas_root=atlas_root, input_dir=Path(args.input_dir))
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
