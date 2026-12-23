"""CPU unit tests for scripts/rly_bust_side_series.py (no GPU, no Comfy)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_bust_render_kernel as kernel  # noqa: E402
import rly_bust_side_series as mod  # noqa: E402


def test_posture_specs_match_adr_0030_pitches() -> None:
    assert set(mod.POSTURE_SPECS) == {"stand_side", "lean_side", "all_fours_side"}
    assert mod.POSTURE_SPECS["stand_side"]["posture"] == "stand"
    assert mod.POSTURE_SPECS["stand_side"]["pitch_deg"] == 0.0
    assert (mod.POSTURE_SPECS["stand_side"]["width"], mod.POSTURE_SPECS["stand_side"]["height"]) == (832, 1216)
    assert mod.POSTURE_SPECS["lean_side"]["posture"] == "lean"
    assert mod.POSTURE_SPECS["lean_side"]["pitch_deg"] == 30.0
    assert (mod.POSTURE_SPECS["lean_side"]["width"], mod.POSTURE_SPECS["lean_side"]["height"]) == (1216, 832)
    assert "30 degrees" in mod.POSTURE_SPECS["lean_side"]["action"]
    assert "40 degrees" not in mod.POSTURE_SPECS["lean_side"]["action"]
    assert mod.POSTURE_SPECS["all_fours_side"]["posture"] == "all-fours"
    assert mod.POSTURE_SPECS["all_fours_side"]["pitch_deg"] == 90.0
    assert (mod.POSTURE_SPECS["all_fours_side"]["width"], mod.POSTURE_SPECS["all_fours_side"]["height"]) == (1216, 832)


def test_posture_specs_have_no_negation_phrases() -> None:
    for pid, spec in mod.POSTURE_SPECS.items():
        lowered = f"{spec['subject_pose']} {spec['action']}".lower()
        for banned in ("no back arch", "no arm", "not ", "never ", "without "):
            assert banned not in lowered, f"found negation {banned!r} in {pid}"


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
    for item in plan["items"]:
        assert item["target_pitch_deg"] == item["pitch_deg"]
        assert item["pitch_measured"] is None
        assert item["pitch_source"] == "declared_prompt_target_unmeasured"
        expected = (832, 1216) if item["posture_id"] == "stand_side" else (1216, 832)
        assert (item["width"], item["height"]) == expected


def test_build_plan_all78_excludes_under_21() -> None:
    plan = mod.build_plan("all78")
    slugs = {item["slug"] for item in plan["items"]}
    assert not (slugs & mod.WITHHELD)
    assert len(slugs) == 78
    assert len(plan["items"]) == 234


def test_run_posture_preserves_metadata_on_reuse_and_guards_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan_file = tmp_path / "plan.json"
    plan_file.write_text('{"sentinel": true}\n', encoding="utf-8")
    out_file = tmp_path / "lean_side.json"
    out_file.write_text(
        json.dumps(
            {
                "schema": "rly.bust_side_series.run.v1",
                "posture_id": "lean_side",
                "view": "side",
                "cohort": "priority19",
                "guard": {"router_holder": "idle"},
                "count": 1,
                "stills": [
                    {
                        "slug": "amelia",
                        "prompt_id": "ss-1",
                        "elapsed_s": 15.0,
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

    monkeypatch.setattr(mod, "OUT_DIR", tmp_path)
    monkeypatch.setattr(mod, "MEDIA_ROOT", tmp_path / "media")
    monkeypatch.setattr(
        kernel,
        "check_comfy_idle",
        lambda: (_ for _ in ()).throw(AssertionError("check_comfy_idle should not run on pure reuse")),
    )
    monkeypatch.setattr(kernel, "render_still", fake_render_still)

    res = mod.run_posture("lean_side", cohort="priority19", only_slug="amelia")
    assert len(calls) == 1
    assert calls[0]["expected_size"] == (1216, 832)
    assert calls[0]["recipe"]["width"] == 1216
    assert calls[0]["recipe"]["height"] == 832
    assert res["guard"] == {"router_holder": "idle"}
    assert res["stills"][0]["prompt_id"] == "ss-1"
    assert res["stills"][0]["elapsed_s"] == 15.0
    assert res["stills"][0]["review_status"] == "approved"
    assert json.loads(plan_file.read_text(encoding="utf-8")) == {"sentinel": True}


def test_run_posture_bails_early_when_no_items(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(mod, "OUT_DIR", tmp_path)
    monkeypatch.setattr(
        kernel,
        "render_still",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("render_still should not be called")),
    )
    res = mod.run_posture("stand_side", only_slug="nonexistent-slug")
    assert res["count"] == 0
    assert res["stills"] == []
    assert not list(tmp_path.iterdir())


def test_main_render_forwards_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: list[dict] = []

    def fake_render_still(**kwargs):
        captured.append(kwargs)
        return kernel.StillResult(
            kwargs["name"],
            tmp_path / "media" / "amelia_00001_.png",
            "p-override",
            reused=False,
            elapsed_s=1.2,
            verified=True,
        )

    monkeypatch.setattr(mod, "OUT_DIR", tmp_path)
    monkeypatch.setattr(mod, "MEDIA_ROOT", tmp_path / "media")
    monkeypatch.setattr(kernel, "render_still", fake_render_still)

    rc = mod.main(
        [
            "render",
            "--posture",
            "all_fours_side",
            "--slug",
            "amelia",
            "--lora-strength",
            "0.75",
            "--width",
            "1024",
            "--height",
            "768",
        ]
    )
    assert rc == 0
    assert len(captured) == 1
    assert captured[0]["expected_size"] == (1024, 768)
    assert captured[0]["recipe"]["width"] == 1024
    assert captured[0]["recipe"]["height"] == 768
    assert captured[0]["recipe"]["lora_strength"] == 0.75
    assert captured[0]["reuse_stem"] == "amelia_lora0p75"
    assert captured[0]["filename_prefix"] == "rly_bust_side_series/all_fours_side/amelia_lora0p75"
    assert not (tmp_path / "plan.json").exists()
    manifest = json.loads((tmp_path / "all_fours_side.json").read_text(encoding="utf-8"))
    assert manifest["stills"][0]["prompt_id"] == "p-override"
    assert manifest["stills"][0]["width"] == 1024
    assert manifest["stills"][0]["height"] == 768
    assert manifest["stills"][0]["lora_strength"] == 0.75


def _png(path: Path, size: tuple[int, int]) -> Path:
    from PIL import Image

    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color="green").save(path, format="PNG")
    return path


def test_lora_strength_override_does_not_reuse_or_mislabel_default_png(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media_dir = tmp_path / "media" / "lean_side"
    default_png = _png(media_dir / "amelia_00001_.png", (1216, 832))
    out_file = tmp_path / "lean_side.json"
    out_file.write_text(
        json.dumps(
            {
                "schema": "rly.bust_side_series.run.v1",
                "posture_id": "lean_side",
                "view": "side",
                "cohort": "priority19",
                "guard": {"router_holder": "idle"},
                "count": 1,
                "stills": [
                    {
                        "slug": "amelia",
                        "prompt_id": "ss-1",
                        "elapsed_s": 15.0,
                        "review_status": "approved",
                        "still_path": str(default_png),
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(mod, "OUT_DIR", tmp_path)
    monkeypatch.setattr(mod, "MEDIA_ROOT", tmp_path / "media")
    monkeypatch.setattr(
        kernel,
        "check_comfy_idle",
        lambda: (_ for _ in ()).throw(RuntimeError("fresh render required")),
    )

    with pytest.raises(RuntimeError, match="fresh render required"):
        mod.run_posture("lean_side", only_slug="amelia", lora_strength=0.75)

    reused = kernel._merge_reused_row(
        {
            "slug": "amelia",
            "still_path": str(default_png),
            "lora_strength": 0.75,
            "reused": True,
        },
        {
            "slug": "amelia",
            "prompt_id": "ss-1",
            "elapsed_s": 15.0,
            "review_status": "approved",
            "still_path": str(default_png),
        },
    )
    assert "lora_strength" not in reused
    assert reused["prompt_id"] == "ss-1"
    disk = json.loads(out_file.read_text(encoding="utf-8"))
    assert disk["stills"][0]["prompt_id"] == "ss-1"
    assert "lora_strength" not in disk["stills"][0]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"lora_strength": True, "width": None, "height": None},
        {"lora_strength": float("nan"), "width": None, "height": None},
        {"lora_strength": float("inf"), "width": None, "height": None},
        {"lora_strength": -0.1, "width": None, "height": None},
        {"lora_strength": 2.1, "width": None, "height": None},
        {"lora_strength": None, "width": 0, "height": None},
        {"lora_strength": None, "width": 7, "height": None},
        {"lora_strength": None, "width": None, "height": -8},
        {"lora_strength": None, "width": 1024, "height": 1},
    ],
)
def test_validate_overrides_rejects_invalid(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        mod._validate_overrides(**kwargs)


def test_run_posture_rejects_negative_limit() -> None:
    with pytest.raises(ValueError, match="limit must be >= 0"):
        mod.run_posture("stand_side", limit=-1)


def test_main_plan_and_show_status(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(mod, "OUT_DIR", tmp_path)
    assert mod.main(["plan"]) == 0
    written = json.loads((tmp_path / "plan.json").read_text(encoding="utf-8"))
    assert written["total_stills"] == 57
    mod.show_status()
    out = capsys.readouterr().out
    assert "stand_side" in out
    assert "0/19" in out
