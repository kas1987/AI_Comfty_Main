"""Hermetic tests for scripts/rly_identity_lock.py (ADR 0008)."""

from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from rly_identity_lock import (  # noqa: E402
    compare_eye_metrics,
    compare_live_card,
    iter_lock_paths,
    lock_path_for_slug,
    main,
    validate_lock,
)

REPO_ROOT = SCRIPTS_DIR.parent
DEFAULT_LOCK = REPO_ROOT / "docs" / "rly" / "aspen_identity_lock.json"
DEFAULT_SCHEMA = REPO_ROOT / "docs" / "rly" / "aspen_identity_lock.schema.json"
LIVE_CARD = (
    REPO_ROOT
    / "Models"
    / "loras"
    / "Krea2"
    / "characters"
    / "RLY_Thot"
    / "Aspen"
    / "character.json"
)


def _default_lock() -> dict:
    return json.loads(DEFAULT_LOCK.read_text(encoding="utf-8"))


def _default_schema() -> dict:
    return json.loads(DEFAULT_SCHEMA.read_text(encoding="utf-8"))


def _live_card(**overrides) -> dict:
    lock = _default_lock()
    card = {
        "schema": "rly.character.v2",
        "slug": lock["slug"],
        "name": lock["name"],
        "trigger": lock["trigger"],
        "lora": "RLY-thot_shot-KREA2-aspen-v11-trigger-rlyaspen.safetensors",
        "civitai": {"sha256": lock["lora_sha256"]},
        "identity": {"series": lock["series"]},
        "face": {
            "trusted_frames": len(lock["trusted_frames"]),
            "vlm_qualitative": {"face_shape": lock["appearance"]["face_shape"]},
        },
        "physical": {
            "appearance": {
                "hair_color": lock["appearance"]["hair_color"],
                "hair_length": lock["appearance"]["hair_length"],
                "eye_color": lock["appearance"]["eye_color"],
                "skin_tone": lock["appearance"]["skin_tone"],
                "body_type_reported": lock["body"]["body_type"],
                "bust_size_class": lock["body"]["bust_size_class"],
                "bust_shape_hang": lock["body"]["bust_shape_hang"],
                "breast_status_reported": lock["body"]["breast_status"],
            },
            "provenance": {
                "author_frames": list(lock["author_frames"]),
                "review_status": lock["review_status"],
            },
        },
    }
    card.update(overrides)
    return card


def test_valid_default_lock_passes() -> None:
    errors = validate_lock(_default_lock(), _default_schema())
    assert errors == []


def test_missing_trusted_subset_fails() -> None:
    lock = _default_lock()
    lock["trusted_frames"] = ["01.jpg", "99.jpg"]
    errors = validate_lock(lock, _default_schema())
    assert errors
    assert any("subset" in item for item in errors)


def test_doubled_backslash_fails() -> None:
    lock = _default_lock()
    lock["lora_relpath"] = "Krea2\\\\characters\\\\RLY_Thot\\\\Aspen\\\\lora.safetensors"
    errors = validate_lock(lock, _default_schema())
    assert errors
    assert any("backslash" in item for item in errors)


def test_uppercase_hash_fails() -> None:
    lock = _default_lock()
    lock["lora_sha256"] = lock["lora_sha256"].upper()
    errors = validate_lock(lock, _default_schema())
    assert errors
    assert any("lora_sha256" in item for item in errors)


def test_short_hash_fails() -> None:
    lock = _default_lock()
    lock["lora_sha256"] = lock["lora_sha256"][:32]
    errors = validate_lock(lock, _default_schema())
    assert errors
    assert any("lora_sha256" in item for item in errors)


def test_bool_strength_fails() -> None:
    lock = _default_lock()
    lock["recipe"]["lora_strength"] = True
    errors = validate_lock(lock, _default_schema())
    assert errors
    assert any("lora_strength" in item for item in errors)


def test_nan_strength_fails() -> None:
    lock = _default_lock()
    lock["recipe"]["lora_strength"] = math.nan
    errors = validate_lock(lock, _default_schema())
    assert errors
    assert any("lora_strength" in item for item in errors)


def test_pinned_strength_fails_until_graded() -> None:
    lock = _default_lock()
    lock["recipe"]["lora_strength"] = 1.0
    errors = validate_lock(lock, _default_schema())
    assert errors
    assert any("stay null" in item for item in errors)


def test_unlocked_null_host_and_strength_passes() -> None:
    lock = _default_lock()
    lock["recipe"]["host"] = None
    lock["recipe"]["lora_strength"] = None
    lock["recipe"]["clip_strength"] = None
    errors = validate_lock(lock, _default_schema())
    assert errors == []


def test_live_card_mismatch_fails() -> None:
    lock = _default_lock()
    card = _live_card()
    card["physical"]["appearance"]["eye_color"] = "blue"
    errors = compare_live_card(lock, card)
    assert errors
    assert any("eye_color" in item for item in errors)


def test_live_card_absent_is_not_required() -> None:
    assert main(["validate", "--no-workstation"]) == 0


@pytest.mark.skipif(not LIVE_CARD.is_file(), reason="workstation live card absent")
def test_workstation_validate_matches_live_shelf() -> None:
    assert main(["validate"]) == 0


def test_missing_live_card_path_fails_closed(tmp_path: Path) -> None:
    missing = tmp_path / "missing-character.json"
    assert main(["validate", "--live-card", str(missing)]) == 1


