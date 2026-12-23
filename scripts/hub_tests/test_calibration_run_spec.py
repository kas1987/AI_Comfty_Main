"""Hermetic tests for scripts/calibration_run_spec.py (ADR 0002, ADR 0003)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from calibration_run_spec import replay_check, validate_run_spec  # noqa: E402

CELL_KEYS = [
    "stand:front",
    "stand:three-quarter",
    "stand:side",
    "lean:front",
    "lean:side",
    "all-fours:front",
    "all-fours:side",
    "sit:front",
]
PITCH_MAP = {"stand": 0.0, "lean": 30.0, "all-fours": 90.0}


@pytest.fixture(autouse=True)
def isolate_contract(monkeypatch, tmp_path):
    monkeypatch.setattr("calibration_run_spec.REPO_ROOT", tmp_path / "hub")


def _valid_spec(**overrides):
    spec = {
        "cohort_id": "fixture_q4",
        "cell": "lean:side",
        "posture": "lean",
        "view": "side",
        "framing": "side-tight",
        "pitch_deg": 30.0,
        "seeds": [42042, 42043, 42044, 42045],
        "checkpoint_name": "example.safetensors",
        "checkpoint_sha256": "a" * 64,
        "lora_stack": [],
        "sampler": "euler",
        "scheduler": "simple",
        "steps": 8,
        "cfg": 1.0,
        "width": 1024,
        "height": 1024,
        "workflow_hash": "abcd1234",
        "contract_versions": {
            "cell_registry": "CELL_REGISTRY",
            "gravity_policy": "bust_gravity_policy_v1.0",
            "calibration_schema": "cui_realism_calibration.sql",
        },
        "declared_cell_table": CELL_KEYS,
        "declared_pose_pitch_deg": PITCH_MAP,
        "min_seeds": 4,
    }
    spec.update(overrides)
    return spec


def test_valid_spec_is_accepted() -> None:
    report = validate_run_spec(_valid_spec(), cell_keys=CELL_KEYS, pose_pitch_deg=PITCH_MAP, min_seeds=4)
    assert report["ok"], report["findings"]


def test_unknown_cell_is_rejected() -> None:
    report = validate_run_spec(
        _valid_spec(cell="kneel:side", posture="kneel", view="side"),
        cell_keys=CELL_KEYS,
        pose_pitch_deg=PITCH_MAP,
        min_seeds=4,
    )
    assert not report["ok"]
    assert any(item["code"] == "unknown_cell" for item in report["findings"])


def test_pitched_cell_without_pitch_is_rejected() -> None:
    spec = _valid_spec()
    del spec["pitch_deg"]
    report = validate_run_spec(spec, cell_keys=CELL_KEYS, pose_pitch_deg=PITCH_MAP, min_seeds=4)
    assert not report["ok"]
    assert any(item["code"] == "missing_pitch" for item in report["findings"])


def test_missing_checkpoint_sha_is_rejected() -> None:
    spec = _valid_spec()
    del spec["checkpoint_sha256"]
    report = validate_run_spec(spec, cell_keys=CELL_KEYS, pose_pitch_deg=PITCH_MAP, min_seeds=4)
    assert not report["ok"]
    assert any(item["code"] == "missing_pin" and "checkpoint_sha256" in item["message"] for item in report["findings"])


def test_missing_seed_list_is_rejected() -> None:
    spec = _valid_spec()
    del spec["seeds"]
    report = validate_run_spec(spec, cell_keys=CELL_KEYS, pose_pitch_deg=PITCH_MAP, min_seeds=4)
    assert not report["ok"]
    assert any("seeds" in item["message"] for item in report["findings"])


def test_missing_contract_version_is_rejected() -> None:
    spec = _valid_spec()
    spec["contract_versions"] = {"cell_registry": "CELL_REGISTRY"}
    report = validate_run_spec(spec, cell_keys=CELL_KEYS, pose_pitch_deg=PITCH_MAP, min_seeds=4)
    assert not report["ok"]
    assert any(item["code"] == "missing_contract_version" for item in report["findings"])


def test_persona_identity_is_rejected() -> None:
    report = validate_run_spec(
        _valid_spec(persona_slug="someone"),
        cell_keys=CELL_KEYS,
        pose_pitch_deg=PITCH_MAP,
        min_seeds=4,
    )
    assert not report["ok"]
    assert any(item["code"] == "persona_identity_forbidden" for item in report["findings"])


def test_cup_tier_may_be_absent() -> None:
    spec = _valid_spec()
    assert "cup_tier" not in spec
    report = validate_run_spec(spec, cell_keys=CELL_KEYS, pose_pitch_deg=PITCH_MAP, min_seeds=4)
    assert report["ok"], report["findings"]


def test_sit_cell_does_not_require_pitch() -> None:
    report = validate_run_spec(
        _valid_spec(cell="sit:front", posture="sit", view="front", pitch_deg=None),
        cell_keys=CELL_KEYS,
        pose_pitch_deg=PITCH_MAP,
        excluded_postures=["sit"],
        min_seeds=4,
    )
    assert report["ok"], report["findings"]


def test_replay_hash_mismatch_is_a_named_finding(tmp_path: Path) -> None:
    still = tmp_path / "still.png"
    still.write_bytes(b"not-the-original-pixels")
    digest = hashlib.sha256(b"original-pixels").hexdigest()
    report = replay_check(_valid_spec(still_id=digest), [still])
    assert not report["ok"]
    assert any(item["code"] == "replay_hash_mismatch" for item in report["findings"])


def test_replay_match_accepts_stored_receipt(tmp_path: Path) -> None:
    still = tmp_path / "still.png"
    payload = b"cohort-still"
    still.write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    report = replay_check(_valid_spec(still_id=digest), [still])
    assert report["ok"], report["findings"]


def test_absent_checkpoint_is_not_rerenderable(tmp_path: Path) -> None:
    still = tmp_path / "still.png"
    still.write_bytes(b"cohort-still")
    digest = hashlib.sha256(b"cohort-still").hexdigest()
    missing = tmp_path / "gone.gguf"
    report = replay_check(
        _valid_spec(still_id=digest),
        [still],
        checkpoint_path=missing,
    )
    assert not report["ok"]
    assert any(item["code"] == "host_not_rerenderable" for item in report["findings"])


def test_cli_validate_round_trip(tmp_path: Path) -> None:
    from calibration_run_spec import main

    path = tmp_path / "spec.json"
    path.write_text(json.dumps(_valid_spec()), encoding="utf-8")
    assert main(["validate", str(path)]) == 0


@pytest.mark.parametrize("key", ["steps", "width", "height", "cfg"])
@pytest.mark.parametrize("value", [True, False, float("nan"), float("inf"), -float("inf")])
def test_invalid_numeric_pins(key, value):
    report = validate_run_spec(_valid_spec(**{key: value}))
    assert "bad_numeric_pin" in {item["code"] for item in report["findings"]}


@pytest.mark.parametrize(("key", "value", "code"), [
    ("pitch_deg", "junk", "bad_numeric_pin"),
    ("declared_pose_pitch_deg", {"lean": float("nan")}, "bad_pitch_map"),
    ("min_seeds", True, "bad_min_seeds"),
    ("min_seeds", 0, "bad_min_seeds"),
    ("seeds", [], "missing_seeds"),
    ("seeds", "1234", "missing_seeds"),
    ("seeds", [1, 2, 3, True], "bad_seeds"),
    ("seeds", [1, 2, 3, 4.0], "bad_seeds"),
    ("seeds", [1, 2, 3, -1], "bad_seeds"),
    ("seeds", [1, 2, 3, 2**64], "bad_seeds"),
    ("seeds", [1, 2, 3, 3], "duplicate_seeds"),
    ("seeds", [1, 2, 3], "seed_count_below_policy"),
    ("contract_versions", [], "missing_contract_version"),
    ("lora_stack", {}, "bad_lora_stack"),
    ("lora_stack", [None], "bad_lora_stack"),
    ("lora_stack", [" "], "bad_lora_stack"),
    ("lora_stack", [{}], "bad_lora_stack"),
    ("lora_stack", [{"name": 3}], "bad_lora_stack"),
    ("lora_stack", [{"name": "x", "strength": True}], "bad_lora_stack"),
    ("lora_stack", [{"name": "x", "weight": float("inf")}], "bad_lora_stack"),
    ("lora_stack", [{"name": "x", "weight_model": True}], "bad_lora_stack"),
    ("lora_stack", [{"name": "x", "weight_clip": "0.5"}], "bad_lora_stack"),
    ("checkpoint_sha256", "a" * 64 + "\n", "bad_checkpoint_sha"),
    ("workflow_hash", "abcdef12\n", "bad_workflow_hash"),
])
def test_reject_malformed_pins(key, value, code):
    report = validate_run_spec(_valid_spec(**{key: value}))
    assert not report["ok"]
    assert code in {item["code"] for item in report["findings"]}


@pytest.mark.parametrize("version", [True, 1, {}, "  "])
def test_contract_version_values_must_be_nonblank_strings(version):
    spec = _valid_spec()
    spec["contract_versions"]["gravity_policy"] = version
    assert not validate_run_spec(spec)["ok"]


def test_valid_pin_boundaries():
    spec = _valid_spec(seeds=[0, 1, 2, 2**64 - 1], cfg=0,
                       lora_stack=["example", {"name": "other", "weight_model": 0.5, "weight_clip": 0}])
    assert validate_run_spec(spec)["ok"]


def test_replay_validates_checkpoint_and_receipt(tmp_path):
    still = tmp_path / "still.png"
    still.write_bytes(b"sample")
    checkpoint = tmp_path / "host"
    checkpoint.write_bytes(b"original")
    digest = hashlib.sha256(b"sample").hexdigest().upper()
    spec = _valid_spec(still_ids=[digest], checkpoint_sha256=hashlib.sha256(b"original").hexdigest())
    assert replay_check(spec, [still], checkpoint_path=checkpoint)["ok"]
    checkpoint.write_bytes(b"changed")
    report = replay_check(spec, [still], checkpoint_path=checkpoint)
    assert report["findings"][0]["code"] == "checkpoint_hash_mismatch"
    for invalid in ([], "", [digest, None]):
        assert not replay_check(_valid_spec(still_ids=invalid), [still])["ok"]


def test_replay_missing_media(tmp_path):
    for files in ([], [tmp_path / "missing.png"]):
        report = replay_check(_valid_spec(still_id="a" * 64), files)
        assert report["findings"][0]["code"] == "replay_media_absent"
