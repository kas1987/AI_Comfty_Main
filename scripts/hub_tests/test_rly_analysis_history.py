"""Hermetic tests for scripts/rly_analysis_history.py (ADR 0040)."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from rly_active_roster import ACTIVE_COUNT, ARCHIVED_UNDER_21  # noqa: E402
from rly_analysis_history import (  # noqa: E402
    HISTORY_SCHEMA,
    INDEX_SCHEMA,
    PASS_SCHEMA,
    compact_pass_finding,
    main,
    rebuild,
    show_slug,
    validate,
)

REPO_ROOT = SCRIPTS_DIR.parent
LIVE_SCHEMA = REPO_ROOT / "docs" / "rly" / "schema" / "rly_analysis_v1.json"
LIVE_POPULATION = REPO_ROOT / "docs" / "rly" / "population_alignment.json"
LIVE_PASS = REPO_ROOT / "docs" / "rly" / "analysis" / "passes" / "2026-12-21T2311-bust-eval.json"
LIVE_ASHA = REPO_ROOT / "docs" / "rly" / "analysis" / "characters" / "asha.json"


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _fixture_slugs() -> list[str]:
    slugs = ["asha", "bea"]
    index = 0
    while len(slugs) < ACTIVE_COUNT:
        candidate = f"c{index:02d}"
        if candidate not in slugs:
            slugs.append(candidate)
        index += 1
    return slugs


def _population_row(slug: str, *, cup_est: str = "32C") -> dict:
    age = 22 if slug == "asha" else 21
    return {
        "slug": slug,
        "demographics": {"age_years": age},
        "proposed_body": {
            "bust_action": "slightly_smaller" if slug == "asha" else "scale_larger",
            "cup_est": cup_est if slug == "asha" else "34D",
            "band_est": "32" if slug == "asha" else "34",
            "frame_build": "athletic" if slug == "asha" else "slim",
            "recommended_hang_target": "athletic_supported_natural" if slug == "asha" else "natural_soft",
            "rationale": "fixture rationale" if slug == "asha" else f"fixture {slug}",
        },
        "pre_hitl_confidence": 0.87 if slug == "asha" else 0.8,
        "confidence_band": "high",
    }


def _pass_row(slug: str) -> dict:
    return {
        "slug": slug,
        "age_years": 22 if slug == "asha" else 21,
        "still_pass": {
            "reviewer": "four_batch_subagent_pass",
            "visual_hold": 3,
            "final_direction": "smaller_controlled" if slug == "asha" else "stay_og",
        },
        "cross_team": {"family_match": slug == "asha"},
        "media": {"author_first_plate_is_video": slug == "asha"},
        "canon_overwrite": False,
    }


def _population_fixture() -> dict:
    return {
        "schema": "rly.population_alignment.v1",
        "status": "estimated_hypothesis",
        "canon_overwrite": False,
        "roster": {
            "adult_only": True,
            "archived_excluded": sorted(ARCHIVED_UNDER_21),
        },
        "characters": [_population_row(slug) for slug in _fixture_slugs()],
    }


def _pass_fixture() -> dict:
    return {
        "schema": PASS_SCHEMA,
        "pass_id": "2026-12-21T2311-bust-eval",
        "measured_at": "2026-12-21T23:11:00-05:00",
        "kind": "bust_baseline_hitl",
        "status": "hitl_data_point",
        "canon_overwrite": False,
        "adult_only": True,
        "sources": {"population_alignment": "docs/rly/population_alignment.json"},
        "roster_summary": {"family_agree": 1, "family_disagree": 1},
        "characters": [_pass_row(slug) for slug in _fixture_slugs()],
    }


def _seed_tree(root: Path) -> None:
    schema_dest = root / "docs" / "rly" / "schema" / "rly_analysis_v1.json"
    schema_dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(LIVE_SCHEMA, schema_dest)
    _write_json(root / "docs" / "rly" / "population_alignment.json", _population_fixture())
    _write_json(
        root / "docs" / "rly" / "analysis" / "passes" / "2026-12-21T2311-bust-eval.json",
        _pass_fixture(),
    )
    profiles = root / "docs" / "rly" / "profiles"
    profiles.mkdir(parents=True, exist_ok=True)
    for slug in _fixture_slugs():
        (profiles / f"{slug}_profile.json").write_text(
            json.dumps({"slug": slug, "review_status": "unreviewed"}) + "\n",
            encoding="utf-8",
        )


def test_rebuild_projects_population_and_pass(tmp_path: Path) -> None:
    _seed_tree(tmp_path)
    assert rebuild(tmp_path) == []
    asha = json.loads((tmp_path / "docs" / "rly" / "analysis" / "characters" / "asha.json").read_text(encoding="utf-8"))
    assert asha["schema"] == HISTORY_SCHEMA
    assert asha["canon_overwrite"] is False
    assert [row["pass_id"] for row in asha["passes"]] == [
        "population_alignment.v1",
        "2026-12-21T2311-bust-eval",
    ]
    assert asha["passes"][0]["finding"]["cup_est"] == "32C"
    assert asha["passes"][1]["finding"]["cross_team"]["family_match"] is True
    assert asha["passes"][1]["kind"] == "bust_baseline_hitl"
    index = json.loads((tmp_path / "docs" / "rly" / "analysis" / "index.json").read_text(encoding="utf-8"))
    assert index["schema"] == INDEX_SCHEMA
    assert index["canon_overwrite"] is False
    assert validate(tmp_path) == []


def test_rebuild_does_not_write_profiles(tmp_path: Path) -> None:
    _seed_tree(tmp_path)
    profile = tmp_path / "docs" / "rly" / "profiles" / "asha_profile.json"
    before = profile.read_text(encoding="utf-8")
    assert rebuild(tmp_path) == []
    assert profile.read_text(encoding="utf-8") == before


def test_validate_fails_on_sidecar_drift(tmp_path: Path) -> None:
    _seed_tree(tmp_path)
    assert rebuild(tmp_path) == []
    path = tmp_path / "docs" / "rly" / "analysis" / "characters" / "asha.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["passes"][0]["finding"]["cup_est"] = "99Z"
    _write_json(path, payload)
    errors = validate(tmp_path)
    assert errors
    assert any("drifted" in item or "immutable" in item for item in errors)


def test_validate_fails_when_sidecar_missing(tmp_path: Path) -> None:
    _seed_tree(tmp_path)
    assert rebuild(tmp_path) == []
    (tmp_path / "docs" / "rly" / "analysis" / "characters" / "bea.json").unlink()
    errors = validate(tmp_path)
    assert any("missing sidecar" in item or "snapshot is missing" in item for item in errors)


def test_validate_fails_when_age_or_adult_only_missing(tmp_path: Path) -> None:
    _seed_tree(tmp_path)
    pass_path = tmp_path / "docs" / "rly" / "analysis" / "passes" / "2026-12-21T2311-bust-eval.json"
    payload = json.loads(pass_path.read_text(encoding="utf-8"))
    payload.pop("adult_only")
    payload["characters"][0].pop("age_years")
    payload["characters"].append({"slug": "nova", "still_pass": {"final_direction": "stay_og"}})
    _write_json(pass_path, payload)
    errors = rebuild(tmp_path)
    assert errors
    assert any("adult_only" in item for item in errors)
    assert any("age_years" in item for item in errors)


def test_rebuild_refuses_unexpected_sidecar(tmp_path: Path) -> None:
    _seed_tree(tmp_path)
    assert rebuild(tmp_path) == []
    extra = tmp_path / "docs" / "rly" / "analysis" / "characters" / "extra.json"
    extra.write_text("{}\n", encoding="utf-8")
    errors = rebuild(tmp_path)
    assert any("unexpected sidecar" in item for item in errors)
    assert extra.is_file()


def test_show_fails_when_sidecar_drifted(tmp_path: Path) -> None:
    _seed_tree(tmp_path)
    assert rebuild(tmp_path) == []
    path = tmp_path / "docs" / "rly" / "analysis" / "characters" / "asha.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["canon_overwrite"] = True
    _write_json(path, payload)
    shown, errors = show_slug("asha", tmp_path)
    assert shown is None
    assert errors


def test_validate_fails_when_under_21_appears(tmp_path: Path) -> None:
    _seed_tree(tmp_path)
    pass_path = tmp_path / "docs" / "rly" / "analysis" / "passes" / "2026-12-21T2311-bust-eval.json"
    payload = json.loads(pass_path.read_text(encoding="utf-8"))
    payload["characters"].append(
        {
            "slug": "georgia",
            "age_years": 19,
            "still_pass": {"final_direction": "stay_og"},
            "canon_overwrite": False,
        }
    )
    _write_json(pass_path, payload)
    errors = rebuild(tmp_path)
    assert errors
    assert any("under-21" in item or "under 21" in item for item in errors)


def test_validate_fails_when_canon_overwrite_true(tmp_path: Path) -> None:
    _seed_tree(tmp_path)
    assert rebuild(tmp_path) == []
    path = tmp_path / "docs" / "rly" / "analysis" / "characters" / "asha.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["canon_overwrite"] = True
    _write_json(path, payload)
    errors = validate(tmp_path)
    assert any("canon_overwrite" in item for item in errors)


def test_cli_rebuild_validate_and_show(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _seed_tree(tmp_path)
    assert main(["rebuild", "--root", str(tmp_path)]) == 0
    assert main(["validate", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["show", "--slug", "asha", "--root", str(tmp_path)]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["slug"] == "asha"
    assert shown["passes"][0]["source"] == "docs/rly/population_alignment.json"
    character_files = list((tmp_path / "docs" / "rly" / "analysis" / "characters").glob("*.json"))
    slugs = {path.stem for path in character_files}
    assert slugs == set(_fixture_slugs())
    assert slugs.isdisjoint(ARCHIVED_UNDER_21)


def test_live_tree_validate() -> None:
    if not (LIVE_SCHEMA.is_file() and LIVE_POPULATION.is_file() and LIVE_PASS.is_file()):
        pytest.skip("live analysis tree absent")
    errors = validate(REPO_ROOT)
    assert errors == []


@pytest.mark.parametrize("bad_slug", ["../evil", "Asha", "foo/bar"])
def test_rejects_traversal_and_invalid_slugs(tmp_path: Path, bad_slug: str) -> None:
    _seed_tree(tmp_path)
    pass_path = tmp_path / "docs" / "rly" / "analysis" / "passes" / "2026-12-21T2311-bust-eval.json"
    payload = json.loads(pass_path.read_text(encoding="utf-8"))
    payload["characters"][0]["slug"] = bad_slug
    _write_json(pass_path, payload)
    errors = rebuild(tmp_path)
    assert errors
    assert any("slug must match" in item for item in errors)
    characters = tmp_path / "docs" / "rly" / "analysis" / "characters"
    assert not characters.exists() or not any(characters.glob("*.json"))
    escaped = tmp_path / "docs" / "rly" / "analysis" / "evil.json"
    assert not escaped.exists()
    shown, show_errors = show_slug(bad_slug, tmp_path)
    assert shown is None
    assert any("slug must match" in item for item in show_errors)


def test_show_cli_rejects_invalid_slug(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _seed_tree(tmp_path)
    assert rebuild(tmp_path) == []
    assert main(["show", "--slug", "../evil", "--root", str(tmp_path)]) == 1
    captured = capsys.readouterr()
    assert "slug must match" in captured.out
    assert not (tmp_path / "docs" / "rly" / "analysis" / "evil.json").exists()


def test_unknown_pass_shape_fails_closed(tmp_path: Path) -> None:
    _seed_tree(tmp_path)
    pass_path = tmp_path / "docs" / "rly" / "analysis" / "passes" / "2026-12-21T2311-bust-eval.json"
    payload = json.loads(pass_path.read_text(encoding="utf-8"))
    payload["characters"][0] = {
        "slug": "asha",
        "age_years": 22,
        "mystery_score": 9,
        "canon_overwrite": False,
    }
    _write_json(pass_path, payload)
    errors = rebuild(tmp_path)
    assert errors
    assert any("unknown pass character shape" in item for item in errors)
    finding, finding_errors = compact_pass_finding(payload["characters"][0], "row")
    assert finding is None
    assert any("unknown pass character shape" in item for item in finding_errors)


def test_requires_all_78_adult_slugs(tmp_path: Path) -> None:
    _seed_tree(tmp_path)
    pass_path = tmp_path / "docs" / "rly" / "analysis" / "passes" / "2026-12-21T2311-bust-eval.json"
    payload = json.loads(pass_path.read_text(encoding="utf-8"))
    payload["characters"] = payload["characters"][:-1]
    _write_json(pass_path, payload)
    errors = rebuild(tmp_path)
    assert errors
    assert any(f"expected {ACTIVE_COUNT} adult slugs" in item for item in errors)
    assert any("missing adult slugs" in item for item in errors)


def test_refuses_silent_population_regeneration_when_sidecars_deleted(tmp_path: Path) -> None:
    _seed_tree(tmp_path)
    assert rebuild(tmp_path) == []
    pop_path = tmp_path / "docs" / "rly" / "population_alignment.json"
    pop = json.loads(pop_path.read_text(encoding="utf-8"))
    for row in pop["characters"]:
        if row["slug"] == "asha":
            row["cup_est"] = "99Z"
    _write_json(pop_path, pop)

    # Deleting one sidecar must NOT allow regenerating that slug from the mutated report
    asha_sidecar = tmp_path / "docs" / "rly" / "analysis" / "characters" / "asha.json"
    asha_sidecar.unlink()
    errors_one = rebuild(tmp_path)
    assert any("asha" in item and "snapshot is missing" in item for item in errors_one)
    assert not asha_sidecar.exists()

    # Deleting ALL sidecars while index.json exists must also refuse regeneration
    for p in (tmp_path / "docs" / "rly" / "analysis" / "characters").glob("*.json"):
        p.unlink()
    errors_all = rebuild(tmp_path)
    assert any("snapshot is missing" in item for item in errors_all)
    assert not asha_sidecar.exists()


def test_rebuild_preserves_immutable_population_pass(tmp_path: Path) -> None:
    _seed_tree(tmp_path)
    assert rebuild(tmp_path) == []
    asha_path = tmp_path / "docs" / "rly" / "analysis" / "characters" / "asha.json"
    before = json.loads(asha_path.read_text(encoding="utf-8"))
    population_path = tmp_path / "docs" / "rly" / "population_alignment.json"
    population = json.loads(population_path.read_text(encoding="utf-8"))
    population["characters"][0]["proposed_body"]["cup_est"] = "99Z"
    _write_json(population_path, population)
    errors = rebuild(tmp_path)
    assert errors
    assert any("immutable" in item for item in errors)
    after = json.loads(asha_path.read_text(encoding="utf-8"))
    assert after["passes"][0]["finding"]["cup_est"] == "32C"
    assert after == before
    validate_errors = validate(tmp_path)
    assert any("immutable" in item for item in validate_errors)


def test_draft_2020_12_validates_asha_sidecar() -> None:
    jsonschema = pytest.importorskip("jsonschema")
    from jsonschema import Draft202012Validator

    if not (LIVE_SCHEMA.is_file() and LIVE_ASHA.is_file()):
        pytest.skip("live asha sidecar absent")
    schema = json.loads(LIVE_SCHEMA.read_text(encoding="utf-8"))
    asha = json.loads(LIVE_ASHA.read_text(encoding="utf-8"))
    nested_ids = [
        name
        for name, definition in (schema.get("$defs") or {}).items()
        if isinstance(definition, dict) and "$id" in definition
    ]
    assert nested_ids == []
    history_schema = {
        "$schema": schema["$schema"],
        "$defs": schema["$defs"],
        "$ref": "#/$defs/history",
    }
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(history_schema).validate(asha)
    assert jsonschema.__name__ == "jsonschema"
