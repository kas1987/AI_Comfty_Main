"""CPU unit tests for scripts/rly_bust_angles.py (no GPU, no Comfy)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_bust_angles as mod  # noqa: E402
import rly_bust_render_kernel as kernel  # noqa: E402


def test_angle_specs_present() -> None:
    assert set(mod.ANGLE_SPECS) == {"all_fours_side3q", "standing_3q"}
    for spec in mod.ANGLE_SPECS.values():
        assert spec["subject_pose"].strip()
        assert spec["action"].strip()
        assert "no back arch" not in spec["action"].lower()
    assert (mod.ANGLE_SPECS["all_fours_side3q"]["width"], mod.ANGLE_SPECS["all_fours_side3q"]["height"]) == (1216, 832)
    assert (mod.ANGLE_SPECS["standing_3q"]["width"], mod.ANGLE_SPECS["standing_3q"]["height"]) == (832, 1216)


def test_build_plan_priority20_excludes_under_21() -> None:
    plan = mod.build_plan("priority20")
    slugs = {item["slug"] for item in plan["items"]}
    assert not (slugs & mod.WITHHELD)
    assert len(slugs) == 19
    assert len(plan["items"]) == 38
    assert {item["angle_id"] for item in plan["items"]} == {"all_fours_side3q", "standing_3q"}
    for item in plan["items"]:
        expected = (1216, 832) if item["angle_id"] == "all_fours_side3q" else (832, 1216)
        assert (item["width"], item["height"]) == expected


def test_build_plan_all78_excludes_under_21() -> None:
    plan = mod.build_plan("all78")
    slugs = {item["slug"] for item in plan["items"]}
    assert not (slugs & mod.WITHHELD)
    assert len(slugs) == 78
    assert len(plan["items"]) == 156


def test_priority_15_has_no_duplicates() -> None:
    assert len(mod.PRIORITY_15) == 15
    assert len(set(mod.PRIORITY_15)) == 15


def test_run_angle_uses_manifest_lane_and_expected_size(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan_file = tmp_path / "plan.json"
    plan_file.write_text('{"sentinel": true}\n', encoding="utf-8")
    out_file = tmp_path / "all_fours_side3q.json"
    out_file.write_text(
        json.dumps(
            {
                "schema": "rly.bust_angles.run.v1",
                "angle_id": "all_fours_side3q",
                "cohort": "priority20",
                "guard": {"router_holder": "idle"},
                "count": 1,
                "stills": [
                    {
                        "slug": "amelia",
                        "prompt_id": "ang-1",
                        "elapsed_s": 11.2,
                        "review_status": "approved",
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    calls: list[dict] = []

    def fake_render_still(**kwargs):
        calls.append(kwargs)
        return kernel.StillResult(
            kwargs["name"],
            tmp_path / "media" / "amelia_00001_.png",
            None,
            reused=True,
            elapsed_s=0.0,
            verified=True,
        )

    monkeypatch.setattr(mod, "ANGLES_DIR", tmp_path)
    monkeypatch.setattr(mod, "MEDIA_ROOT", tmp_path / "media")
    monkeypatch.setattr(
        kernel,
        "check_comfy_idle",
        lambda: (_ for _ in ()).throw(AssertionError("check_comfy_idle should not run on pure reuse")),
    )
    monkeypatch.setattr(kernel, "render_still", fake_render_still)

    res = mod.run_angle("all_fours_side3q", cohort="priority20", only_slug="amelia")
    assert len(calls) == 1
    assert calls[0]["expected_size"] == (1216, 832)
    assert calls[0]["recipe"]["width"] == 1216
    assert calls[0]["recipe"]["height"] == 832
    assert res["guard"] == {"router_holder": "idle"}
    assert res["stills"][0]["prompt_id"] == "ang-1"
    assert res["stills"][0]["elapsed_s"] == 11.2
    assert res["stills"][0]["review_status"] == "approved"
    assert json.loads(plan_file.read_text(encoding="utf-8")) == {"sentinel": True}


def test_run_angle_bails_early_when_no_items(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(mod, "ANGLES_DIR", tmp_path)
    monkeypatch.setattr(
        kernel,
        "render_still",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("render_still should not be called")),
    )
    res = mod.run_angle("standing_3q", only_slug="nonexistent-slug")
    assert res["count"] == 0
    assert res["stills"] == []
    assert not list(tmp_path.iterdir())


def test_run_angle_rejects_negative_limit() -> None:
    with pytest.raises(ValueError, match="limit must be >= 0"):
        mod.run_angle("standing_3q", limit=-1)
