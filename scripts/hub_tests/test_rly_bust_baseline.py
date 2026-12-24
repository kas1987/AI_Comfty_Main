"""Hermetic tests for scripts/rly_bust_baseline.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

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


def test_db_path_defaults_to_veil_projection(monkeypatch: pytest.MonkeyPatch) -> None:
    import rly_bust_baseline as baseline
    import rly_cast_paths as cast_paths

    monkeypatch.delenv("VEIL_RLY_ROOT", raising=False)
    expected = cast_paths.veil_bust_baseline_db_path()
    assert expected == (
        REPO_ROOT.parent / ".135_Veil_RLY" / "dbs" / "rly_bust_baseline" / "rly_bust_baseline.db"
    )
    assert baseline.resolve_db_path() == expected
    assert baseline.veil_bust_baseline_db_path() == expected


def test_db_path_explicit_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import rly_bust_baseline as baseline

    monkeypatch.delenv("VEIL_RLY_ROOT", raising=False)
    custom = tmp_path / "custom_baseline.db"
    assert baseline.resolve_db_path(custom) == custom
    assert baseline.resolve_db_path(str(custom)) == custom


def test_veil_root_redirects_default_db_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import rly_bust_baseline as baseline

    veil = tmp_path / "veil_db_root"
    veil.mkdir()
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    expected_default = veil / "dbs" / "rly_bust_baseline" / "rly_bust_baseline.db"
    assert baseline.resolve_db_path() == expected_default
    assert baseline.veil_bust_baseline_db_path() == expected_default
    custom = tmp_path / "override_baseline.db"
    assert baseline.resolve_db_path(custom) == custom


def test_cli_db_path_is_honored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import rly_bust_baseline as baseline

    seen: dict[str, Path] = {}

    def fake_build(db_path=None):
        seen["path"] = baseline.resolve_db_path(db_path)
        return seen["path"]

    monkeypatch.setattr(baseline, "build_db", fake_build)
    custom = tmp_path / "cli_baseline.db"
    assert baseline.main(["build-db", "--db-path", str(custom)]) == 0
    assert seen["path"] == custom
    capsys.readouterr()
    monkeypatch.delenv("VEIL_RLY_ROOT", raising=False)
    assert baseline.main(["build-db"]) == 0
    assert seen["path"] == baseline.veil_bust_baseline_db_path()
