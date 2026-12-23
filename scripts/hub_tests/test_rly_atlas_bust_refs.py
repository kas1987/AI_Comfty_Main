"""Hermetic tests for scripts/rly_atlas_bust_refs.py (ADR 0031)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from rly_atlas_bust_refs import (  # noqa: E402
    load_catalog,
    profile_measurements,
    stage,
    validate_catalog,
)

REPO_ROOT = SCRIPTS_DIR.parent
CATALOG = REPO_ROOT / "docs" / "rly" / "atlas_bust_references.json"


def _write_profile(
    root: Path,
    slug: str,
    band: int,
    cup: str,
    cup_status: str = "natural",
    breast_status: str = "natural",
) -> None:
    path = root / ".01_Active_Atlas_Profiles" / slug / "metadata" / "profile"
    path.mkdir(parents=True, exist_ok=True)
    payload = {
        "physical": {
            "appearance": {"breast_status_reported": breast_status},
            "measurements": {
                "bra_band": band,
                "cup_letter": cup,
                "cup_status": cup_status,
            },
        }
    }
    (path / "CHARACTER_PROFILE.v2.json").write_text(json.dumps(payload), encoding="utf-8")


def _write_plate(root: Path, slug: str, rel_path: str = "media/images/sources/pornpics/side.jpg") -> Path:
    dest = root / ".01_Active_Atlas_Profiles" / slug / rel_path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(b"fake")
    return dest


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


def test_excluded_slug_rejected_in_primary_backup_and_plate() -> None:
    catalog = _mini_catalog()
    catalog["excluded"] = ["banned_slug"]
    catalog["cells"][0]["primary"] = "banned_slug"
    catalog["cells"][1]["backup"] = "banned_slug"
    catalog["starter_plates"].append(
        {
            "id": "32C_side",
            "slug": "banned_slug",
            "cell": "32C",
            "rel_path": "media/side.jpg",
            "staged_name": "banned_32c.jpg",
        }
    )
    findings = validate_catalog(catalog, workstation=False)
    excluded_findings = [item for item in findings if item["code"] == "excluded_slug_referenced"]
    assert len(excluded_findings) == 3


def test_excluded_must_be_list_of_non_empty_strings() -> None:
    catalog = _mini_catalog()
    catalog["excluded"] = "eliza_ibarra"
    assert any(
        item["code"] == "excluded" for item in validate_catalog(catalog, workstation=False)
    )
    catalog["excluded"] = [""]
    assert any(
        item["code"] == "excluded" for item in validate_catalog(catalog, workstation=False)
    )


def test_duplicates_rejected() -> None:
    catalog = _mini_catalog()
    catalog["cells"].append(dict(catalog["cells"][0], primary="other_32c"))
    catalog["starter_plates"].append(
        {
            "id": "34D_side",
            "slug": "slug_34d",
            "cell": "34D",
            "rel_path": "media/other.jpg",
            "staged_name": "slug_34d_side.jpg",
        }
    )
    codes = {item["code"] for item in validate_catalog(catalog, workstation=False)}
    assert {"duplicate_cell", "duplicate_plate_id", "duplicate_staged_name"} <= codes


def test_primary_and_bra_band_cup_mismatch_rejected() -> None:
    catalog = _mini_catalog()
    catalog["cells"][0]["primary"] = ""
    catalog["cells"][1]["bra_band"] = 38
    findings = validate_catalog(catalog, workstation=False)
    assert any(item["code"] == "cell_field" and "primary" in item["message"] for item in findings)
    assert any(item["code"] == "cell_mismatch" for item in findings)


def test_plate_cell_and_slug_cross_checks() -> None:
    catalog = _mini_catalog()
    catalog["starter_plates"][0]["slug"] = "wrong_slug"
    catalog["starter_plates"].append(
        {
            "id": "bad_cell",
            "slug": "slug_34d",
            "cell": "99Z",
            "rel_path": "media/a.jpg",
            "staged_name": "bad_cell.jpg",
        }
    )
    codes = {item["code"] for item in validate_catalog(catalog, workstation=False)}
    assert {"plate_slug_mismatch", "plate_cell_unknown"} <= codes


@pytest.mark.parametrize(
    "bad_rel",
    [
        "../other_slug/a.jpg",
        "media/../../escape.jpg",
        "/abs/path.jpg",
        "C:/win/abs.jpg",
    ],
)
def test_rel_path_traversal_rejected(bad_rel: str) -> None:
    catalog = _mini_catalog()
    catalog["starter_plates"][0]["rel_path"] = bad_rel
    findings = validate_catalog(catalog, workstation=False)
    assert any(item["code"] == "invalid_rel_path" for item in findings)


@pytest.mark.parametrize("bad_name", ["sub/file.jpg", "sub\\file.jpg", "../file.jpg", ".."])
def test_non_bare_staged_name_rejected(bad_name: str) -> None:
    catalog = _mini_catalog()
    catalog["starter_plates"][0]["staged_name"] = bad_name
    findings = validate_catalog(catalog, workstation=False)
    assert any(item["code"] == "invalid_staged_name" for item in findings)


def test_rly_still_validation_and_stage_error(tmp_path: Path) -> None:
    catalog = _mini_catalog()
    catalog["rly_still"] = {"source": str(tmp_path / "missing.png")}
    codes = {item["code"] for item in validate_catalog(catalog, workstation=False)}
    assert "rly_still_field" in codes

    catalog["rly_still"] = {"source": str(tmp_path / "missing.png"), "staged_name": "sub/still.png"}
    codes = {item["code"] for item in validate_catalog(catalog, workstation=False)}
    assert "invalid_staged_name" in codes

    catalog["rly_still"] = {"source": str(tmp_path / "missing.png"), "staged_name": "still.png"}
    for entry in catalog["cells"]:
        _write_profile(tmp_path, entry["primary"], entry["bra_band"], entry["cup_letter"])
    _write_plate(tmp_path, "slug_34d")
    findings = validate_catalog(catalog, atlas_root=tmp_path, workstation=True)
    assert any(item["code"] == "missing_rly_still" for item in findings)

    with pytest.raises(FileNotFoundError):
        stage(catalog, atlas_root=tmp_path, input_dir=tmp_path / "input")


def test_cup_and_breast_status_conflict_reported(tmp_path: Path) -> None:
    catalog = _mini_catalog()
    for entry in catalog["cells"]:
        if entry["cell"] == "34D":
            _write_profile(
                tmp_path,
                entry["primary"],
                entry["bra_band"],
                entry["cup_letter"],
                cup_status="natural",
                breast_status="augmented",
            )
        else:
            _write_profile(tmp_path, entry["primary"], entry["bra_band"], entry["cup_letter"])
    _write_plate(tmp_path, "slug_34d")
    codes = {item["code"] for item in validate_catalog(catalog, atlas_root=tmp_path, workstation=True)}
    assert {"tissue_conflict", "tissue_drift"} <= codes


def test_unreadable_profile_returns_structured_finding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    catalog = _mini_catalog()
    for entry in catalog["cells"]:
        _write_profile(tmp_path, entry["primary"], entry["bra_band"], entry["cup_letter"])
    _write_plate(tmp_path, "slug_34d")

    bad_path = (
        tmp_path
        / ".01_Active_Atlas_Profiles"
        / "slug_32c"
        / "metadata"
        / "profile"
        / "CHARACTER_PROFILE.v2.json"
    )
    bad_path.write_text("{not valid json", encoding="utf-8")
    assert profile_measurements(tmp_path, "slug_32c")["_unreadable"] is True

    orig_read_text = Path.read_text

    def _boom(self: Path, *args, **kwargs):
        if "slug_32d" in self.parts and self.name == "CHARACTER_PROFILE.v2.json":
            raise OSError("permission denied")
        return orig_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", _boom)
    findings = validate_catalog(catalog, atlas_root=tmp_path, workstation=True)
    unreadable = [item for item in findings if item["code"] == "unreadable_profile"]
    assert len(unreadable) == 2
    assert any("slug_32c" in item["message"] for item in unreadable)
    assert any("slug_32d" in item["message"] for item in unreadable)


def test_backup_none_is_allowed_non_string_is_rejected() -> None:
    catalog = _mini_catalog()
    catalog["cells"][0]["backup"] = None
    assert not any(
        item["code"] == "cell_field" and "backup" in item["message"]
        for item in validate_catalog(catalog, workstation=False)
    )
    catalog["cells"][0]["backup"] = 12
    findings = validate_catalog(catalog, workstation=False)
    assert any(
        item["code"] == "cell_field" and "backup must be a string or null" in item["message"]
        for item in findings
    )


@pytest.mark.parametrize("key,value", [("id", 7), ("slug", ["slug_34d"]), ("cell", 34)])
def test_starter_plate_id_slug_cell_must_be_strings(key: str, value: object) -> None:
    catalog = _mini_catalog()
    catalog["starter_plates"][0][key] = value
    findings = validate_catalog(catalog, workstation=False)
    assert any(
        item["code"] == "plate_field" and f"starter plate {key} must be a string" in item["message"]
        for item in findings
    )


def test_rly_still_staged_name_collision_is_rejected(tmp_path: Path) -> None:
    catalog = _mini_catalog()
    catalog["rly_still"] = {
        "source": str(tmp_path / "still.png"),
        "staged_name": "slug_34d_side.jpg",
    }
    findings = validate_catalog(catalog, workstation=False)
    assert any(item["code"] == "duplicate_staged_name" for item in findings)

    src = tmp_path / ".01_Active_Atlas_Profiles" / "slug_34d" / "media" / "images" / "sources" / "pornpics"
    src.mkdir(parents=True)
    (src / "side.jpg").write_bytes(b"plate")
    (tmp_path / "still.png").write_bytes(b"still")
    with pytest.raises(ValueError, match="duplicate staged_name"):
        stage(catalog, atlas_root=tmp_path, input_dir=tmp_path / "input")


def test_workstation_plate_lookup_skips_non_bare_slug(tmp_path: Path) -> None:
    catalog = _mini_catalog()
    catalog["starter_plates"][0]["slug"] = "../escape"
    for entry in catalog["cells"]:
        _write_profile(tmp_path, entry["primary"], entry["bra_band"], entry["cup_letter"])
    findings = validate_catalog(catalog, atlas_root=tmp_path, workstation=True)
    assert any(item["code"] == "invalid_slug" for item in findings)
    assert not any(item["code"] == "missing_plate" for item in findings)
