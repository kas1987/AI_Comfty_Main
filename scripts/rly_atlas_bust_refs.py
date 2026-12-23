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
from pathlib import Path, PurePosixPath, PureWindowsPath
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


def _is_bare_filename(name: Any) -> bool:
    if not isinstance(name, str) or not name.strip():
        return False
    if ".." in name or "/" in name or "\\" in name or ":" in name:
        return False
    return Path(name).name == name and name != "."


def _is_safe_rel_path(rel_path: Any) -> bool:
    if not isinstance(rel_path, str) or not rel_path.strip() or rel_path != rel_path.strip():
        return False
    if rel_path.startswith(("/", "\\")):
        return False
    pure_win = PureWindowsPath(rel_path)
    pure_posix = PurePosixPath(rel_path)
    if pure_win.is_absolute() or pure_posix.is_absolute() or pure_win.drive:
        return False
    parts = rel_path.replace("\\", "/").split("/")
    return ".." not in parts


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
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"_unreadable": True, "error": str(exc)}
    if not isinstance(payload, dict):
        return {"_unreadable": True, "error": "profile root must be a JSON object"}
    physical = payload.get("physical")
    if not isinstance(physical, dict):
        physical = {}
    measurements = physical.get("measurements")
    if not isinstance(measurements, dict):
        measurements = {}
    appearance = physical.get("appearance")
    if not isinstance(appearance, dict):
        appearance = {}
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

    excluded: set[str] = set()
    raw_excluded = catalog.get("excluded")
    if raw_excluded is not None:
        if not isinstance(raw_excluded, list):
            findings.append(_finding("excluded", "excluded must be a list of non-empty strings"))
        else:
            for item in raw_excluded:
                if not isinstance(item, str) or not item.strip():
                    findings.append(
                        _finding("excluded", "excluded must contain only non-empty strings")
                    )
                else:
                    excluded.add(item.strip().lower())

    cells = catalog.get("cells")
    if not isinstance(cells, list) or not cells:
        findings.append(_finding("cells", "cells must be a non-empty list"))
        return findings
    cell_map: dict[str, dict[str, Any]] = {}
    for entry in cells:
        if not isinstance(entry, dict):
            findings.append(_finding("cell_shape", "each cell must be an object"))
            continue
        cell = entry.get("cell")
        if isinstance(cell, str) and cell:
            if cell in cell_map:
                findings.append(_finding("duplicate_cell", f"duplicate cell {cell!r}"))
            else:
                cell_map[cell] = entry
        for key in ("cell", "tissue", "primary", "backup", "bra_band", "cup_letter"):
            if key not in entry:
                findings.append(_finding("cell_field", f"{cell!r} missing {key}"))
        primary = entry.get("primary")
        if "primary" in entry and (not isinstance(primary, str) or not primary.strip()):
            findings.append(_finding("cell_field", f"{cell!r} primary must be a non-empty string"))
        elif isinstance(primary, str):
            if not _is_bare_filename(primary):
                findings.append(
                    _finding("invalid_slug", f"{cell!r} primary must be a bare slug: {primary!r}")
                )
            elif primary.strip().lower() in excluded:
                findings.append(
                    _finding("excluded_slug_referenced", f"{cell!r} primary {primary!r} is excluded")
                )
        backup = entry.get("backup")
        if backup is not None and not isinstance(backup, str):
            findings.append(_finding("cell_field", f"{cell!r} backup must be a string or null"))
        elif isinstance(backup, str):
            if not _is_bare_filename(backup):
                findings.append(
                    _finding("invalid_slug", f"{cell!r} backup must be a bare slug: {backup!r}")
                )
            elif backup.strip().lower() in excluded:
                findings.append(
                    _finding("excluded_slug_referenced", f"{cell!r} backup {backup!r} is excluded")
                )
        bra_band = entry.get("bra_band")
        cup_letter = entry.get("cup_letter")
        if "bra_band" in entry and (isinstance(bra_band, bool) or not isinstance(bra_band, int)):
            findings.append(_finding("cell_field", f"{cell!r} bra_band must be an integer"))
        if "cup_letter" in entry and (not isinstance(cup_letter, str) or not cup_letter.strip()):
            findings.append(_finding("cell_field", f"{cell!r} cup_letter must be a non-empty string"))
        if (
            isinstance(cell, str)
            and cell
            and not isinstance(bra_band, bool)
            and isinstance(bra_band, int)
            and isinstance(cup_letter, str)
            and cup_letter.strip()
            and f"{bra_band}{cup_letter.strip()}" != cell
        ):
            findings.append(
                _finding(
                    "cell_mismatch",
                    f"{cell!r} does not match bra_band/cup_letter {bra_band!r}/{cup_letter!r}",
                )
            )
        if entry.get("tissue") != "natural":
            findings.append(_finding("tissue", f"{cell!r} must stay natural for RLY"))
    missing = [cell for cell in REQUIRED_CELLS if cell not in cell_map]
    if missing:
        findings.append(_finding("required_cells", f"missing cells: {', '.join(missing)}"))

    plates = catalog.get("starter_plates")
    if not isinstance(plates, list) or not plates:
        findings.append(_finding("starter_plates", "starter_plates must be a non-empty list"))
        plates = []
    seen_ids: set[str] = set()
    seen_staged: set[str] = set()
    for plate in plates:
        if not isinstance(plate, dict):
            findings.append(_finding("plate_shape", "each starter plate must be an object"))
            continue
        for key in ("id", "slug", "cell", "rel_path", "staged_name"):
            if not plate.get(key):
                findings.append(_finding("plate_field", f"starter plate missing {key}"))
        for key in ("id", "slug", "cell"):
            value = plate.get(key)
            if value is not None and value != "" and not isinstance(value, str):
                findings.append(
                    _finding("plate_field", f"starter plate {key} must be a string: {value!r}")
                )
        plate_id = plate.get("id")
        if isinstance(plate_id, str) and plate_id:
            if plate_id in seen_ids:
                findings.append(_finding("duplicate_plate_id", f"duplicate plate id {plate_id!r}"))
            else:
                seen_ids.add(plate_id)
        staged_name = plate.get("staged_name")
        if staged_name:
            if not _is_bare_filename(staged_name):
                findings.append(
                    _finding(
                        "invalid_staged_name",
                        f"starter plate staged_name must be a bare filename: {staged_name!r}",
                    )
                )
            elif staged_name in seen_staged:
                findings.append(
                    _finding(
                        "duplicate_staged_name",
                        f"duplicate staged_name {staged_name!r}",
                    )
                )
            else:
                seen_staged.add(staged_name)
        rel_path = plate.get("rel_path")
        if rel_path and not _is_safe_rel_path(rel_path):
            findings.append(
                _finding(
                    "invalid_rel_path",
                    f"starter plate {plate_id!r} rel_path escapes slug directory: {rel_path!r}",
                )
            )
        slug = plate.get("slug")
        if isinstance(slug, str) and slug.strip():
            if not _is_bare_filename(slug):
                findings.append(
                    _finding(
                        "invalid_slug",
                        f"starter plate {plate_id!r} slug must be a bare slug: {slug!r}",
                    )
                )
            elif slug.strip().lower() in excluded:
                findings.append(
                    _finding(
                        "excluded_slug_referenced",
                        f"starter plate {plate_id!r} slug {slug!r} is excluded",
                    )
                )
        plate_cell = plate.get("cell")
        if isinstance(plate_cell, str) and plate_cell:
            if plate_cell not in cell_map:
                findings.append(
                    _finding(
                        "plate_cell_unknown",
                        f"starter plate {plate_id!r} references unknown cell {plate_cell!r}",
                    )
                )
            elif isinstance(slug, str) and slug:
                allowed = {
                    s
                    for s in (cell_map[plate_cell].get("primary"), cell_map[plate_cell].get("backup"))
                    if isinstance(s, str) and s.strip()
                }
                if slug not in allowed:
                    findings.append(
                        _finding(
                            "plate_slug_mismatch",
                            f"starter plate {plate_id!r} slug {slug!r} does not match cell {plate_cell!r} primary/backup",
                        )
                    )

    rly = catalog.get("rly_still")
    rly_source: str | None = None
    if rly is not None:
        if not isinstance(rly, dict):
            findings.append(_finding("rly_still_shape", "rly_still must be an object"))
        elif rly:
            raw_source = rly.get("source")
            raw_staged = rly.get("staged_name")
            if not isinstance(raw_source, str) or not raw_source.strip():
                findings.append(_finding("rly_still_field", "rly_still missing non-empty source"))
            else:
                rly_source = raw_source.strip()
            if not isinstance(raw_staged, str) or not raw_staged.strip():
                findings.append(
                    _finding("rly_still_field", "rly_still missing non-empty staged_name")
                )
            elif not _is_bare_filename(raw_staged):
                findings.append(
                    _finding(
                        "invalid_staged_name",
                        f"rly_still staged_name must be a bare filename: {raw_staged!r}",
                    )
                )
            elif raw_staged in seen_staged:
                findings.append(
                    _finding(
                        "duplicate_staged_name",
                        f"duplicate staged_name {raw_staged!r}",
                    )
                )
            else:
                seen_staged.add(raw_staged)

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
        if not isinstance(slug, str) or not slug.strip():
            continue
        live = profile_measurements(root, slug)
        if live is None:
            findings.append(_finding("missing_profile", f"{slug} has no v2 profile"))
            continue
        if live.get("_unreadable"):
            findings.append(
                _finding("unreadable_profile", f"{slug} v2 profile unreadable: {live.get('error')}")
            )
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
        cup_status = live.get("cup_status")
        breast_status = live.get("breast_status")
        if cup_status and breast_status and cup_status != breast_status:
            findings.append(
                _finding(
                    "tissue_conflict",
                    f"{slug} cup_status {cup_status!r} != breast_status {breast_status!r}",
                )
            )
        declared_tissue = entry.get("tissue")
        mismatches = []
        if cup_status and cup_status != declared_tissue:
            mismatches.append(f"cup_status={cup_status!r}")
        if breast_status and breast_status != declared_tissue:
            mismatches.append(f"breast_status={breast_status!r}")
        if mismatches:
            findings.append(
                _finding(
                    "tissue_drift",
                    f"{slug} tissue {', '.join(mismatches)} != catalog {declared_tissue!r}",
                )
            )

    for plate in plates:
        if not isinstance(plate, dict):
            continue
        slug = plate.get("slug")
        rel_path = plate.get("rel_path")
        if not _is_bare_filename(slug) or not _is_safe_rel_path(rel_path):
            continue
        slug_dir = (root / ".01_Active_Atlas_Profiles" / slug).resolve()
        path = plate_path(root, slug, str(rel_path))
        try:
            path.resolve().relative_to(slug_dir)
        except ValueError:
            findings.append(
                _finding(
                    "invalid_rel_path",
                    f"starter plate {plate.get('id')!r} rel_path resolves outside slug directory: {rel_path!r}",
                )
            )
            continue
        if not path.is_file():
            findings.append(_finding("missing_plate", f"missing plate {path}"))

    if rly_source and not Path(rly_source).is_file():
        findings.append(_finding("missing_rly_still", f"missing rly_still source {rly_source}"))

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
    excluded = {
        s.strip().lower()
        for s in (catalog.get("excluded") or [])
        if isinstance(s, str) and s.strip()
    }
    input_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    seen_staged: set[str] = set()
    for plate in catalog.get("starter_plates") or []:
        slug = plate.get("slug")
        rel_path = plate.get("rel_path")
        staged_name = plate.get("staged_name")
        if not _is_bare_filename(slug):
            raise ValueError(f"starter plate slug must be a bare slug: {slug!r}")
        if slug.strip().lower() in excluded:
            raise ValueError(f"starter plate slug is excluded: {slug!r}")
        if not _is_safe_rel_path(rel_path):
            raise ValueError(f"starter plate rel_path escapes slug directory: {rel_path!r}")
        if not _is_bare_filename(staged_name):
            raise ValueError(f"starter plate staged_name must be a bare filename: {staged_name!r}")
        if staged_name in seen_staged:
            raise ValueError(f"duplicate staged_name {staged_name!r}")
        seen_staged.add(staged_name)
        slug_dir = (root / ".01_Active_Atlas_Profiles" / slug).resolve()
        src = plate_path(root, slug, rel_path)
        src.resolve().relative_to(slug_dir)
        dest = input_dir / staged_name
        if not src.is_file():
            raise FileNotFoundError(src)
        shutil.copy2(src, dest)
        written.append(dest)
    rly = catalog.get("rly_still")
    if isinstance(rly, dict) and rly:
        source_str = rly.get("source")
        staged_name = rly.get("staged_name")
        if not isinstance(source_str, str) or not source_str.strip():
            raise ValueError("rly_still.source must be a non-empty string")
        if not _is_bare_filename(staged_name):
            raise ValueError(f"rly_still.staged_name must be a bare filename: {staged_name!r}")
        if staged_name in seen_staged:
            raise ValueError(f"duplicate staged_name {staged_name!r}")
        seen_staged.add(str(staged_name))
        source = Path(source_str)
        if not source.is_file():
            raise FileNotFoundError(source)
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
