"""Hermetic tests for scripts/rly_bust_baseline.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from rly_bust_baseline import WITHHELD, batch_id_for, load_json  # noqa: E402

REPO_ROOT = SCRIPTS_DIR.parent
RECIPE = REPO_ROOT / "docs" / "rly" / "bust_baseline" / "recipe.json"


def test_recipe_pins_one_shared_house_sentence() -> None:
    recipe = load_json(RECIPE)
    assert recipe["style"].startswith("Her large natural breasts rest heavy")
    assert "{trigger}" in recipe["subject_template"]
    assert "rlyaspen" not in recipe["subject_template"]
    assert recipe["tools"]["breast_slider"] == 0.0
    assert recipe["seed"] == 104100
    assert recipe["batch_size"] == 10
    assert set(recipe["archived_under_21"]) == WITHHELD


def test_batch_ids_group_adults_by_ten() -> None:
    assert batch_id_for(0, 10) == "batch_01"
    assert batch_id_for(9, 10) == "batch_01"
    assert batch_id_for(10, 10) == "batch_02"


def test_dead_constants_and_private_seam_wrappers_removed() -> None:
    import rly_bust_baseline as baseline

    for name in (
        "WORKFLOW",
        "ART",
        "fetch_info",
        "convert_workflow",
        "post_prompt",
        "wait_prompt",
        "output_paths",
        "first_valid_plate",
        "patch_baseline_prompt",
    ):
        assert not hasattr(baseline, name), f"dead symbol {name!r} should be removed"
