"""CPU unit tests for scripts/rly_bust_side_series.py (no GPU, no Comfy)."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_bust_side_series as mod  # noqa: E402


def test_posture_specs_match_adr_0030_pitches() -> None:
    assert set(mod.POSTURE_SPECS) == {"stand_side", "lean_side", "all_fours_side"}
    assert mod.POSTURE_SPECS["stand_side"]["posture"] == "stand"
    assert mod.POSTURE_SPECS["stand_side"]["pitch_deg"] == 0.0
    assert mod.POSTURE_SPECS["lean_side"]["posture"] == "lean"
    assert mod.POSTURE_SPECS["lean_side"]["pitch_deg"] == 30.0
    assert mod.POSTURE_SPECS["all_fours_side"]["posture"] == "all-fours"
    assert mod.POSTURE_SPECS["all_fours_side"]["pitch_deg"] == 90.0


def test_build_plan_priority19_covers_all_three_postures() -> None:
    plan = mod.build_plan("priority19")
    slugs = {item["slug"] for item in plan["items"]}
    assert not (slugs & mod.WITHHELD)
    assert len(slugs) == 19
    assert len(plan["items"]) == 57
    assert {item["posture_id"] for item in plan["items"]} == {
        "stand_side",
        "lean_side",
        "all_fours_side",
    }


def test_build_plan_all78_excludes_under_21() -> None:
    plan = mod.build_plan("all78")
    slugs = {item["slug"] for item in plan["items"]}
    assert not (slugs & mod.WITHHELD)
    assert len(slugs) == 78
    assert len(plan["items"]) == 234
