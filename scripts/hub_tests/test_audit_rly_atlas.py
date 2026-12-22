"""Hermetic tests for scripts/audit_rly_atlas.py (ADR 0023)."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audit_rly_atlas import audit_rly_atlas, main  # noqa: E402

REPO_ROOT = SCRIPTS_DIR.parent
LIVE_RLY_DIR = REPO_ROOT / "docs" / "rly"


def _copy_rly(tmp_path: Path) -> Path:
    dest = tmp_path / "rly"
    shutil.copytree(LIVE_RLY_DIR, dest)
    return dest


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def test_live_rly_atlas_is_clean() -> None:
    report = audit_rly_atlas()
    assert report["findings"] == []
    assert report["counts"]["locks"] > 0
    assert report["counts"]["profiles"] > 0
    assert report["counts"]["sisters"] > 0


def test_broken_mutual_edge_in_social_graph_caught(tmp_path: Path) -> None:
    rly = _copy_rly(tmp_path)
    social_path = rly / "social_graph.json"
    social = _read_json(social_path)
    canon_path = rly / "veil_canon_build_set.json"
    canon = _read_json(canon_path)

    aspen_entry = social["characters"]["aspen"]
    target = aspen_entry["friends"][0]
    aspen_entry["friends"].remove(target)
    aspen_entry["circle_size"] = len(aspen_entry["friends"]) + len(aspen_entry["acquaintances"])
    _write_json(social_path, social)

    profile_path = rly / "profiles" / "aspen_profile.json"
    profile = _read_json(profile_path)
    profile["social"] = aspen_entry
    _write_json(profile_path, profile)

    canon["characters"]["aspen"]["social"] = aspen_entry
    _write_json(canon_path, canon)

    findings = audit_rly_atlas(rly)["findings"]
    assert any(
        item["check"] == "social_graph" and "non-mutual" in item["message"]
        for item in findings
    )


def test_mismatched_counts_in_veil_sister_map_caught(tmp_path: Path) -> None:
    rly = _copy_rly(tmp_path)
    sister_map_path = rly / "veil_sister_map.json"
    sister_map = _read_json(sister_map_path)
    sister_map["counts"]["solenne"] += 1
    _write_json(sister_map_path, sister_map)

    findings = audit_rly_atlas(rly)["findings"]
    assert any(
        item["check"] == "veil_sister_map" and "counts mismatch" in item["message"]
        for item in findings
    )


def test_drifted_accent_in_voice_roster_caught(tmp_path: Path) -> None:
    rly = _copy_rly(tmp_path)
    voice_path = rly / "voice_roster.json"
    voice_roster = _read_json(voice_path)
    voice_roster["characters"][0]["accent"] = "Mars Orbital English"
    _write_json(voice_path, voice_roster)

    findings = audit_rly_atlas(rly)["findings"]
    assert any(
        item["check"] == "voice_roster" and "accent mismatch" in item["message"]
        for item in findings
    )


def test_overlap_between_ready_and_blocked_caught(tmp_path: Path) -> None:
    rly = _copy_rly(tmp_path)
    roster_path = rly / "roster_index.json"
    roster = _read_json(roster_path)
    roster["blocked"].append({"folder": "Aspen", "slug": "aspen", "blockers": ["test"]})
    _write_json(roster_path, roster)

    findings = audit_rly_atlas(rly)["findings"]
    assert any(
        item["check"] == "roster_index" and "overlap" in item["message"]
        for item in findings
    )


def test_lock_vs_profile_body_mismatch_caught(tmp_path: Path) -> None:
    rly = _copy_rly(tmp_path)
    lock_path = rly / "aspen_identity_lock.json"
    lock = _read_json(lock_path)
    lock["body"]["bust_size_class"] = "medium"
    _write_json(lock_path, lock)

    findings = audit_rly_atlas(rly)["findings"]
    assert any(
        item["check"] == "lock_profile_parity" and "aspen" in item["message"] and "body mismatch" in item["message"]
        for item in findings
    )


def test_unknown_sister_in_veil_sister_map_caught(tmp_path: Path) -> None:
    rly = _copy_rly(tmp_path)
    sister_map_path = rly / "veil_sister_map.json"
    sister_map = _read_json(sister_map_path)
    sister_map["assignments"]["aspen"] = "nonexistent_sister"
    _write_json(sister_map_path, sister_map)

    findings = audit_rly_atlas(rly)["findings"]
    assert any(
        item["check"] == "veil_sister_map" and "unknown sister" in item["message"]
        for item in findings
    )


def test_build_set_missing_why_entry_caught(tmp_path: Path) -> None:
    rly = _copy_rly(tmp_path)
    build_set_path = rly / "build_set.json"
    build_set = _read_json(build_set_path)
    build_set["why"].pop("aspen")
    _write_json(build_set_path, build_set)

    findings = audit_rly_atlas(rly)["findings"]
    assert any(
        item["check"] == "build_set" and "why" in item["message"] and "aspen" in item["message"]
        for item in findings
    )


def test_missing_or_malformed_veil_sisters_fails_closed(tmp_path: Path) -> None:
    rly_missing = _copy_rly(tmp_path / "missing")
    (rly_missing / "veil_sisters.json").unlink()
    missing_findings = audit_rly_atlas(rly_missing)["findings"]
    assert any(item["check"] == "veil_sisters" for item in missing_findings)

    rly_bad = _copy_rly(tmp_path / "bad")
    (rly_bad / "veil_sisters.json").write_text("{not valid json", encoding="utf-8")
    bad_findings = audit_rly_atlas(rly_bad)["findings"]
    assert any(item["check"] == "veil_sisters" for item in bad_findings)


def test_cli_json_exit_codes(tmp_path: Path, capsys) -> None:
    code_clean = main(["--json"])
    out_clean = capsys.readouterr().out
    payload_clean = json.loads(out_clean)
    assert code_clean == 0
    assert payload_clean["findings"] == []

    rly_dirty = _copy_rly(tmp_path)
    build_set_path = rly_dirty / "build_set.json"
    build_set = _read_json(build_set_path)
    build_set["why"].pop("aspen")
    _write_json(build_set_path, build_set)

    code_dirty = main(["--json", "--rly-dir", str(rly_dirty)])
    out_dirty = capsys.readouterr().out
    payload_dirty = json.loads(out_dirty)
    assert code_dirty == 1
    assert payload_dirty["findings"]


def test_prompt_alignment_trigger_drift_caught(tmp_path: Path) -> None:
    rly = _copy_rly(tmp_path)
    path = rly / "prompt_alignments.json"
    payload = _read_json(path)
    payload["characters"][0]["trigger"] = "wrong"
    _write_json(path, payload)
    findings = audit_rly_atlas(rly)["findings"]
    assert any(item["check"] == "prompt_alignments" for item in findings)


def test_drifted_psychometrics_score_caught(tmp_path: Path) -> None:
    rly = _copy_rly(tmp_path)
    path = rly / "psychometrics.json"
    payload = _read_json(path)
    payload["micro"][0]["big_five"]["openness"] = 1
    _write_json(path, payload)
    findings = audit_rly_atlas(rly)["findings"]
    assert any(item["check"] == "psychometrics" for item in findings)


def test_canon_vitals_and_lifestyle_drift_caught(tmp_path: Path) -> None:
    rly = _copy_rly(tmp_path)
    canon_path = rly / "veil_canon_build_set.json"
    canon = _read_json(canon_path)
    canon["characters"]["aspen"]["age_years"] = 99
    canon["characters"]["aspen"]["lifestyle"]["class"] = "elite"
    _write_json(canon_path, canon)
    findings = audit_rly_atlas(rly)["findings"]
    assert any("vitals.age_years" in f["message"] for f in findings)
    assert any("lifestyle" in f["message"] for f in findings)


def test_social_graph_bool_int_confusion_caught(tmp_path: Path) -> None:
    rly = _copy_rly(tmp_path)
    profile_path = rly / "profiles" / "aspen_profile.json"
    graph_path = rly / "social_graph.json"
    profile = _read_json(profile_path)
    graph = _read_json(graph_path)
    profile["social"]["extraversion"] = 1
    graph["characters"]["aspen"]["extraversion"] = True
    _write_json(profile_path, profile)
    _write_json(graph_path, graph)
    findings = audit_rly_atlas(rly)["findings"]
    assert any("social_graph entry differs" in f["message"] for f in findings)