def test_cli_live_card_mismatch_exits_nonzero(tmp_path: Path) -> None:
    card_path = tmp_path / "character.json"
    card = _live_card()
    card["trigger"] = "wrong-trigger"
    card_path.write_text(json.dumps(card), encoding="utf-8")
    assert main(["validate", "--live-card", str(card_path)]) == 1


def test_cli_matching_live_card_passes(tmp_path: Path) -> None:
    card_path = tmp_path / "character.json"
    card_path.write_text(json.dumps(_live_card()), encoding="utf-8")
    assert main(["validate", "--live-card", str(card_path)]) == 0


def test_duplicate_trusted_frames_fail() -> None:
    lock = copy.deepcopy(_default_lock())
    lock["trusted_frames"] = ["01.jpg", "01.jpg"]
    errors = validate_lock(lock, _default_schema())
    assert errors
    assert any("duplicate" in item for item in errors)


def test_weak_schema_cannot_drop_required_keys() -> None:
    lock = {"schema": "rly.identity_lock.v1"}
    weak = {"required": ["schema"], "additionalProperties": True, "properties": {}}
    errors = validate_lock(lock, weak)
    assert errors
    assert any("missing required key: slug" in item for item in errors)


def test_nested_extra_keys_fail() -> None:
    lock = _default_lock()
    lock["appearance"]["vibe"] = "cottage"
    errors = validate_lock(lock, _default_schema())
    assert errors
    assert any("unexpected keys" in item for item in errors)


def test_path_frames_fail() -> None:
    lock = _default_lock()
    lock["trusted_frames"] = ["../01.jpg"]
    errors = validate_lock(lock, _default_schema())
    assert errors


def test_aspen_eye_pin_fails() -> None:
    lock = _default_lock()
    lock["appearance"]["eye_color"] = "blue"
    errors = validate_lock(lock, _default_schema())
    assert errors
    assert any("eye_color" in item for item in errors)


def test_photoshoot_face_conflict_is_listed() -> None:
    lock = _default_lock()
    fields = {(item["source"], item["field"]) for item in lock["conflicts"]}
    assert (
        r"D:\.122_Studio_Lib\seeds\photoshoot\boards\aspen.json",
        "face_shape",
    ) in fields


def test_eye_metrics_trusted_mismatch_fails() -> None:
    lock = _default_lock()
    metrics = {
        "frames": [
            {"file": "01.jpg", "trusted": True},
            {"file": "02.jpg", "trusted": True},
        ]
    }
    errors = compare_eye_metrics(lock, metrics)
    assert errors
    assert any("trusted_frames" in item for item in errors)


def test_weak_schema_const_cannot_override_schema_const() -> None:
    lock = _default_lock()
    lock["schema"] = "wrong.v1"
    weak = copy.deepcopy(_default_schema())
    weak["properties"]["schema"] = {"const": "wrong.v1"}
    errors = validate_lock(lock, weak)
    assert errors
    assert any("schema must be rly.identity_lock.v1" in item for item in errors)


@pytest.mark.parametrize(
    "bad_lora",
    [
        "",
        "aspen.safetensors",
        "RLY_Thot/Aspen/RLY-thot_shot-KREA2-aspen-v11-trigger-rlyaspen.safetensors",
        r"RLY_Thot\Aspen\RLY-thot_shot-KREA2-aspen-v11-trigger-rlyaspen.safetensors",
        "dir/RLY-thot_shot-KREA2-aspen-v11-trigger-rlyaspen.safetensors",
        None,
    ],
)
def test_compare_live_card_rejects_loose_or_invalid_lora(bad_lora) -> None:
    lock = _default_lock()
    card = _live_card(lora=bad_lora)
    errors = compare_live_card(lock, card)
    assert errors
    assert any("lora mismatch" in item for item in errors)


@pytest.mark.parametrize(
    "bad_slug",
    [
        "../evil",
        "foo/bar",
        "foo\\bar",
        "",
        "Aspen",
        "aspen.json",
        "aspen\n",
    ],
)
def test_lock_path_for_slug_rejects_invalid_slug(bad_slug: str) -> None:
    with pytest.raises(ValueError, match="invalid slug"):
        lock_path_for_slug(bad_slug)


def test_all_tracked_locks_validate_without_workstation() -> None:
    schema = _default_schema()
    paths = iter_lock_paths()
    assert len(paths) == 47
    for lock_path in paths:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        assert validate_lock(lock, schema) == [], f"lock failed: {lock_path.name}"


def test_photoboard_dir_has_no_hardcoded_drive_fallback() -> None:
    for script in ("rly_identity_lock.py", "rly_character_profile.py", "rly_roster_census.py"):
        source = (SCRIPTS_DIR / script).read_text(encoding="utf-8")
        assert 'Path(r"D:\\' not in source, f"hardcoded D: literal in {script}"
    lock_src = (SCRIPTS_DIR / "rly_identity_lock.py").read_text(encoding="utf-8")
    for line in lock_src.splitlines():
        if "PHOTOBOARD_DIR" in line:
            assert "D:\\" not in line and "D:/" not in line


def test_lora_relpath_rejects_surrounding_whitespace() -> None:
    lock = _default_lock()
    lock["lora_relpath"] = lock["lora_relpath"] + " "
    errors = validate_lock(lock, _default_schema())
    assert any("whitespace" in item for item in errors)

