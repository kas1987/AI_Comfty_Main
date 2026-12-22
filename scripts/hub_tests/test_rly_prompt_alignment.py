"""Hermetic tests for scripts/rly_prompt_alignment.py (ADR 0030)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from rly_prompt_alignment import (  # noqa: E402
    ROSTER_PATH,
    main,
    validate_roster,
)

REPO_ROOT = SCRIPTS_DIR.parent


def _roster() -> dict:
    return json.loads(ROSTER_PATH.read_text(encoding="utf-8"))


def _by_slug(payload: dict, slug: str) -> dict:
    for row in payload["characters"]:
        if row["slug"] == slug:
            return row
    raise AssertionError(f"missing slug {slug}")


def test_live_prompt_alignment_roster_passes() -> None:
    payload = _roster()
    assert validate_roster(payload, workstation=True) == []
    assert payload["counts"]["characters"] == 78
    assert payload["counts"]["never_ran"] == 58
    assert payload["counts"]["studio_ran"] == 7
    assert payload["counts"]["under_21"] == 0


def test_aspen_first_run_keeps_author_small_bust() -> None:
    aspen = _by_slug(_roster(), "aspen")
    assert aspen["trigger"] == "rlyaspen"
    assert "small bust" in aspen["first_run_prompt"]
    assert "large bust" in aspen["veil_prompt"]
    assert aspen["repeatable_status"] == "unlocked"
    assert aspen["host"] is None
    assert aspen["generated_consensus"] is True


def test_annika_pins_trained_trigger_not_filename() -> None:
    annika = _by_slug(_roster(), "annika")
    assert annika["trigger"] == "rllyannika"
    assert "rllyannika" in annika["appearance_clause"]
    assert any(item["field"] == "trigger" and item["other_value"] == "rlyannika" for item in annika["conflicts"])


def test_thin_cards_stay_trigger_only() -> None:
    payload = _roster()
    for slug in ("chelsea", "cora", "raegan", "steph"):
        row = _by_slug(payload, slug)
        assert row["appearance_status"] == "trigger_only"
        assert row["first_run_prompt"] == f"trigger {row['trigger']}"
        assert row["identity_body_clause"] is None


def test_under_21_studio_first_run_is_withheld() -> None:
    payload = _roster()
    withheld = [row["slug"] for row in payload["characters"] if row["studio_first_run"] == "withheld_under_21"]
    assert withheld == []
    live = {row["slug"] for row in payload["characters"]}
    assert live.isdisjoint({"georgia", "ione", "taliya", "winnie"})


def test_wrong_trigger_is_rejected() -> None:
    payload = _roster()
    payload["characters"][0]["trigger"] = "wrong"
    errors = validate_roster(payload, workstation=False)
    assert any("appearance_clause must contain trigger" in error or "trigger must match" in error for error in errors)


def test_cli_validate_ok() -> None:
    assert main(["validate"]) == 0
    assert main(["validate", "--no-workstation"]) == 0
