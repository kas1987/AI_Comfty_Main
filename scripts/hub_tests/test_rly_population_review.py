"""Hermetic tests for scripts/rly_population_review.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from rly_active_roster import ACTIVE_COUNT, ARCHIVED_UNDER_21  # noqa: E402
from rly_population_review import (  # noqa: E402
    DISCLAIMER,
    EVIDENCE_SOURCE,
    HYPOTHESIS_STATUS,
    JSON_PATH,
    MD_PATH,
    SCHEMA_CONST,
    SHELF,
    build_report,
    main,
    render_markdown,
    validate_markdown,
    validate_report,
)

REPO_ROOT = SCRIPTS_DIR.parent
SHELF_READY = (SHELF / "Aspen" / "character.json").is_file()


pytestmark = pytest.mark.skipif(not SHELF_READY, reason="workstation author cards absent")


def _report() -> dict:
    return build_report()


def test_seventy_eight_active_adults_and_archived_exclusion() -> None:
    report = _report()
    slugs = [card["slug"] for card in report["characters"]]
    assert report["schema"] == SCHEMA_CONST
    assert len(slugs) == ACTIVE_COUNT == 78
    assert report["roster"]["active_count"] == 78
    assert set(slugs).isdisjoint(ARCHIVED_UNDER_21)
    for banned in ("georgia", "ione", "taliya", "winnie"):
        assert banned not in slugs
    for card in report["characters"]:
        assert card["demographics"]["age_years"] >= 21


def test_hypothesis_and_non_atlas_markers() -> None:
    report = _report()
    assert report["disclaimer"] == DISCLAIMER
    assert report["status"] == HYPOTHESIS_STATUS
    assert report["evidence_source"] == EVIDENCE_SOURCE
    assert report["atlas_stage1"] is False
    assert report["canon_overwrite"] is False
    for card in report["characters"]:
        proposed = card["proposed_body"]
        assert proposed["status"] == "estimated_hypothesis"
        assert proposed["evidence_source"] == "holistic_agent_review"
        assert proposed["atlas_stage1"] is False
        assert proposed["canon_overwrite"] is False
        assert card["status"] == "estimated_hypothesis"


def test_determinism_and_no_timestamps_in_computed_scores() -> None:
    first = _report()
    second = _report()
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)
    blob = json.dumps(first)
    assert "generated_at" not in blob
    assert "timestamp" not in blob
    assert '"measured"' not in blob
    for card in first["characters"]:
        assert isinstance(card["pre_hitl_confidence"], float)
        assert "T" not in str(card["pre_hitl_confidence"])


def test_confidence_band_bounds() -> None:
    report = _report()
    for card in report["characters"]:
        value = card["pre_hitl_confidence"]
        assert 0.05 <= value <= 1.00
        band = card["confidence_band"]
        if value >= 0.85:
            assert band == "high"
        elif value >= 0.65:
            assert band == "medium"
        elif value >= 0.40:
            assert band == "low"
        else:
            assert band == "below_floor"
        breakdown = card["confidence_breakdown"]
        assert breakdown["start"] == 1.00
        assert breakdown["clamped"] == value


def test_bust_action_distribution_is_non_degenerate() -> None:
    report = _report()
    actions = {card["proposed_body"]["bust_action"] for card in report["characters"]}
    assert actions == {"scale_larger", "slightly_smaller", "hold_adjust_shape"}
    counts = report["aggregates"]["distributions"]["bust_action"]
    assert counts["scale_larger"] < 70
    assert counts["slightly_smaller"] >= 1
    assert counts["hold_adjust_shape"] >= 1


def test_validate_accepts_fresh_rebuild() -> None:
    report = _report()
    assert validate_report(report, expected=report) == []
    markdown = render_markdown(report)
    assert validate_markdown(markdown) == []
    assert DISCLAIMER in markdown


def test_cli_build_validate_summary(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    json_out = tmp_path / "population_alignment.json"
    md_out = tmp_path / "population_alignment.md"
    assert main(["build", "--json-out", str(json_out), "--md-out", str(md_out)]) == 0
    built = capsys.readouterr().out
    assert "wrote" in built
    assert main(["validate", "--json-out", str(json_out), "--md-out", str(md_out)]) == 0
    validated = capsys.readouterr().out
    assert "OK:" in validated
    assert main(["summary"]) == 0
    summary = capsys.readouterr().out
    assert "estimated_hypothesis" in summary or "pre-HITL" in summary


def test_on_disk_outputs_match_rebuild_when_present() -> None:
    if not JSON_PATH.is_file() or not MD_PATH.is_file():
        pytest.skip("population alignment outputs not built yet")
    loaded = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    expected = _report()
    assert validate_report(loaded, expected=expected) == []
    assert validate_markdown(MD_PATH.read_text(encoding="utf-8")) == []
