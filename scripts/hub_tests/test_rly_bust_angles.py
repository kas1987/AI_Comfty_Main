"""CPU unit tests for scripts/rly_bust_angles.py (no GPU, no Comfy)."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_bust_angles as mod  # noqa: E402


def test_angle_specs_present() -> None:
    assert set(mod.ANGLE_SPECS) == {"all_fours_side3q", "standing_3q"}
    for spec in mod.ANGLE_SPECS.values():
        assert spec["subject_pose"].strip()
        assert spec["action"].strip()


def test_build_plan_priority20_excludes_under_21() -> None:
    plan = mod.build_plan("priority20")
    slugs = {item["slug"] for item in plan["items"]}
    assert not (slugs & mod.WITHHELD)
    assert len(slugs) == 19
    assert len(plan["items"]) == 38
    assert {item["angle_id"] for item in plan["items"]} == {"all_fours_side3q", "standing_3q"}


def test_build_plan_all78_excludes_under_21() -> None:
    plan = mod.build_plan("all78")
    slugs = {item["slug"] for item in plan["items"]}
    assert not (slugs & mod.WITHHELD)
    assert len(slugs) == 78
    assert len(plan["items"]) == 156


def test_priority_15_has_no_duplicates() -> None:
    assert len(mod.PRIORITY_15) == 15
    assert len(set(mod.PRIORITY_15)) == 15
