#!/usr/bin/env python3
"""Validate a bust-gravity calibration run spec and check replay hashes.

This hub owns render inputs only (ADR 0002, ADR 0003, ADR 0004). The validator
reads cell keys and, when present, the declared pitch map and seed-count floor
from the sibling Atlas contract. It does not compute a bust metric, copy a
measurement threshold, or open the calibration ledger.

Usage:
    python scripts/calibration_run_spec.py validate path/to/run_spec.json
    python scripts/calibration_run_spec.py replay-check path/to/run_spec.json --still path/to/still.png
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
WORKFLOW_HASH_RE = re.compile(r"^[0-9a-fA-F]{8,64}$")

REQUIRED_PINS = (
    "cohort_id",
    "cell",
    "posture",
    "view",
    "framing",
    "seeds",
    "checkpoint_name",
    "checkpoint_sha256",
    "lora_stack",
    "sampler",
    "scheduler",
    "steps",
    "cfg",
    "width",
    "height",
    "workflow_hash",
    "contract_versions",
)
CONTRACT_VERSION_KEYS = (
    "cell_registry",
    "gravity_policy",
    "calibration_schema",
)
FORBIDDEN_IDENTITY_KEYS = (
    "character_profile",
    "persona_slug",
    "persona_id",
    "image_file",
    "scraped_measurements",
    "profile_measurements",
)
FORBIDDEN_DEFAULT_CUP = "balanced_cd"
PITCHED_POSTURES_FALLBACK = ("stand", "lean", "all-fours")


def sibling_atlas_root(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit
    return REPO_ROOT.parent / ".101_Persona_Metadata_Atlas"


def _finding(code: str, message: str) -> dict[str, str]:
    return {"code": code, "message": message}


def load_cell_keys(atlas_root: Path | None = None) -> list[str] | None:
    """Return CELL_REGISTRY keys from the sibling contract, or None if absent."""
    contract = sibling_atlas_root(atlas_root) / "scripts" / "bust_taxonomy_contract.py"
    if not contract.is_file():
        return None
    spec = importlib.util.spec_from_file_location("atlas_bust_taxonomy_contract", contract)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    registry = getattr(module, "CELL_REGISTRY", None)
    if not isinstance(registry, dict):
        return None
    return sorted(str(key) for key in registry)


def load_generation_policy(atlas_root: Path | None = None) -> dict[str, Any] | None:
    """Read only the generation-facing policy fields, never the range matrix."""
    policy_path = sibling_atlas_root(atlas_root) / "schemas" / "bust_gravity_policy_v1.json"
    if not policy_path.is_file():
        return None
    raw = json.loads(policy_path.read_text(encoding="utf-8"))
    curve = raw.get("gravity_curve") or {}
    stats = raw.get("robust_stats") or {}
    pitch = curve.get("pose_pitch_deg")
    excluded = curve.get("excluded_postures") or []
    min_n = stats.get("min_reliable_n_default")
    return {
        "policy_version": raw.get("policy_version"),
        "pose_pitch_deg": dict(pitch) if isinstance(pitch, dict) else None,
        "excluded_postures": [str(item) for item in excluded],
        "min_reliable_n_default": min_n if isinstance(min_n, int) else None,
    }


def _as_mapping(value: Any) -> dict[str, Any] | None:
    return value if isinstance(value, dict) else None


def _finite_number(value: Any) -> bool:
    return type(value) is int or (isinstance(value, float) and math.isfinite(value))


def _valid_lora(entry: Any) -> bool:
    if isinstance(entry, str):
        return bool(entry.strip())
    if not isinstance(entry, dict):
        return False
    names = ("name", "lora_name", "path", "filename")
    strengths = ("strength", "weight", "strength_model", "strength_clip", "weight_model", "weight_clip")
    return any(isinstance(entry.get(k), str) and entry[k].strip() for k in names) and all(
        _finite_number(entry[k]) for k in strengths if k in entry
    )


def validate_run_spec(
    spec: dict[str, Any],
    *,
    cell_keys: list[str] | None = None,
    pose_pitch_deg: dict[str, float] | None = None,
    excluded_postures: list[str] | None = None,
    min_seeds: int | None = None,
    atlas_root: Path | None = None,
) -> dict[str, Any]:
    findings: list[dict[str, str]] = []

    if cell_keys is None:
        declared = spec.get("declared_cell_table")
        if isinstance(declared, list) and declared:
            cell_keys = [str(item) for item in declared]
        else:
            cell_keys = load_cell_keys(atlas_root)

    policy = None
    if pose_pitch_deg is None or min_seeds is None or excluded_postures is None:
        policy = load_generation_policy(atlas_root)
    if pose_pitch_deg is None:
        declared_pitch = spec.get("declared_pose_pitch_deg")
        if isinstance(declared_pitch, dict) and declared_pitch:
            if not all(_finite_number(v) for v in declared_pitch.values()):
                findings.append(_finding("bad_pitch_map", "declared pitches must be finite numbers"))
            else:
                pose_pitch_deg = declared_pitch
        elif policy and policy.get("pose_pitch_deg"):
            pose_pitch_deg = {
                str(k): float(v) for k, v in policy["pose_pitch_deg"].items()
            }
    if excluded_postures is None:
        declared_excluded = spec.get("declared_excluded_postures")
        if isinstance(declared_excluded, list):
            excluded_postures = [str(item) for item in declared_excluded]
        elif policy:
            excluded_postures = list(policy.get("excluded_postures") or [])
        else:
            excluded_postures = ["sit"]
    if min_seeds is None:
        declared_min = spec.get("min_seeds")
        if "min_seeds" in spec and (type(declared_min) is not int or declared_min <= 0):
            findings.append(_finding("bad_min_seeds", "min_seeds must be a positive integer"))
        elif declared_min is not None:
            min_seeds = declared_min
        elif policy and isinstance(policy.get("min_reliable_n_default"), int):
            min_seeds = policy["min_reliable_n_default"]

    for key in FORBIDDEN_IDENTITY_KEYS:
        if key in spec and spec[key] not in (None, "", [], {}):
            findings.append(
                _finding(
                    "persona_identity_forbidden",
                    f"calibration run spec must not carry {key}",
                )
            )

    if spec.get("cup_tier") == FORBIDDEN_DEFAULT_CUP or "cup_tier_fallback" in spec:
        findings.append(
            _finding(
                "cup_tier_default_forbidden",
                "cup tier fallback is rejected; declare a tier or omit it",
            )
        )

    missing = [key for key in REQUIRED_PINS if key not in spec or spec[key] in (None, "")]
    for key in missing:
        findings.append(_finding("missing_pin", f"run spec is missing {key}"))

    cell = spec.get("cell")
    if cell_keys is None:
        findings.append(
            _finding(
                "cell_table_undeclared",
                "no declared cell table and sibling CELL_REGISTRY is unavailable",
            )
        )
    elif isinstance(cell, str) and cell not in cell_keys:
        findings.append(
            _finding("unknown_cell", f"cell {cell!r} is absent from the declared cell table")
        )

    posture = spec.get("posture")
    view = spec.get("view")
    if isinstance(cell, str) and ":" in cell:
        cell_posture, cell_view = cell.split(":", 1)
        if isinstance(posture, str) and posture != cell_posture:
            findings.append(
                _finding("cell_posture_mismatch", f"posture {posture!r} does not match cell {cell!r}")
            )
        if isinstance(view, str) and view != cell_view:
            findings.append(
                _finding("cell_view_mismatch", f"view {view!r} does not match cell {cell!r}")
            )

    pitched = False
    if isinstance(posture, str):
        if pose_pitch_deg is not None:
            pitched = posture in pose_pitch_deg
        else:
            pitched = posture in PITCHED_POSTURES_FALLBACK and posture not in excluded_postures
        if posture in excluded_postures:
            pitched = False

    if pitched and spec.get("pitch_deg") in (None, ""):
        findings.append(
            _finding("missing_pitch", f"pitched cell {cell!r} has no declared pitch degrees")
        )
    elif spec.get("pitch_deg") is not None and not _finite_number(spec["pitch_deg"]):
        findings.append(_finding("bad_numeric_pin", "pitch_deg must be a finite number"))
    elif pitched and pose_pitch_deg is not None and isinstance(posture, str):
        expected = pose_pitch_deg.get(posture)
        declared = spec.get("pitch_deg")
        if expected is not None and declared != expected:
            findings.append(
                _finding(
                    "pitch_mismatch",
                    f"pitch_deg {declared!r} does not match the declared map for {posture}",
                )
            )

    sha = spec.get("checkpoint_sha256")
    if sha not in (None, "") and not (isinstance(sha, str) and SHA256_RE.fullmatch(sha)):
        findings.append(_finding("bad_checkpoint_sha", "checkpoint_sha256 must be 64 hex characters"))

    seeds = spec.get("seeds")
    if "seeds" in spec:
        if not isinstance(seeds, list) or not seeds:
            findings.append(_finding("missing_seeds", "seed list must be a non-empty list"))
        elif any(type(seed) is not int or not 0 <= seed < 2**64 for seed in seeds):
            findings.append(_finding("bad_seeds", "every seed must be an unsigned 64-bit integer"))
        elif len(set(seeds)) != len(seeds):
            findings.append(_finding("duplicate_seeds", "seed list must contain distinct seeds"))
        elif min_seeds is not None and len(seeds) < min_seeds:
            findings.append(
                _finding(
                    "seed_count_below_policy",
                    f"seed list has {len(seeds)} entries; declared floor is {min_seeds}",
                )
            )

    versions = _as_mapping(spec.get("contract_versions"))
    if "contract_versions" in spec and versions is None:
        findings.append(_finding("missing_contract_version", "contract_versions must be an object"))
    elif versions is not None:
        for key in CONTRACT_VERSION_KEYS:
            value = versions.get(key)
            if not isinstance(value, str) or not value.strip():
                findings.append(
                    _finding("missing_contract_version", f"contract_versions.{key} is required")
                )

    workflow_hash = spec.get("workflow_hash")
    if workflow_hash not in (None, "") and not (
        isinstance(workflow_hash, str) and WORKFLOW_HASH_RE.fullmatch(workflow_hash)
    ):
        findings.append(_finding("bad_workflow_hash", "workflow_hash must be 8-64 hex characters"))

    lora_stack = spec.get("lora_stack")
    if "lora_stack" in spec and not isinstance(lora_stack, list):
        findings.append(_finding("bad_lora_stack", "lora_stack must be a list"))
    elif isinstance(lora_stack, list):
        for index, entry in enumerate(lora_stack):
            if not _valid_lora(entry):
                findings.append(_finding("bad_lora_stack", f"invalid lora_stack[{index}]"))

    for numeric in ("steps", "width", "height"):
        value = spec.get(numeric)
        if numeric in spec and not (type(value) is int and value > 0):
            findings.append(_finding("bad_numeric_pin", f"{numeric} must be a positive integer"))
    cfg = spec.get("cfg")
    if "cfg" in spec and not _finite_number(cfg):
        findings.append(_finding("bad_numeric_pin", "cfg must be a finite number"))

    return {
        "ok": not findings,
        "findings": findings,
        "cell_keys": cell_keys,
        "pose_pitch_deg": pose_pitch_deg,
        "min_seeds": min_seeds,
    }


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def replay_check(
    spec: dict[str, Any],
    stills: list[Path],
    *,
    checkpoint_path: Path | None = None,
) -> dict[str, Any]:
    """Compare stored still hashes. Does not render."""
    findings: list[dict[str, str]] = []
    expected = spec.get("still_ids") or spec.get("still_id")
    expected_ids = [expected] if isinstance(expected, str) else expected
    if not isinstance(expected_ids, list) or not expected_ids:
        expected_ids = []
        findings.append(_finding("missing_still_id", "run spec has no still_id or still_ids receipt"))
    elif any(not isinstance(item, str) or not SHA256_RE.fullmatch(item) for item in expected_ids):
        expected_ids = []
        findings.append(_finding("bad_still_id", "each still receipt must be a SHA-256 digest"))
    else:
        expected_ids = [item.lower() for item in expected_ids]

    if checkpoint_path is not None and not checkpoint_path.is_file():
        findings.append(
            _finding(
                "host_not_rerenderable",
                f"pinned checkpoint is absent: {checkpoint_path}",
            )
        )
    elif checkpoint_path is not None:
        pinned = spec.get("checkpoint_sha256")
        if not isinstance(pinned, str) or not SHA256_RE.fullmatch(pinned):
            findings.append(_finding("bad_checkpoint_sha", "checkpoint SHA-256 pin is invalid"))
        elif file_sha256(checkpoint_path) != pinned.lower():
            findings.append(_finding("checkpoint_hash_mismatch", "checkpoint differs from its SHA-256 pin"))

    observed: list[str] = []
    for still in stills:
        if not still.is_file():
            findings.append(_finding("replay_media_absent", f"still is absent: {still}"))
            continue
        digest = file_sha256(still)
        observed.append(digest)
        if expected_ids and digest not in expected_ids:
            findings.append(
                _finding(
                    "replay_hash_mismatch",
                    f"{still.name} SHA-256 {digest} is not in the stored still_id receipt",
                )
            )

    if expected_ids and not stills:
        findings.append(_finding("replay_media_absent", "no still files were supplied for replay-check"))

    return {"ok": not findings, "findings": findings, "observed_sha256": observed}


def _load_spec(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("run spec must be a JSON object")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    validate_p = sub.add_parser("validate", help="validate a run spec")
    validate_p.add_argument("spec")
    validate_p.add_argument("--atlas-root")
    validate_p.add_argument("--json", action="store_true")

    replay_p = sub.add_parser("replay-check", help="compare still hashes; does not render")
    replay_p.add_argument("spec")
    replay_p.add_argument("--still", action="append", default=[])
    replay_p.add_argument("--checkpoint")
    replay_p.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    spec = _load_spec(Path(args.spec))

    if args.command == "validate":
        atlas = Path(args.atlas_root) if args.atlas_root else None
        report = validate_run_spec(spec, atlas_root=atlas)
    else:
        checkpoint = Path(args.checkpoint) if args.checkpoint else None
        report = replay_check(spec, [Path(item) for item in args.still], checkpoint_path=checkpoint)

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status = "OK" if report["ok"] else "REJECT"
        print(f"{status}: {args.spec}")
        for finding in report["findings"]:
            print(f"  [{finding['code']}] {finding['message']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
