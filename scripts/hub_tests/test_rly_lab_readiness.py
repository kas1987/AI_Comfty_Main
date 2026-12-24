"""Unit tests for scripts/rly_lab_readiness.py (ADR 0049, Wave 1A)."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageFilter

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
LIVE_MANIFEST = REPO_ROOT / "docs" / "rly" / "lab_krea2_author_ab" / "lab_manifest.json"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_lab_readiness as rlr  # noqa: E402


@pytest.fixture(autouse=True)
def _clear_veil_root(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VEIL_RLY_ROOT", raising=False)


def _live_manifest() -> dict:
    return json.loads(LIVE_MANIFEST.read_text(encoding="utf-8"))


def _write_manifest(tmp_path: Path, payload, name: str = "manifest.json") -> Path:
    path = tmp_path / name
    if isinstance(payload, str):
        path.write_text(payload, encoding="utf-8")
    else:
        path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _save_png(path: Path, array: np.ndarray) -> Path:
    Image.fromarray(array.astype(np.uint8)).save(path, format="PNG")
    return path


# ---------------------------------------------------------------------------
# validate_lab_manifest
# ---------------------------------------------------------------------------


def test_live_manifest_passes():
    report = rlr.validate_lab_manifest(LIVE_MANIFEST)
    assert report["ok"] is True, report["errors"]
    assert report["errors"] == []
    assert report["anchor_slugs"] == ["phoenix", "aspen", "amara", "christine"]
    json.dumps(report, allow_nan=False)


def test_flipped_fence_fails(tmp_path):
    payload = _live_manifest()
    payload["fences"]["gpu_auto_run"] = True
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("gpu_auto_run" in e for e in report["errors"])


def test_int_fence_is_not_strict_bool(tmp_path):
    payload = _live_manifest()
    payload["fences"]["gpu_auto_run"] = 1
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("gpu_auto_run" in e for e in report["errors"])


@pytest.mark.parametrize("slug", ["eliza_ibarra", "georgia_metart", "ines_cudna"])
def test_excluded_slugs_fail(tmp_path, slug):
    payload = _live_manifest()
    payload["controls"]["anchor_slugs"] = [slug]
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("excluded slug" in e for e in report["errors"])


def test_archived_under21_slug_fails(tmp_path):
    repo = tmp_path / "repo"
    roster = repo / "docs" / "rly" / "archive" / "under_21" / "roster.json"
    roster.parent.mkdir(parents=True)
    roster.write_text(json.dumps({"slugs": ["testperson"]}), encoding="utf-8")
    payload = _live_manifest()
    payload["controls"]["anchor_slugs"] = ["testperson"]
    report = rlr.validate_lab_manifest(
        _write_manifest(tmp_path, payload), repo_root=repo
    )
    assert report["ok"] is False
    assert any("archived under-21" in e for e in report["errors"])


def test_bad_sha256_fails(tmp_path):
    payload = _live_manifest()
    payload["challenger_weights_adr_0048"][0]["sha256"] = "XYZ123"
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("sha256" in e for e in report["errors"])


def test_uppercase_sha256_fails(tmp_path):
    payload = _live_manifest()
    payload["challenger_weights_adr_0048"][0]["sha256"] = "A" * 64
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("sha256" in e for e in report["errors"])


@pytest.mark.parametrize(
    "dest",
    ["../escape.safetensors", "Models/../escape.safetensors", "Models\\win.safetensors", "C:/abs/x.safetensors", "/abs/x.safetensors"],
)
def test_bad_dest_rel_fails(tmp_path, dest):
    payload = _live_manifest()
    payload["challenger_weights_adr_0048"][0]["dest_rel"] = dest
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("dest_rel" in e for e in report["errors"])


def test_nonfinite_manifest_fails(tmp_path):
    path = _write_manifest(tmp_path, '{"schema": "rly.lab_krea2_author_ab.v1", "x": NaN}')
    report = rlr.validate_lab_manifest(path)
    assert report["ok"] is False


def test_oversized_manifest_fails(tmp_path):
    payload = _live_manifest()
    payload["pad"] = "x" * (5 * 1024 * 1024)
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False


def test_bad_resolution_and_sampler_fail(tmp_path):
    payload = _live_manifest()
    payload["resolution_arms_adr_0046"][0]["width"] = 833
    payload["sampler_arms_adr_0047"][0]["stages"][0]["denoise"] = 1.5
    payload["sampler_arms_adr_0047"][0]["stages"][0]["steps"] = 0
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("divisible by 8" in e for e in report["errors"])
    assert any("denoise" in e for e in report["errors"])
    assert any("steps" in e for e in report["errors"])


def test_missing_and_wrong_schema_fail(tmp_path):
    payload = _live_manifest()
    payload["schema"] = "wrong"
    del payload["controls"]
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("schema" in e for e in report["errors"])
    assert any("controls" in e for e in report["errors"])


# ---------------------------------------------------------------------------
# measure_image_metrics_1024
# ---------------------------------------------------------------------------


def test_sharp_beats_blurry_lap(tmp_path):
    rng = np.random.default_rng(7)
    sharp = rng.integers(0, 256, size=(128, 128, 3))
    sharp_path = _save_png(tmp_path / "sharp.png", sharp)
    blurry_img = Image.fromarray(sharp.astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
    blurry_path = tmp_path / "blurry.png"
    blurry_img.save(blurry_path, format="PNG")
    sharp_m = rlr.measure_image_metrics_1024(sharp_path)
    blurry_m = rlr.measure_image_metrics_1024(blurry_path)
    assert sharp_m["lap1024"] > blurry_m["lap1024"]
    assert (sharp_m["norm_width"], sharp_m["norm_height"]) == (1024, 1024)
    assert (sharp_m["orig_width"], sharp_m["orig_height"]) == (128, 128)
    json.dumps(sharp_m, allow_nan=False)


def test_spec_clip_white_patch(tmp_path):
    white = np.full((64, 64, 3), 255, dtype=np.uint8)
    metrics = rlr.measure_image_metrics_1024(_save_png(tmp_path / "white.png", white))
    assert metrics["spec_clip_pct"] == pytest.approx(100.0)
    assert metrics["spec_threshold"] == 250


def test_noise_proxy_noisy_beats_flat(tmp_path):
    rng = np.random.default_rng(3)
    noisy = rng.integers(0, 256, size=(64, 64, 3))
    flat = np.full((64, 64, 3), 128, dtype=np.uint8)
    noisy_m = rlr.measure_image_metrics_1024(_save_png(tmp_path / "noisy.png", noisy))
    flat_m = rlr.measure_image_metrics_1024(_save_png(tmp_path / "flat.png", flat))
    assert noisy_m["noise_proxy"] > flat_m["noise_proxy"]
    assert flat_m["noise_proxy"] == pytest.approx(0.0)


def test_ftyp_video_rejected(tmp_path):
    path = tmp_path / "fake.png"
    header = struct.pack(">I4s4sI", 20, b"ftyp", b"isom", 512) + b"\x00" * 16
    path.write_bytes(header)
    with pytest.raises(ValueError, match="ftyp"):
        rlr.measure_image_metrics_1024(path)


def test_missing_image_rejected(tmp_path):
    with pytest.raises(ValueError, match="not found"):
        rlr.measure_image_metrics_1024(tmp_path / "nope.png")


def test_byte_cap_rejected(tmp_path, monkeypatch):
    path = _save_png(tmp_path / "small.png", np.full((16, 16, 3), 90, dtype=np.uint8))
    monkeypatch.setattr(rlr, "MAX_IMAGE_FILE_BYTES", 10)
    with pytest.raises(ValueError, match="MAX_IMAGE_FILE_BYTES"):
        rlr.measure_image_metrics_1024(path)


def test_pixel_cap_rejected(tmp_path, monkeypatch):
    path = _save_png(tmp_path / "small.png", np.full((16, 16, 3), 90, dtype=np.uint8))
    monkeypatch.setattr(rlr, "MAX_IMAGE_PIXELS_LIMIT", 10)
    with pytest.raises(ValueError, match="MAX_IMAGE_PIXELS_LIMIT"):
        rlr.measure_image_metrics_1024(path)


# ---------------------------------------------------------------------------
# check_prompt_arm_text
# ---------------------------------------------------------------------------

TRAINED = ("phoenix woman", "soft curls", "studio portrait")
CLEAN = (
    "phoenix woman with soft curls in a studio portrait, generous headroom "
    "above her, soft window light, wardrobe accent #A1B2C3"
)


def test_clean_prompt_passes():
    result = rlr.check_prompt_arm_text(CLEAN, trained_words=TRAINED)
    assert result["ok"] is True, result
    assert result["has_headroom"] is True
    assert result["has_hex_color"] is True
    assert result["missing_trained_words"] == []
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(
    "text,flag",
    [
        ("phoenix woman soft curls studio portrait headroom, a hadow falls", "hadow_typo"),
        ("phoenix woman soft curls studio portrait headroom,  double space", "double_space"),
        ("phoenix woman soft curls studio portrait headroom, shot by ZidiusArt", "zidius_art"),
        ("Workflow attached.", "workflow_placeholder"),
    ],
)
def test_prompt_artifacts_fail(text, flag):
    result = rlr.check_prompt_arm_text(text, trained_words=())
    assert result["ok"] is False
    assert flag in result["artifact_flags"]


def test_missing_secondary_trained_word_fails():
    text = "phoenix woman in a studio portrait with headroom and soft light"
    result = rlr.check_prompt_arm_text(text, trained_words=TRAINED)
    assert result["ok"] is False
    assert result["missing_trained_words"] == ["soft curls"]


def test_missing_headroom_fails():
    text = "phoenix woman with soft curls in a studio portrait, soft light"
    result = rlr.check_prompt_arm_text(text, trained_words=TRAINED)
    assert result["ok"] is False
    assert result["has_headroom"] is False
    assert "missing_headroom" in result["issues"]
    relaxed = rlr.check_prompt_arm_text(text, trained_words=TRAINED, require_headroom=False)
    assert relaxed["ok"] is True


@pytest.mark.parametrize(
    "token",
    ["wet", "wet-slick", "wet look", "glistening", "oiled", "slick", "WET", "Glistening"],
)
def test_moisture_tokens_fail_by_default(token):
    text = f"{CLEAN}, {token} skin"
    result = rlr.check_prompt_arm_text(text, trained_words=TRAINED)
    assert result["ok"] is False, result
    assert any(issue.startswith("forbid:") for issue in result["issues"]), result


def test_between_does_not_match_wet():
    text = f"{CLEAN}, standing between two chairs"
    result = rlr.check_prompt_arm_text(text, trained_words=TRAINED)
    assert result["ok"] is True, result
    assert not any("wet" in issue for issue in result["issues"])


def test_wet_look_declared_allows_moisture_tokens():
    text = f"{CLEAN}, wet look glistening skin"
    blocked = rlr.check_prompt_arm_text(text, trained_words=TRAINED)
    assert blocked["ok"] is False
    allowed = rlr.check_prompt_arm_text(
        text, trained_words=TRAINED, scene_class="wet_look_declared"
    )
    assert allowed["ok"] is True, allowed
    explicit = rlr.check_prompt_arm_text(
        f"{CLEAN}, wet hair", trained_words=TRAINED, allow_tokens=["wet"]
    )
    assert explicit["ok"] is True, explicit


@pytest.mark.parametrize("token", ["windblown", "flyaway", "Windblown"])
def test_hair_motion_tokens_fail_by_default(token):
    text = f"{CLEAN}, {token} strands"
    result = rlr.check_prompt_arm_text(text, trained_words=TRAINED)
    assert result["ok"] is False, result
    assert f"forbid:{token.lower()}" in result["issues"]


def test_hair_motion_declared_allows_windblown():
    text = f"{CLEAN}, windblown flyaway strands"
    blocked = rlr.check_prompt_arm_text(text, trained_words=TRAINED)
    assert blocked["ok"] is False
    allowed = rlr.check_prompt_arm_text(
        text, trained_words=TRAINED, scene_class="hair_motion_declared"
    )
    assert allowed["ok"] is True, allowed


@pytest.mark.parametrize(
    "scene_class",
    [
        None,
        "editorial_clothed_studio",
        "editorial_clothed_white_wall",
        "glam_chrome_neon",
        "hang_sheet_bare",
        "side_profile",
        "krea2_bust_lab",
        "krea2_author_lab",
    ],
)
def test_teardrop_forbidden_on_krea2_bust_lab(scene_class):
    text = f"{CLEAN}, natural teardrop drape"
    kwargs = {"trained_words": TRAINED}
    if scene_class is not None:
        kwargs["scene_class"] = scene_class
    result = rlr.check_prompt_arm_text(text, **kwargs)
    assert result["ok"] is False, result
    assert "forbid:teardrop" in result["issues"]


def test_teardrop_allowed_when_explicit_token():
    text = f"{CLEAN}, natural teardrop drape"
    result = rlr.check_prompt_arm_text(
        text, trained_words=TRAINED, allow_tokens=["teardrop"]
    )
    assert result["ok"] is True, result


def test_hadow_still_fails_with_contamination_lints():
    text = "phoenix woman soft curls studio portrait headroom, a hadow falls"
    result = rlr.check_prompt_arm_text(text, trained_words=())
    assert result["ok"] is False
    assert "hadow_typo" in result["artifact_flags"]


@pytest.mark.parametrize(
    "token,canonical",
    [
        ("wind-blown", "windblown"),
        ("wind_blown", "windblown"),
        ("wind blown", "windblown"),
        ("fly-away", "flyaway"),
        ("fly_away", "flyaway"),
        ("tear-drop", "teardrop"),
        ("tear_drop", "teardrop"),
        ("slicked", "slick"),
        ("slicking", "slick"),
        ("slicks", "slick"),
        ("glisten", "glistening"),
        ("glistens", "glistening"),
        ("glistened", "glistening"),
        ("wet_look", "wet look"),
        ("wet-look", "wet look"),
        ("wet_slick", "wet-slick"),
        ("wet slick", "wet-slick"),
    ],
)
def test_forbid_separator_and_inflection_variants(token, canonical):
    text = f"{CLEAN}, {token} skin"
    result = rlr.check_prompt_arm_text(text, trained_words=TRAINED)
    assert result["ok"] is False, result
    assert f"forbid:{canonical}" in result["issues"], result


@pytest.mark.parametrize(
    "token",
    [
        "we\u200bt",
        "we\ufefft",
        "ｗｅｔ",
        "w\u0435t",  # Cyrillic e
    ],
)
def test_forbid_unicode_lookalikes_match_wet(token):
    text = f"{CLEAN}, {token} skin"
    result = rlr.check_prompt_arm_text(text, trained_words=TRAINED)
    assert result["ok"] is False, result
    assert "forbid:wet" in result["issues"], result


@pytest.mark.parametrize("token", ["between", "sweet", "slicker"])
def test_forbid_false_friends_still_pass(token):
    text = f"{CLEAN}, standing {token} two chairs"
    result = rlr.check_prompt_arm_text(text, trained_words=TRAINED)
    assert result["ok"] is True, result
    assert not any(issue.startswith("forbid:") for issue in result["issues"]), result


def test_teardrop_forbidden_on_undeclared_scene_class():
    text = f"{CLEAN}, natural teardrop drape"
    result = rlr.check_prompt_arm_text(
        text, trained_words=TRAINED, scene_class="studio_dry"
    )
    assert result["ok"] is False, result
    assert "forbid:teardrop" in result["issues"]


@pytest.mark.parametrize("scene_class", ["non_krea2_legacy", "allow_teardrop"])
def test_teardrop_allowed_on_explicit_escape_scene(scene_class):
    text = f"{CLEAN}, natural teardrop drape"
    result = rlr.check_prompt_arm_text(
        text, trained_words=TRAINED, scene_class=scene_class
    )
    assert result["ok"] is True, result


def test_forbid_scan_copy_does_not_mutate_prompt_features():
    text = f"{CLEAN}, we\u200bt skin"
    result = rlr.check_prompt_arm_text(text, trained_words=TRAINED)
    assert result["ok"] is False
    assert result["word_count"] >= 1
    assert "forbid:wet" in result["issues"]


# ---------------------------------------------------------------------------
# Import guard + CLI
# ---------------------------------------------------------------------------


def test_top_level_import_is_lazy():
    code = (
        "import sys; sys.path.insert(0, r'" + str(SCRIPTS_DIR) + "');"
        "import rly_lab_readiness;"
        "bad=[m for m in ('numpy','cv2','torch','PIL') if m in sys.modules];"
        "print(bad); sys.exit(1 if bad else 0)"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.strip() == "[]"


def test_cli_validate_manifest_exit_codes(capsys):
    assert rlr.main(["validate-manifest", "--manifest", str(LIVE_MANIFEST)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True


def test_cli_invalid_manifest_exit_2(tmp_path, capsys):
    payload = copy.deepcopy(_live_manifest())
    payload["fences"]["gpu_auto_run"] = True
    path = _write_manifest(tmp_path, payload)
    assert rlr.main(["validate-manifest", "--manifest", str(path)]) == 2
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False


def test_cli_check_prompt_exit_codes(capsys):
    ok_args = ["check-prompt", "--text", CLEAN]
    for word in TRAINED:
        ok_args += ["--trained-word", word]
    assert rlr.main(ok_args) == 0
    json.loads(capsys.readouterr().out)
    assert rlr.main(["check-prompt", "--text", "Workflow attached."]) == 2
    json.loads(capsys.readouterr().out)
    wet = ["check-prompt", "--text", f"{CLEAN}, wet skin"]
    for word in TRAINED:
        wet += ["--trained-word", word]
    assert rlr.main(wet) == 2
    wet_ok = json.loads(capsys.readouterr().out)
    assert wet_ok["ok"] is False
    assert rlr.main(wet + ["--scene-class", "wet_look_declared"]) == 0
    json.loads(capsys.readouterr().out)
    assert rlr.main(wet + ["--allow-token", "wet"]) == 0
    json.loads(capsys.readouterr().out)


def test_cli_measure_exit_codes(tmp_path, capsys):
    path = _save_png(tmp_path / "x.png", np.full((32, 32, 3), 200, dtype=np.uint8))
    assert rlr.main(["measure", "--image", str(path)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True
    assert rlr.main(["measure", "--image", str(tmp_path / "missing.png")]) == 2
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False


# ---------------------------------------------------------------------------
# Stage 6 regression tests (findings 1-9)
# ---------------------------------------------------------------------------


def _repo_with_roster(tmp_path: Path, roster_text: str) -> Path:
    repo = tmp_path / "repo"
    roster = repo / "docs" / "rly" / "archive" / "under_21" / "roster.json"
    roster.parent.mkdir(parents=True, exist_ok=True)
    roster.write_text(roster_text, encoding="utf-8")
    return repo


def _validate_with_roster(tmp_path: Path, roster_text: str):
    repo = _repo_with_roster(tmp_path, roster_text)
    payload = _live_manifest()
    payload["controls"]["anchor_slugs"] = ["phoenix"]
    return rlr.validate_lab_manifest(_write_manifest(tmp_path, payload), repo_root=repo)


# Finding 1
@pytest.mark.parametrize(
    "roster_text",
    [
        "{not json",
        json.dumps(["phoenix"]),
        json.dumps({"foo": ["phoenix"]}),
        json.dumps({"slugs": "phoenix"}),
        json.dumps({"slugs": [123]}),
        json.dumps({"slugs": [None]}),
        json.dumps({"slugs": [{"foo": 1}]}),
        json.dumps({"slugs": [""]}),
        json.dumps({"slugs": [[]]}),
    ],
)
def test_s6_archived_roster_invalid_is_error_not_warning(tmp_path, roster_text):
    report = _validate_with_roster(tmp_path, roster_text)
    assert report["ok"] is False
    assert any("archive" in e for e in report["errors"]), report
    assert not any("archive" in w for w in report["warnings"]), report
    repo = tmp_path / "repo"
    assert rlr._archived_slugs(repo) is None


def test_s6_archived_roster_valid_schemas_pass(tmp_path):
    for text in (
        json.dumps({"slugs": ["someone"]}),
        json.dumps({"archived_slugs": [{"slug": "someone"}]}),
        json.dumps({"roster": [{"name": "someone"}]}),
        json.dumps({"characters": [{"id": "someone"}]}),
    ):
        report = _validate_with_roster(tmp_path, text)
        assert report["ok"] is True, report


def test_s6_archived_roster_missing_is_warning_not_error(tmp_path):
    repo = tmp_path / "empty_repo"
    repo.mkdir()
    payload = _live_manifest()
    payload["controls"]["anchor_slugs"] = ["phoenix"]
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload), repo_root=repo)
    assert report["ok"] is True, report
    assert any("not found" in w for w in report["warnings"])


def test_s6_archived_roster_duplicate_json_keys_fail_closed(tmp_path):
    # Last-key-wins would parse this as {"slugs": []} and skip the archive check.
    roster_text = '{"slugs":["winnie"],"slugs":[]}'
    report = _validate_with_roster(tmp_path, roster_text)
    assert report["ok"] is False
    assert any("archive" in e for e in report["errors"]), report
    assert not any("archive" in w for w in report["warnings"]), report
    assert rlr._archived_slugs(tmp_path / "repo") is None


# Finding 2
@pytest.mark.parametrize("text", ["shot by ZidiusArt headroom", "shot by Zidius Art headroom", "shot by zidius-art headroom", "shot by ZIDIUS_ART headroom", "zidius art headroom"])
def test_s6_zidius_separator_variants_flagged(text):
    result = rlr.check_prompt_arm_text(text, trained_words=())
    assert "zidius_art" in result["artifact_flags"], result
    assert result["ok"] is False


# Finding 3
def test_s6_challenger_missing_or_empty_name_fails(tmp_path):
    for bad in (None, "", "   ", 123):
        payload = _live_manifest()
        if bad is None:
            del payload["challenger_weights_adr_0048"][0]["name"]
        else:
            payload["challenger_weights_adr_0048"][0]["name"] = bad
        report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
        assert report["ok"] is False
        assert any("name must be a non-empty string" in e for e in report["errors"]), report


def test_s6_challenger_duplicate_name_fails(tmp_path):
    payload = _live_manifest()
    payload["challenger_weights_adr_0048"][1]["name"] = payload["challenger_weights_adr_0048"][0]["name"]
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("duplicate challenger name" in e for e in report["errors"])


def test_s6_challenger_duplicate_dest_rel_fails(tmp_path):
    payload = _live_manifest()
    payload["challenger_weights_adr_0048"][1]["dest_rel"] = payload["challenger_weights_adr_0048"][0]["dest_rel"]
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("duplicate challenger dest_rel" in e for e in report["errors"])


# Finding 4
@pytest.mark.parametrize("kwargs", [{"max_edge": True}, {"max_edge": 1024.0}, {"max_edge": 0}, {"max_edge": -1}, {"max_edge": 4097}, {"max_edge": "1024"}, {"spec_threshold": True}, {"spec_threshold": 250.0}, {"spec_threshold": -1}, {"spec_threshold": 256}, {"spec_threshold": "250"}])
def test_s6_measure_arg_validation(tmp_path, kwargs):
    path = _save_png(tmp_path / "x.png", np.full((16, 16, 3), 90, dtype=np.uint8))
    with pytest.raises(ValueError):
        rlr.measure_image_metrics_1024(path, **kwargs)


def test_s6_measure_boundary_args_pass(tmp_path):
    path = _save_png(tmp_path / "x.png", np.full((16, 16, 3), 90, dtype=np.uint8))
    assert rlr.measure_image_metrics_1024(path, max_edge=1, spec_threshold=0)["max_edge"] == 1
    assert rlr.measure_image_metrics_1024(path, max_edge=4096, spec_threshold=255)["spec_threshold"] == 255


# Finding 5
def test_s6_unknown_fence_key_fails(tmp_path):
    payload = _live_manifest()
    payload["fences"]["surprise_key"] = False
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("unexpected" in e and "surprise_key" in e for e in report["errors"]), report


def test_s6_missing_fence_key_fails(tmp_path):
    payload = _live_manifest()
    del payload["fences"]["gpu_auto_run"]
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("fences" in e for e in report["errors"])


# Finding 6
def test_s6_duplicate_anchor_slug_fails(tmp_path):
    payload = _live_manifest()
    payload["controls"]["anchor_slugs"] = ["phoenix", "aspen", "phoenix"]
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("duplicate slug" in e for e in report["errors"])


# Finding 7
@pytest.mark.parametrize("dest", ["a\x00b.png", "a//b.png", "./ok.png", "a/./b.png", "a/b.png/"])
def test_s6_dest_rel_nul_empty_dot_segments_fail(tmp_path, dest):
    payload = _live_manifest()
    payload["challenger_weights_adr_0048"][0]["dest_rel"] = dest
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert report["ok"] is False
    assert any("dest_rel" in e for e in report["errors"]), report


# Finding 8
@pytest.mark.parametrize("brand", [b"isom", b"ISOM", b"mp42", b"MP42", b"M4V ", b"m4v ", b"qt  ", b"QT  "])
def test_s6_ftyp_case_insensitive_rejected(tmp_path, brand):
    path = tmp_path / "fake.png"
    path.write_bytes(struct.pack(">I4s4sI", 20, b"ftyp", brand, 512) + b"\x00" * 16)
    with pytest.raises(ValueError, match="ftyp"):
        rlr.measure_image_metrics_1024(path)


# Finding 9
@pytest.mark.parametrize("bad", ["blonde", b"blonde"])
def test_s6_trained_words_bare_str_bytes_rejected(bad):
    with pytest.raises(TypeError):
        rlr.check_prompt_arm_text("blonde with headroom", trained_words=bad)


@pytest.mark.parametrize(
    "word,text,should_match",
    [
        ("#tag", "a #tag portrait with headroom", True),
        ("#tag", "a #tags portrait with headroom", False),
        ("c++", "c++ portrait with headroom", True),
        ("c++ (v2)", "c++ (v2) portrait with headroom", True),
        ("c++", "c++x portrait with headroom", False),
        ("blonde", "blonde hair with headroom", True),
        ("blonde", "blondes with headroom", False),
        ("blonde", "unblonde with headroom", False),
    ],
)
def test_s6_trained_word_lookarounds(word, text, should_match):
    result = rlr.check_prompt_arm_text(text, trained_words=[word], require_headroom=False, forbid_artifacts=False)
    if should_match:
        assert result["missing_trained_words"] == [], result
    else:
        assert result["missing_trained_words"] == [word], result


# ---------------------------------------------------------------------------
# export-eval (rly.lab_eval.v1)
# ---------------------------------------------------------------------------

# Same literal as section 1.1 of the bridge spec; the consumer embeds it too.
GOLDEN_ROW = json.loads(
    r'{"schema":"rly.lab_eval.v1","slug":"phoenix",'
    r'"still_path":"D:\\.121_Studio_Media\\lab\\phoenix_00001_.png",'
    r'"sha256":"0000000000000000000000000000000000000000000000000000000000000000",'
    r'"lap1024":131.4,"spec_clip_pct":0.31,"noise_proxy":5.2,"max_edge":1024,"spec_threshold":250,'
    r'"cos_auth":0.58,"cos_auth_max":0.66,"cos_base":0.41,"mae_base":22.7}'
)
_DROP = object()


class _Lab:
    """Synthetic stills, manifest and identity reports under one tmp dir."""

    def __init__(self, root: Path):
        self.root = root
        self.output = root / "out" / "lab_eval.jsonl"

    def still(self, slug: str, name: str | None = None, seed: int = 1) -> dict:
        rng = np.random.default_rng(seed)
        path = _save_png(self.root / (name or f"{slug}_00001_.png"), rng.integers(0, 256, size=(24, 32, 3)))
        return {"slug": slug, "still_path": str(path), "seed": seed}

    def manifest(self, stills) -> Path:
        return _write_manifest(self.root, {"stills": stills}, "stills.json")

    def report(self, stills, name: str = "report.json", character_key=None, **overrides) -> Path:
        rows = []
        for still in stills:
            row = {
                "id": "x",
                "path": still["still_path"],
                "cos_auth": 0.58,
                "cos_auth_max": 0.66,
                "cos_base": 0.41,
                "mae_base": 22.7,
                **overrides,
            }
            rows.append({k: v for k, v in row.items() if v is not _DROP})
        payload = {"schema": "rly.identity_eval.v1", "character_key": character_key, "rows": rows}
        return _write_manifest(self.root, payload, name)

    def run(self, manifest: Path, *reports: Path) -> int:
        argv = ["export-eval", "--stills-manifest", str(manifest), "--output", str(self.output)]
        for report in reports:
            argv += ["--identity-report", str(report)]
        return rlr.main(argv)

    def rows(self) -> list[dict]:
        return [json.loads(line) for line in self.output.read_text(encoding="utf-8").splitlines()]

    def leftovers(self) -> list[Path]:
        return list(self.output.parent.iterdir()) if self.output.parent.is_dir() else []


@pytest.fixture
def lab(tmp_path):
    return _Lab(tmp_path)


def _assert_refused(lab, capsys, code: int, needle: str) -> None:
    out = json.loads(capsys.readouterr().out)
    assert code == 2
    assert out["ok"] is False
    assert needle in out["errors"][0], out
    assert lab.leftovers() == []


def test_export_eval_golden_row_keys(lab, capsys):
    stills = [lab.still("phoenix"), lab.still("aspen", seed=2)]
    reports = [
        lab.report(stills[:1], "phoenix.json", character_key="phoenix"),
        lab.report(stills[1:], "aspen.json", character_key="aspen", cos_auth=0.3),
    ]
    assert lab.run(lab.manifest(stills), *reports) == 0
    summary = json.loads(capsys.readouterr().out)
    assert (summary["ok"], summary["rows"], summary["identity_unscored"]) == (True, 2, 0)

    rows = lab.rows()
    assert [r["slug"] for r in rows] == ["phoenix", "aspen"]
    assert [r["cos_auth"] for r in rows] == [0.58, 0.3]
    for row, still in zip(rows, stills):
        assert list(row) == list(GOLDEN_ROW)
        path = Path(still["still_path"])
        measured = rlr.measure_image_metrics_1024(path)
        assert row["still_path"] == still["still_path"]
        assert row["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        for key in ("lap1024", "spec_clip_pct", "noise_proxy", "max_edge", "spec_threshold"):
            assert row[key] == measured[key]
        assert (row["cos_auth_max"], row["cos_base"], row["mae_base"]) == (0.66, 0.41, 22.7)


def test_export_eval_never_emits_mae_auth(lab):
    stills = [lab.still("phoenix")]
    assert lab.run(lab.manifest(stills), lab.report(stills, mae_auth=1.0)) == 0
    assert "mae_auth" not in lab.output.read_text(encoding="utf-8")


def test_export_eval_without_identity_report_is_all_null(lab, capsys):
    assert lab.run(lab.manifest([lab.still("phoenix")])) == 0
    assert json.loads(capsys.readouterr().out)["identity_unscored"] == 1
    row = lab.rows()[0]
    assert list(row) == list(GOLDEN_ROW)
    assert [row[k] for k in rlr.IDENTITY_FIELD_RANGES] == [None] * 4


def test_export_eval_null_cos_auth_is_preserved(lab):
    stills = [lab.still("phoenix"), lab.still("phoenix", "zero.png", seed=2)]
    reports = [
        lab.report(stills[:1], "a.json", cos_auth=None, cos_auth_max=None, cos_base=_DROP, mae_base=_DROP),
        lab.report(stills[1:], "b.json", cos_auth=0.0),
    ]
    assert lab.run(lab.manifest(stills), *reports) == 0
    assert '"cos_auth":null' in lab.output.read_text(encoding="utf-8").splitlines()[0]
    null_row, zero_row = lab.rows()
    assert [null_row[k] for k in rlr.IDENTITY_FIELD_RANGES] == [None] * 4
    assert zero_row["cos_auth"] == 0.0 and zero_row["cos_auth"] is not None


def test_export_eval_missing_identity_row_exits_2(lab, capsys):
    stills = [lab.still("phoenix"), lab.still("phoenix", "b.png", seed=2)]
    code = lab.run(lab.manifest(stills), lab.report(stills[:1]))
    _assert_refused(lab, capsys, code, "missing from every identity report")


def test_export_eval_duplicate_identity_path_exits_2(lab, capsys):
    still = lab.still("phoenix")
    alias = {**still, "still_path": still["still_path"].replace("\\", "/").upper()}
    code = lab.run(lab.manifest([still]), lab.report([still], "a.json"), lab.report([alias], "b.json"))
    _assert_refused(lab, capsys, code, "duplicate")


def test_export_eval_duplicate_still_path_exits_2(lab, capsys):
    still = lab.still("phoenix")
    code = lab.run(lab.manifest([still, {**still, "slug": "aspen"}]))
    _assert_refused(lab, capsys, code, "duplicate")


def test_export_eval_character_key_mismatch_exits_2(lab, capsys):
    stills = [lab.still("phoenix")]
    code = lab.run(lab.manifest(stills), lab.report(stills, character_key="aspen"))
    _assert_refused(lab, capsys, code, "does not match")


@pytest.mark.parametrize(
    "slug",
    [
        "eliza_ibarra", "georgia_metart", "ines_cudna",
        "georgia", "ione", "taliya", "winnie",
        "Eliza-Ibarra", " Georgia  MetArt ", "WINNIE",
    ],
)
def test_export_eval_refuses_excluded_and_archived_before_image_open(lab, capsys, monkeypatch, slug):
    opened = []
    monkeypatch.setattr(rlr, "_measure_eval_still", lambda path: opened.append(path))
    stills = [lab.still("phoenix"), {**lab.still("x", seed=2), "slug": slug}]
    code = lab.run(lab.manifest(stills))
    _assert_refused(lab, capsys, code, "excluded or archived")
    assert opened == []


def test_export_eval_refuses_lookalike_slug(lab, capsys):
    still = {**lab.still("x"), "slug": "g\u0435orgia"}  # Cyrillic "e"
    _assert_refused(lab, capsys, lab.run(lab.manifest([still])), "not a safe slug")


def test_export_eval_refuses_report_for_blocked_character(lab, capsys):
    stills = [lab.still("phoenix")]
    code = lab.run(lab.manifest(stills), lab.report(stills, character_key="winnie"))
    _assert_refused(lab, capsys, code, "excluded or archived")


@pytest.mark.parametrize("roster_text", [None, "{not json", json.dumps({"slugs": [123]})])
def test_export_eval_missing_or_invalid_roster_exits_2(lab, capsys, monkeypatch, roster_text):
    repo = lab.root / "repo"
    if roster_text is not None:
        _repo_with_roster(lab.root, roster_text)
    monkeypatch.setattr(rlr, "REPO_ROOT", repo)
    code = lab.run(lab.manifest([lab.still("phoenix")]))
    _assert_refused(lab, capsys, code, "roster is missing or invalid")


def test_export_eval_requires_cv2(lab, capsys, monkeypatch):
    monkeypatch.setitem(sys.modules, "cv2", None)
    code = lab.run(lab.manifest([lab.still("phoenix")]))
    _assert_refused(lab, capsys, code, "cv2 is required")


@pytest.mark.parametrize(
    "text",
    [
        "{not json",
        "[]",
        "{}",
        '{"stills": []}',
        '{"stills": [1]}',
        '{"stills": [{"slug": "phoenix"}]}',
        '{"stills": [{"still_path": "x.png"}]}',
        '{"stills": [{"slug": " ", "still_path": "x.png"}]}',
        '{"stills": [{"slug": "phoenix", "still_path": 5}]}',
        '{"stills": [{"slug": "phoenix", "still_path": "x.png", "seed": NaN}]}',
        '{"stills": [{"slug": "phoenix", "still_path": "x.png", "seed": -Infinity}]}',
        '{"stills": [{"slug": "phoenix", "still_path": "x.png", "seed": 1e999}]}',
        '{"stills": [{"slug": "winnie", "slug": "phoenix", "still_path": "x.png"}]}',
        '{"stills": [{"slug": "phoenix", "still_path": "\\\\\\\\host\\\\share\\\\x.png"}]}',
        '{"stills": [{"slug": "phoenix", "still_path": "//host/share/x.png"}]}',
    ],
)
def test_export_eval_bad_stills_manifest_exits_2(lab, capsys, text):
    code = lab.run(_write_manifest(lab.root, text, "stills.json"))
    _assert_refused(lab, capsys, code, "still")


def test_export_eval_rejects_plan_manifest_and_oversized_input(lab, capsys, monkeypatch):
    _assert_refused(lab, capsys, lab.run(LIVE_MANIFEST), "'stills' list")
    manifest = lab.manifest([lab.still("phoenix")])
    monkeypatch.setattr(rlr, "MAX_JSON_FIELD_BYTES", 10)
    _assert_refused(lab, capsys, lab.run(manifest), "exceeds")


@pytest.mark.parametrize(
    "field,value",
    [
        ("cos_auth", True), ("cos_auth", "0.5"), ("cos_auth", 1.01), ("cos_auth", _DROP),
        ("cos_auth", float("nan")), ("cos_auth_max", -1.01), ("cos_base", [0.5]),
        ("mae_base", -1), ("mae_base", 255.5), ("mae_base", float("inf")), ("mae_base", 10**400),
    ],
)
def test_export_eval_bad_identity_value_exits_2(lab, capsys, field, value):
    stills = [lab.still("phoenix")]
    code = lab.run(lab.manifest(stills), lab.report(stills, **{field: value}))
    _assert_refused(lab, capsys, code, "report")


def test_export_eval_cosine_tolerance(lab):
    stills = [lab.still("phoenix")]
    assert lab.run(lab.manifest(stills), lab.report(stills, cos_auth=1.0000005)) == 0
    assert lab.rows()[0]["cos_auth"] == 1.0000005


def test_export_eval_wrong_report_schema_exits_2(lab, capsys):
    stills = [lab.still("phoenix")]
    report = _write_manifest(lab.root, {"schema": "rly.identity_centroid.v1", "rows": []}, "r.json")
    _assert_refused(lab, capsys, lab.run(lab.manifest(stills), report), "schema")


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -1.0])
def test_export_eval_nonfinite_metric_exits_2(lab, capsys, monkeypatch, bad):
    real = rlr.measure_image_metrics_1024
    monkeypatch.setattr(rlr, "measure_image_metrics_1024", lambda path: {**real(path), "lap1024": bad})
    _assert_refused(lab, capsys, lab.run(lab.manifest([lab.still("phoenix")])), "lap1024")


def test_export_eval_serializes_with_allow_nan_false(lab, monkeypatch):
    calls = []
    real = json.dumps

    def spy(obj, **kwargs):
        calls.append(kwargs)
        return real(obj, **kwargs)

    manifest = lab.manifest([lab.still("phoenix")])
    monkeypatch.setattr(rlr.json, "dumps", spy)
    rlr.export_lab_eval_jsonl(manifest, lab.output)
    assert calls and all(kw.get("allow_nan") is False for kw in calls)


def test_export_eval_failure_leaves_no_output(lab, capsys):
    good = lab.still("phoenix")
    broken = lab.root / "broken.png"
    broken.write_bytes(b"not an image")
    manifest = lab.manifest([good, {"slug": "phoenix", "still_path": str(broken)}])
    _assert_refused(lab, capsys, lab.run(manifest), "cannot measure still")


def test_export_eval_fsyncs_before_replace(lab, monkeypatch):
    events = []
    real_fsync, real_replace = os.fsync, os.replace
    monkeypatch.setattr(os, "fsync", lambda fd: (events.append("fsync"), real_fsync(fd))[1])
    monkeypatch.setattr(os, "replace", lambda a, b: (events.append("replace"), real_replace(a, b))[1])
    assert lab.run(lab.manifest([lab.still("phoenix")])) == 0
    assert events == ["fsync", "replace"]
    assert lab.leftovers() == [lab.output]
    raw = lab.output.read_bytes()
    assert raw.endswith(b"}\n") and b"\r" not in raw


def test_export_eval_failed_write_keeps_previous_output(lab, capsys, monkeypatch):
    lab.output.parent.mkdir()
    lab.output.write_text("previous\n", encoding="utf-8")
    manifest = lab.manifest([lab.still("phoenix")])

    def boom(fd):
        raise OSError("disk full")

    monkeypatch.setattr(os, "fsync", boom)
    assert lab.run(manifest) == 2
    assert "disk full" in json.loads(capsys.readouterr().out)["errors"][0]
    assert lab.leftovers() == [lab.output]
    assert lab.output.read_text(encoding="utf-8") == "previous\n"


@pytest.mark.parametrize("target", ["still", "manifest", "report"])
def test_export_eval_never_overwrites_an_input(lab, capsys, target):
    stills = [lab.still("phoenix")]
    paths = {
        "still": Path(stills[0]["still_path"]),
        "manifest": lab.manifest(stills),
        "report": lab.report(stills),
    }
    before = paths[target].read_bytes()
    lab.output = paths[target]
    assert lab.run(paths["manifest"], paths["report"]) == 2
    assert "overwrite an input" in json.loads(capsys.readouterr().out)["errors"][0]
    assert paths[target].read_bytes() == before


def test_export_eval_line_separator_in_path_stays_one_line(lab):
    still = lab.still("phoenix", "a\u2028b.png")
    assert lab.run(lab.manifest([still])) == 0
    assert [r["still_path"] for r in lab.rows()] == [still["still_path"]]


def test_export_eval_leaves_images_and_pil_limit_alone(lab):
    still = lab.still("phoenix")
    path = Path(still["still_path"])
    before = (path.read_bytes(), path.stat().st_mtime_ns, Image.MAX_IMAGE_PIXELS)
    assert lab.run(lab.manifest([still])) == 0
    assert (path.read_bytes(), path.stat().st_mtime_ns, Image.MAX_IMAGE_PIXELS) == before


def test_export_eval_refusal_path_stays_lazy(lab):
    """Refusing a blocked slug loads no image library and no evaluator."""
    manifest = lab.manifest([{**lab.still("x"), "slug": "winnie"}])
    code = (
        f"import sys; sys.path.insert(0, {str(SCRIPTS_DIR)!r});"
        "import rly_lab_readiness as r;"
        f"rc = r.main(['export-eval', '--stills-manifest', {str(manifest)!r}, '--output', {str(lab.output)!r}]);"
        "bad = [m for m in ('numpy','cv2','torch','PIL','rly_identity_eval') if m in sys.modules];"
        "print(bad); sys.exit(9 if bad else rc)"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert proc.stdout.splitlines()[-1] == "[]"


def test_s6_measure_eval_still_stable_file_succeeds(tmp_path):
    path = _save_png(tmp_path / "still.png", np.full((16, 16, 3), 90, dtype=np.uint8))
    row = rlr._measure_eval_still(str(path))
    assert row["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert row["max_edge"] == 1024
    assert row["spec_threshold"] == 250


def test_live_archive_uses_veil_root_when_no_fixture_root(tmp_path, monkeypatch):
    veil = tmp_path / "veil_live"
    roster = veil / "cast" / "archive" / "under_21" / "roster.json"
    roster.parent.mkdir(parents=True)
    roster.write_text(json.dumps({"slugs": ["veilonly"]}), encoding="utf-8")
    fixture = tmp_path / "fixture_repo"
    fixture_roster = fixture / "docs" / "rly" / "archive" / "under_21" / "roster.json"
    fixture_roster.parent.mkdir(parents=True)
    fixture_roster.write_text(json.dumps({"slugs": ["fixtureonly"]}), encoding="utf-8")
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))

    floor = {"georgia", "ione", "taliya", "winnie"}
    assert rlr._archived_slugs(rlr.REPO_ROOT) == floor | {"veilonly"}
    assert rlr._archive_roster_path(rlr.REPO_ROOT) == roster
    assert rlr._archived_slugs(fixture) == {"fixtureonly"}

    payload = _live_manifest()
    payload["controls"]["anchor_slugs"] = ["veilonly"]
    live_report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload))
    assert live_report["ok"] is False
    assert any("archived under-21" in e for e in live_report["errors"]), live_report

    payload["controls"]["anchor_slugs"] = ["fixtureonly"]
    fixture_hit = rlr.validate_lab_manifest(
        _write_manifest(tmp_path, payload, "fixture.json"), repo_root=fixture
    )
    assert fixture_hit["ok"] is False
    assert any("archived under-21" in e for e in fixture_hit["errors"]), fixture_hit

    payload["controls"]["anchor_slugs"] = ["phoenix"]
    fixture_ok = rlr.validate_lab_manifest(
        _write_manifest(tmp_path, payload, "fixture_ok.json"), repo_root=fixture
    )
    assert fixture_ok["ok"] is True, fixture_ok


def test_live_archive_prefers_excluded_registry_over_roster(tmp_path, monkeypatch):
    veil = tmp_path / "veil_excluded"
    excluded = veil / "cast" / "registries" / "excluded_under_21.json"
    excluded.parent.mkdir(parents=True)
    excluded.write_text(json.dumps({"slugs": ["registryonly"]}), encoding="utf-8")
    roster = veil / "cast" / "archive" / "under_21" / "roster.json"
    roster.parent.mkdir(parents=True)
    roster.write_text(json.dumps({"slugs": ["rosteronly"]}), encoding="utf-8")
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    floor = {"georgia", "ione", "taliya", "winnie"}
    assert rlr._archived_slugs(rlr.REPO_ROOT) == floor | {"registryonly"}
    assert rlr._archive_roster_path(rlr.REPO_ROOT) == excluded

    excluded.write_text(json.dumps({"slugs": []}), encoding="utf-8")
    assert rlr._archived_slugs(rlr.REPO_ROOT) is None

    excluded.write_text(json.dumps({"slugs": ["winnie"]}), encoding="utf-8")
    archived = rlr._archived_slugs(rlr.REPO_ROOT)
    assert archived is not None
    assert floor <= archived
    payload = _live_manifest()
    payload["controls"]["anchor_slugs"] = ["georgia"]
    report = rlr.validate_lab_manifest(_write_manifest(tmp_path, payload, "georgia.json"))
    assert report["ok"] is False
    assert any("archived under-21" in e for e in report["errors"]), report


@pytest.mark.parametrize("field", ["st_ino", "st_ctime_ns"])
def test_s6_measure_eval_still_rejects_ino_or_ctime_mutation(tmp_path, monkeypatch, field):
    path = _save_png(tmp_path / "still.png", np.full((16, 16, 3), 90, dtype=np.uint8))
    real_stat = Path.stat
    seen = {"n": 0}

    class _MutatedStat:
        def __init__(self, st, **overrides):
            self._st = st
            self._overrides = overrides

        def __getattr__(self, name):
            if name in self._overrides:
                return self._overrides[name]
            return getattr(self._st, name)

    target = os.path.normcase(os.path.abspath(str(path)))

    def fake_stat(self, *args, **kwargs):
        st = real_stat(self, *args, **kwargs)
        try:
            same = os.path.normcase(os.path.abspath(os.fspath(self))) == target
        except (OSError, TypeError, ValueError):
            same = False
        if same:
            seen["n"] += 1
            if seen["n"] >= 2:
                bumped = getattr(st, field) + 1
                return _MutatedStat(st, **{field: bumped})
        return st

    monkeypatch.setattr(Path, "stat", fake_stat)
    with pytest.raises(ValueError, match="changed while it was being measured"):
        rlr._measure_eval_still(str(path))
