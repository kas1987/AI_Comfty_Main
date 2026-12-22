"""Hermetic tests for scripts/rly_atlas_bust_refs.py (ADR 0031)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from rly_atlas_bust_refs import (  # noqa: E402
    load_catalog,
    stage,
    validate_catalog,
)

REPO_ROOT = SCRIPTS_DIR.parent
CATALOG = REPO_ROOT / "docs" / "rly" / "atlas_bust_references.json"


def _write_profile(root: Path, slug: str, band: int, cup: str, tissue: str = "natural") -> None:
    path = root / ".01_Active_Atlas_Profiles" / slug / "metadata" / "profile"
    path.mkdir(parents=True)
    payload = {
        "physical": {
            "appearance": {"breast_status_reported": tissue},
            "measurements": {
                "bra_band": band,
                "cup_letter": cup,
                "cup_status": tissue,
            },
        }
    }
    (path / "CHARACTER_PROFILE.v2.json").write_text(json.dumps(payload), encoding="utf-8")


def _mini_catalog() -> dict:
    return {
        "schema": "rly.atlas_bust_references.v1",
        "cells": [
            {
                "cell": cell,
                "tissue": "natural",
                "primary": f"slug_{cell.lower()}",
                "backup": f"backup_{cell.lower()}",
                "bra_band": int(cell[:2]),
                "cup_letter": cell[2:],
            }
            for cell in ("32C", "32D", "34C", "34D", "36C", "36D")
        ],
        "starter_plates": [
            {
                "id": "34D_side",
                "slug": "slug_34d",
                "cell": "34D",
                "rel_path": "media/images/sources/pornpics/side.jpg",
                "staged_name": "slug_34d_side.jpg",
            }
        ],
        "rly_still": {},
    }


def test_tracked_catalog_schema_without_atlas() -> None:
    findings = validate_catalog(load_catalog(CATALOG), workstation=False)
    assert findings == []


def test_band_drift_is_reported(tmp_path: Path) -> None:
    catalog = _mini_catalog()
    for entry in catalog["cells"]:
        band = 99 if entry["cell"] == "34D" else entry["bra_band"]
        _write_profile(tmp_path, entry["primary"], band, entry["cup_letter"])
    plate = tmp_path / ".01_Active_Atlas_Profiles" / "slug_34d" / "media" / "images" / "sources" / "pornpics"
    plate.mkdir(parents=True)
    (plate / "side.jpg").write_bytes(b"fake")
    findings = validate_catalog(catalog, atlas_root=tmp_path, workstation=True)
    assert any(item["code"] == "band_drift" for item in findings)


def test_stage_copies_named_plates(tmp_path: Path) -> None:
    catalog = _mini_catalog()
    src = tmp_path / ".01_Active_Atlas_Profiles" / "slug_34d" / "media" / "images" / "sources" / "pornpics"
    src.mkdir(parents=True)
    (src / "side.jpg").write_bytes(b"plate")
    out = tmp_path / "input"
    written = stage(catalog, atlas_root=tmp_path, input_dir=out)
    assert written[0].read_bytes() == b"plate"
    assert written[0].name == "slug_34d_side.jpg"
