#!/usr/bin/env python3
"""Validate tracked RLY identity locks (ADR 0008, ADR 0009).

Stdlib-only. CI validates the tracked locks and schema. On a workstation the
default ``validate`` also compares the live ``rly.character.v2`` card, LoRA
SHA-256, and trusted face frames when those git-ignored files are present.

Usage:
    python scripts/rly_identity_lock.py validate
    python scripts/rly_identity_lock.py validate --all
    python scripts/rly_identity_lock.py validate --lock PATH --schema PATH
    python scripts/rly_identity_lock.py validate --live-card PATH
    python scripts/rly_identity_lock.py validate --no-workstation
    python scripts/rly_identity_lock.py census
    python scripts/rly_identity_lock.py emit --ready
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
LOCK_DIR = REPO_ROOT / "docs" / "rly"
DEFAULT_LOCK = LOCK_DIR / "aspen_identity_lock.json"
DEFAULT_SCHEMA = LOCK_DIR / "aspen_identity_lock.schema.json"
ROSTER_INDEX = LOCK_DIR / "roster_index.json"
SHELF = REPO_ROOT / "Models" / "loras" / "Krea2" / "characters" / "RLY_Thot"
from rly_active_roster import is_archived_folder  # noqa: E402
PHOTOBOARD_DIR = (
    Path(os.environ["RLY_PHOTOBOARD_DIR"])
    if os.environ.get("RLY_PHOTOBOARD_DIR")
    else REPO_ROOT.parent / ".122_Studio_Lib" / "seeds" / "photoshoot" / "boards"
)
HOUSE_RECIPE = {
    "host": None,
    "lora_strength": None,
    "clip_strength": None,
    "sampler": "euler",
    "scheduler": "simple",
    "steps": 12,
    "cfg": 1.0,
    "width": 832,
    "height": 1216,
    "seed": 42042,
}

SCHEMA_CONST = "rly.identity_lock.v1"
LIVE_CARD_SCHEMA = "rly.character.v2"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SLUG_RE = re.compile(r"^[a-z0-9_-]+$")
REVIEW_STATUSES = frozenset({"unreviewed", "reviewed"})
LOCK_REQUIRED = (
    "schema",
    "slug",
    "name",
    "trigger",
    "series",
    "lora_relpath",
    "lora_sha256",
    "author_frames",
    "trusted_frames",
    "appearance",
    "body",
    "recipe",
    "conflicts",
    "review_status",
)
FRAME_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
CONFLICT_FIELD_PATHS = {
    "eye_color": ("appearance", "eye_color"),
    "hair_color": ("appearance", "hair_color"),
    "hair_length": ("appearance", "hair_length"),
    "face_shape": ("appearance", "face_shape"),
    "bust_size_class": ("body", "bust_size_class"),
    "lora_strength": ("recipe", "lora_strength"),
    "clip_strength": ("recipe", "clip_strength"),
}
APPEARANCE_REQUIRED = (
    "hair_color",
    "hair_length",
    "eye_color",
    "skin_tone",
    "face_shape",
)
BODY_REQUIRED = (
    "body_type",
    "bust_size_class",
    "bust_shape_hang",
    "breast_status",
)
RECIPE_REQUIRED = (
    "host",
    "lora_strength",
    "clip_strength",
    "sampler",
    "scheduler",
    "steps",
    "cfg",
    "width",
    "height",
    "seed",
)
CONFLICT_REQUIRED = ("source", "field", "lock_value", "other_value")
NONEMPTY_TOP = ("slug", "name", "trigger", "series")
ASPEN_PINNED = {
    "slug": "aspen",
    "trigger": "rlyaspen",
    "appearance.hair_color": "blonde",
    "appearance.eye_color": "green",
    "body.bust_size_class": "small",
}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _lora_disk_path(lora_relpath: str) -> Path:
    return REPO_ROOT / "Models" / "loras" / Path(lora_relpath.replace("\\", "/"))


def default_live_card_path(lock: dict[str, Any]) -> Path | None:
    rel = lock.get("lora_relpath")
    if not isinstance(rel, str) or not rel.strip():
        return None
    return _lora_disk_path(rel).parent / "character.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compare_lora_hash(lock: dict[str, Any], lora_path: Path) -> list[str]:
    expected = lock.get("lora_sha256")
    actual = sha256_file(lora_path)
    if actual != expected:
        return [f"live LoRA sha256 mismatch: lock={expected!r} disk={actual!r}"]
    return []


def compare_eye_metrics(lock: dict[str, Any], metrics: dict[str, Any]) -> list[str]:
    frames = metrics.get("frames")
    if not isinstance(frames, list):
        return ["eye_metrics.frames must be an array"]
    trusted: list[str] = []
    for index, frame in enumerate(frames):
        if not isinstance(frame, dict):
            return [f"eye_metrics.frames[{index}] must be an object"]
        if frame.get("trusted") is True:
            name = frame.get("file")
            if not isinstance(name, str) or not name:
                return [f"eye_metrics.frames[{index}].file must be a non-empty string"]
            trusted.append(name)
    lock_trusted = lock.get("trusted_frames")
    if lock_trusted != trusted:
        return [
            "eye_metrics trusted_frames mismatch: "
            f"lock={lock_trusted!r} metrics={trusted!r}"
        ]
    return []


def load_default_schema() -> dict[str, Any]:
    payload = _load_json(DEFAULT_SCHEMA)
    if not isinstance(payload, dict):
        raise ValueError("default schema must be a JSON object")
    return payload


def _required_keys(schema: dict[str, Any] | None, fallback: tuple[str, ...]) -> tuple[str, ...]:
    keys = list(fallback)
    if schema is None:
        return tuple(keys)
    required = schema.get("required")
    if isinstance(required, list):
        for item in required:
            if isinstance(item, str) and item not in keys:
                keys.append(item)
    return tuple(keys)


def _nested_required(
    schema: dict[str, Any] | None,
    property_name: str,
    fallback: tuple[str, ...],
) -> tuple[str, ...]:
    if schema is None:
        return fallback
    properties = schema.get("properties")
    if not isinstance(properties, dict):
        return fallback
    nested = properties.get(property_name)
    if not isinstance(nested, dict):
        return fallback
    return _required_keys(nested, fallback)


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_bool(value: Any) -> bool:
    return isinstance(value, bool)


def _is_finite_number(value: Any) -> bool:
    if _is_bool(value) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not _is_bool(value)


def _check_nonempty_strings(
    errors: list[str],
    obj: Any,
    keys: tuple[str, ...],
    prefix: str,
) -> None:
    if not isinstance(obj, dict):
        errors.append(f"{prefix} must be an object")
        return
    for key in keys:
        if key not in obj:
            errors.append(f"{prefix}.{key} is required")
            continue
        if not _is_nonempty_str(obj[key]):
            errors.append(f"{prefix}.{key} must be a non-empty string")


def _check_frame_list(errors: list[str], value: Any, field: str) -> list[str] | None:
    if not isinstance(value, list) or not value:
        errors.append(f"{field} must be a non-empty array")
        return None
    frames: list[str] = []
    for index, item in enumerate(value):
        if not _is_nonempty_str(item):
            errors.append(f"{field}[{index}] must be a non-empty string")
            return None
        if not FRAME_NAME_RE.fullmatch(item) or ".." in item:
            errors.append(f"{field}[{index}] must be a bare file name")
            return None
        frames.append(item)
    if len(frames) != len(set(frames)):
        errors.append(f"{field} must not contain duplicates")
    return frames


def _check_lora_relpath(errors: list[str], value: Any) -> None:
    if not _is_nonempty_str(value):
        errors.append("lora_relpath must be a non-empty string")
        return
    if value != value.strip():
        errors.append("lora_relpath must not have leading or trailing whitespace")
    if "/" in value:
        errors.append("lora_relpath must use single backslashes")
    if "\\" * 2 in value:
        errors.append("lora_relpath must not contain doubled backslashes")
    if "\\" not in value:
        errors.append("lora_relpath must use single backslashes")
    parts = value.split("\\")
    if any(part in {"", ".", ".."} for part in parts):
        errors.append("lora_relpath must not contain empty or parent segments")


def _check_recipe(errors: list[str], recipe: Any, required: tuple[str, ...]) -> None:
    if not isinstance(recipe, dict):
        errors.append("recipe must be an object")
        return
    for key in required:
        if key not in recipe:
            errors.append(f"recipe.{key} is required")

    if "host" in recipe and recipe["host"] is not None:
        errors.append("recipe.host must stay null until a graded sweep writes it")

    for field in ("lora_strength", "clip_strength"):
        if field not in recipe:
            continue
        if recipe[field] is not None:
            errors.append(f"recipe.{field} must stay null until a graded sweep writes it")

    for field in ("sampler", "scheduler"):
        if field in recipe and not _is_nonempty_str(recipe[field]):
            errors.append(f"recipe.{field} must be a non-empty string")

    if "steps" in recipe:
        steps = recipe["steps"]
        if not _is_int(steps) or steps < 1:
            errors.append("recipe.steps must be an integer >= 1")

    if "cfg" in recipe:
        cfg = recipe["cfg"]
        if _is_bool(cfg) or not _is_finite_number(cfg):
            errors.append("recipe.cfg must be a finite number")

    for field in ("width", "height"):
        if field not in recipe:
            continue
        value = recipe[field]
        if not _is_int(value) or value < 64:
            errors.append(f"recipe.{field} must be an integer >= 64")

    if "seed" in recipe and not _is_int(recipe["seed"]):
        errors.append("recipe.seed must be an integer")


def _conflict_lock_value(lock: dict[str, Any], field: str) -> str | None:
    path = CONFLICT_FIELD_PATHS.get(field)
    if path is None:
        return None
    cursor: Any = lock
    for key in path:
        if not isinstance(cursor, dict) or key not in cursor:
            return None
        cursor = cursor[key]
    if cursor is None:
        return "unlocked"
    return str(cursor)


def _check_nested_keys(
    errors: list[str],
    obj: Any,
    allowed: tuple[str, ...],
    prefix: str,
) -> None:
    if not isinstance(obj, dict):
        return
    extras = sorted(key for key in obj if key not in allowed)
    if extras:
        errors.append(f"{prefix} unexpected keys: " + ", ".join(extras))


def _check_conflicts(errors: list[str], conflicts: Any, lock: dict[str, Any]) -> None:
    if not isinstance(conflicts, list):
        errors.append("conflicts must be an array")
        return
    if not conflicts:
        errors.append("conflicts must list competing recipes")
        return
    for index, entry in enumerate(conflicts):
        prefix = f"conflicts[{index}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object")
            continue
        _check_nested_keys(errors, entry, CONFLICT_REQUIRED, prefix)
        for key in CONFLICT_REQUIRED:
            if key not in entry:
                errors.append(f"{prefix}.{key} is required")
        if "source" in entry and not _is_nonempty_str(entry["source"]):
            errors.append(f"{prefix}.source must be a non-empty string")
        if "field" in entry and not _is_nonempty_str(entry["field"]):
            errors.append(f"{prefix}.field must be a non-empty string")
        for key in ("lock_value", "other_value"):
            if key in entry and not isinstance(entry[key], str):
                errors.append(f"{prefix}.{key} must be a string")
        field = entry.get("field")
        lock_value = entry.get("lock_value")
        if isinstance(field, str) and isinstance(lock_value, str):
            expected = _conflict_lock_value(lock, field)
            if expected is not None and lock_value != expected:
                errors.append(
                    f"{prefix}.lock_value must match lock {field}: "
                    f"expected {expected!r}"
                )


def validate_lock(lock: dict, schema: dict | None = None) -> list[str]:
    """Return error strings for an identity lock. Empty list means the lock is valid."""
    errors: list[str] = []
    if not isinstance(lock, dict):
        return ["lock must be a JSON object"]

    if schema is None:
        try:
            schema = load_default_schema()
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return [f"unable to load default schema: {exc}"]
    elif not isinstance(schema, dict):
        return ["schema must be a JSON object"]

    required = _required_keys(schema, LOCK_REQUIRED)
    for key in required:
        if key not in lock:
            errors.append(f"missing required key: {key}")

    schema_props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
    if "schema" in lock and lock["schema"] != SCHEMA_CONST:
        errors.append(f"schema must be {SCHEMA_CONST}")

    for key in NONEMPTY_TOP:
        if key in lock and not _is_nonempty_str(lock[key]):
            errors.append(f"{key} must be a non-empty string")

    if "lora_relpath" in lock:
        _check_lora_relpath(errors, lock["lora_relpath"])

    if "lora_sha256" in lock:
        digest = lock["lora_sha256"]
        if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
            errors.append("lora_sha256 must be 64 lowercase hex characters")

    author_frames = None
    if "author_frames" in lock:
        author_frames = _check_frame_list(errors, lock["author_frames"], "author_frames")

    if "trusted_frames" in lock:
        trusted = _check_frame_list(errors, lock["trusted_frames"], "trusted_frames")
        if trusted is not None:
            if author_frames is not None:
                author_set = set(author_frames)
                missing = [frame for frame in trusted if frame not in author_set]
                if missing:
                    errors.append(
                        "trusted_frames must be a subset of author_frames: "
                        + ", ".join(missing)
                    )

    appearance_required = _nested_required(schema, "appearance", APPEARANCE_REQUIRED)
    if "appearance" in lock:
        _check_nonempty_strings(errors, lock["appearance"], appearance_required, "appearance")
        _check_nested_keys(errors, lock["appearance"], appearance_required, "appearance")

    body_required = _nested_required(schema, "body", BODY_REQUIRED)
    if "body" in lock:
        _check_nonempty_strings(errors, lock["body"], body_required, "body")
        _check_nested_keys(errors, lock["body"], body_required, "body")

    recipe_required = _nested_required(schema, "recipe", RECIPE_REQUIRED)
    if "recipe" in lock:
        _check_recipe(errors, lock["recipe"], recipe_required)
        _check_nested_keys(errors, lock["recipe"], recipe_required, "recipe")

    if "conflicts" in lock:
        _check_conflicts(errors, lock["conflicts"], lock)

    if "review_status" in lock and lock["review_status"] not in REVIEW_STATUSES:
        errors.append("review_status must be unreviewed or reviewed")

    if lock.get("slug") == "aspen":
        pinned = {
            "slug": lock.get("slug"),
            "trigger": lock.get("trigger"),
            "appearance.hair_color": (lock.get("appearance") or {}).get("hair_color")
            if isinstance(lock.get("appearance"), dict)
            else None,
            "appearance.eye_color": (lock.get("appearance") or {}).get("eye_color")
            if isinstance(lock.get("appearance"), dict)
            else None,
            "body.bust_size_class": (lock.get("body") or {}).get("bust_size_class")
            if isinstance(lock.get("body"), dict)
            else None,
        }
        for key, expected in ASPEN_PINNED.items():
            if pinned.get(key) != expected:
                errors.append(f"Aspen lock {key} must be {expected!r}")

    if schema.get("additionalProperties") is False:
        allowed = set(required)
        if isinstance(schema_props, dict):
            allowed.update(schema_props)
        extras = sorted(key for key in lock if key not in allowed)
        if extras:
            errors.append("unexpected keys: " + ", ".join(extras))

    return errors


def _card_appearance(card: dict[str, Any]) -> dict[str, Any]:
    physical = card.get("physical")
    if not isinstance(physical, dict):
        return {}
    appearance = physical.get("appearance")
    return appearance if isinstance(appearance, dict) else {}


def compare_live_card(lock: dict, card: dict) -> list[str]:
    """Compare lock identity fields against a live rly.character.v2 card."""
    errors: list[str] = []
    if not isinstance(card, dict):
        return ["live card must be a JSON object"]
    if card.get("schema") != LIVE_CARD_SCHEMA:
        errors.append(f"live card schema must be {LIVE_CARD_SCHEMA}")

    pairs = (
        ("slug", lock.get("slug"), card.get("slug")),
        ("name", lock.get("name"), card.get("name")),
        ("trigger", lock.get("trigger"), card.get("trigger")),
    )
    for field, lock_value, card_value in pairs:
        if lock_value != card_value:
            errors.append(
                f"live card {field} mismatch: lock={lock_value!r} card={card_value!r}"
            )

    identity = card.get("identity") if isinstance(card.get("identity"), dict) else {}
    if lock.get("series") != identity.get("series"):
        errors.append(
            "live card series mismatch: "
            f"lock={lock.get('series')!r} card={identity.get('series')!r}"
        )

    civitai = card.get("civitai") if isinstance(card.get("civitai"), dict) else {}
    card_sha = civitai.get("sha256")
    if lock.get("lora_sha256") != card_sha:
        errors.append(
            f"live card lora sha256 mismatch: lock={lock.get('lora_sha256')!r} card={card_sha!r}"
        )

    card_lora = card.get("lora")
    lock_lora = lock.get("lora_relpath")
    if isinstance(lock_lora, str):
        expected_lora = lock_lora.rsplit("\\", 1)[-1]
        if (
            not isinstance(card_lora, str)
            or not card_lora
            or "/" in card_lora
            or "\\" in card_lora
            or card_lora != expected_lora
        ):
            errors.append(
                f"live card lora mismatch: lock={lock_lora!r} card={card_lora!r}"
            )

    appearance = lock.get("appearance") if isinstance(lock.get("appearance"), dict) else {}
    body = lock.get("body") if isinstance(lock.get("body"), dict) else {}
    card_appearance = _card_appearance(card)

    for field in ("hair_color", "hair_length", "eye_color", "skin_tone"):
        lock_value = appearance.get(field)
        card_value = card_appearance.get(field)
        if lock_value != card_value:
            errors.append(
                f"live card appearance.{field} mismatch: lock={lock_value!r} card={card_value!r}"
            )

    body_pairs = (
        ("body_type", body.get("body_type"), card_appearance.get("body_type_reported")),
        ("bust_size_class", body.get("bust_size_class"), card_appearance.get("bust_size_class")),
        ("bust_shape_hang", body.get("bust_shape_hang"), card_appearance.get("bust_shape_hang")),
        ("breast_status", body.get("breast_status"), card_appearance.get("breast_status_reported")),
    )
    for field, lock_value, card_value in body_pairs:
        if lock_value != card_value:
            errors.append(
                f"live card body.{field} mismatch: lock={lock_value!r} card={card_value!r}"
            )

    face = card.get("face") if isinstance(card.get("face"), dict) else {}
    qualitative = face.get("vlm_qualitative") if isinstance(face.get("vlm_qualitative"), dict) else {}
    if appearance.get("face_shape") != qualitative.get("face_shape"):
        errors.append(
            "live card face_shape mismatch: "
            f"lock={appearance.get('face_shape')!r} card={qualitative.get('face_shape')!r}"
        )
    trusted_count = face.get("trusted_frames")
    lock_trusted = lock.get("trusted_frames")
    if isinstance(lock_trusted, list) and trusted_count != len(lock_trusted):
        errors.append(
            "live card trusted_frames mismatch: "
            f"lock={len(lock_trusted)!r} card={trusted_count!r}"
        )

    physical = card.get("physical") if isinstance(card.get("physical"), dict) else {}
    provenance = physical.get("provenance") if isinstance(physical.get("provenance"), dict) else {}
    card_frames = provenance.get("author_frames")
    lock_frames = lock.get("author_frames")
    if lock_frames != card_frames:
        if not (
            isinstance(lock_frames, list)
            and isinstance(card_frames, list)
            and set(card_frames).issubset(set(lock_frames))
        ):
            errors.append("live card author_frames mismatch")
    if lock.get("review_status") != provenance.get("review_status"):
        errors.append(
            "live card review_status mismatch: "
            f"lock={lock.get('review_status')!r} card={provenance.get('review_status')!r}"
        )
    return errors


def lock_path_for_slug(slug: str) -> Path:
    if not isinstance(slug, str) or not SLUG_RE.fullmatch(slug):
        raise ValueError(f"invalid slug: {slug!r}")
    return LOCK_DIR / f"{slug}_identity_lock.json"


def iter_lock_paths() -> list[Path]:
    return sorted(LOCK_DIR.glob("*_identity_lock.json"))


def _trusted_from_metrics(metrics: dict[str, Any] | None) -> list[str]:
    if not isinstance(metrics, dict):
        return []
    frames = metrics.get("frames")
    if not isinstance(frames, list):
        return []
    trusted: list[str] = []
    for frame in frames:
        if isinstance(frame, dict) and frame.get("trusted") is True and isinstance(frame.get("file"), str):
            trusted.append(frame["file"])
    return trusted


def census_folder(folder: Path) -> dict[str, Any]:
    card = _load_json(folder / "character.json") if (folder / "character.json").is_file() else {}
    if not isinstance(card, dict):
        card = {}
    metrics = _load_json(folder / "eye_metrics.json") if (folder / "eye_metrics.json").is_file() else {}
    if not isinstance(metrics, dict):
        metrics = {}
    author_dir = folder / "author"
    author_files = sorted(path.name for path in author_dir.glob("*.jpg")) if author_dir.is_dir() else []
    appearance = _card_appearance(card)
    face = card.get("face") if isinstance(card.get("face"), dict) else {}
    qualitative = face.get("vlm_qualitative") if isinstance(face.get("vlm_qualitative"), dict) else {}
    civitai = card.get("civitai") if isinstance(card.get("civitai"), dict) else {}
    trusted = _trusted_from_metrics(metrics)
    blockers: list[str] = []
    if card.get("schema") != LIVE_CARD_SCHEMA:
        blockers.append("schema")
    if not all(isinstance(card.get(key), str) and str(card.get(key)).strip() for key in ("slug", "name", "trigger")):
        blockers.append("identity")
    digest = civitai.get("sha256")
    if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
        blockers.append("sha256")
    if not author_files:
        blockers.append("author_frames")
    if not trusted:
        blockers.append("trusted_frames")
    if any(not appearance.get(key) for key in ("hair_color", "hair_length", "eye_color", "skin_tone")):
        blockers.append("appearance")
    if not qualitative.get("face_shape"):
        blockers.append("face_shape")
    if any(
        not appearance.get(src)
        for src in ("body_type_reported", "bust_size_class", "bust_shape_hang", "breast_status_reported")
    ):
        blockers.append("body")
    lora_name = card.get("lora")
    if not isinstance(lora_name, str) or not (folder / lora_name).is_file():
        blockers.append("lora_file")
    identity = card.get("identity") if isinstance(card.get("identity"), dict) else {}
    if not identity.get("series"):
        blockers.append("series")
    return {
        "folder": folder.name,
        "slug": card.get("slug"),
        "ready": not blockers,
        "blockers": blockers,
        "trusted_frames": trusted,
        "author_frames": author_files,
    }


def census_roster(shelf: Path | None = None) -> list[dict[str, Any]]:
    root = shelf or SHELF
    if not root.is_dir():
        return []
    return [
        census_folder(path)
        for path in sorted(root.iterdir())
        if path.is_dir() and not is_archived_folder(path.name)
    ]


def _conflict(source: str, field: str, lock_value: str, other_value: str) -> dict[str, str]:
    return {
        "source": source,
        "field": field,
        "lock_value": lock_value,
        "other_value": other_value,
    }


def build_lock_from_card(folder: Path) -> dict[str, Any]:
    """Build a tracked lock from a complete live card. Raises ValueError if blocked."""
    row = census_folder(folder)
    if not row["ready"]:
        raise ValueError(f"{folder.name} is not lock-ready: {', '.join(row['blockers'])}")
    card = _load_json(folder / "character.json")
    metrics = _load_json(folder / "eye_metrics.json")
    if not isinstance(card, dict) or not isinstance(metrics, dict):
        raise ValueError(f"{folder.name} card or eye_metrics is not an object")
    appearance = _card_appearance(card)
    physical = card.get("physical") if isinstance(card.get("physical"), dict) else {}
    provenance = physical.get("provenance") if isinstance(physical.get("provenance"), dict) else {}
    face = card.get("face") if isinstance(card.get("face"), dict) else {}
    qualitative = face.get("vlm_qualitative") if isinstance(face.get("vlm_qualitative"), dict) else {}
    identity = card.get("identity") if isinstance(card.get("identity"), dict) else {}
    civitai = card.get("civitai") if isinstance(card.get("civitai"), dict) else {}
    veil = card.get("veil") if isinstance(card.get("veil"), dict) else {}
    # Disk author plates are the ground truth. Card provenance may list only the
    # VLM-inspected subset, which can omit trusted frames.
    author_frames = list(row["author_frames"])
    trusted = _trusted_from_metrics(metrics)
    lora_name = str(card["lora"])
    lock: dict[str, Any] = {
        "schema": SCHEMA_CONST,
        "slug": card["slug"],
        "name": card["name"],
        "trigger": card["trigger"],
        "series": identity["series"],
        "lora_relpath": f"Krea2\\characters\\RLY_Thot\\{folder.name}\\{lora_name}",
        "lora_sha256": civitai["sha256"],
        "author_frames": [str(name) for name in author_frames],
        "trusted_frames": trusted,
        "appearance": {
            "hair_color": appearance["hair_color"],
            "hair_length": appearance["hair_length"],
            "eye_color": appearance["eye_color"],
            "skin_tone": appearance["skin_tone"],
            "face_shape": qualitative["face_shape"],
        },
        "body": {
            "body_type": appearance["body_type_reported"],
            "bust_size_class": appearance["bust_size_class"],
            "bust_shape_hang": appearance["bust_shape_hang"],
            "breast_status": appearance["breast_status_reported"],
        },
        "recipe": dict(HOUSE_RECIPE),
        "conflicts": [],
        "review_status": provenance.get("review_status")
        if provenance.get("review_status") in REVIEW_STATUSES
        else "unreviewed",
    }
    conflicts: list[dict[str, str]] = []
    bounds = veil.get("lora_strength_bounds")
    if isinstance(bounds, list) and len(bounds) == 2:
        conflicts.append(
            _conflict(
                f"Models\\loras\\Krea2\\characters\\RLY_Thot\\{folder.name}\\character.json#veil.lora_strength_bounds",
                "lora_strength",
                "unlocked",
                f"{bounds[0]}-{bounds[1]}",
            )
        )
    conflicts.append(
        _conflict(
            f"Civitai model {civitai.get('model_id')} version {civitai.get('version_id')}",
            "lora_strength",
            "unlocked",
            "1.0",
        )
    )
    board = PHOTOBOARD_DIR / f"{card['slug']}.json"
    if board.is_file():
        try:
            board_payload = _load_json(board)
        except (OSError, json.JSONDecodeError):
            board_payload = None
        if isinstance(board_payload, dict):
            board_appearance = (
                board_payload.get("appearance") if isinstance(board_payload.get("appearance"), dict) else {}
            )
            source = str(board)
            if isinstance(board_appearance.get("eyes"), str):
                conflicts.append(
                    _conflict(source, "eye_color", str(lock["appearance"]["eye_color"]), board_appearance["eyes"])
                )
            if isinstance(board_appearance.get("hair"), str):
                conflicts.append(
                    _conflict(source, "hair_color", str(lock["appearance"]["hair_color"]), board_appearance["hair"])
                )
            if isinstance(board_appearance.get("face"), str):
                conflicts.append(
                    _conflict(source, "face_shape", str(lock["appearance"]["face_shape"]), board_appearance["face"])
                )
            if isinstance(board_payload.get("body"), str):
                conflicts.append(
                    _conflict(
                        source,
                        "bust_size_class",
                        str(lock["body"]["bust_size_class"]),
                        board_payload["body"],
                    )
                )
            lora = board_payload.get("lora") if isinstance(board_payload.get("lora"), dict) else {}
            strength = lora.get("strength_model", lora.get("strength"))
            if strength is not None:
                conflicts.append(_conflict(source, "lora_strength", "unlocked", str(strength)))
    if card["slug"] == "aspen":
        conflicts.append(
            _conflict(
                "house Aurora hang sentence",
                "bust_size_class",
                "small",
                "natural breasts rest heavy, wider than they are tall",
            )
        )
    lock["conflicts"] = conflicts
    return lock


def write_roster_index(rows: list[dict[str, Any]]) -> None:
    payload = {
        "schema": "rly.roster_index.v1",
        "measured": "2026-12-21",
        "shelf": "Models\\loras\\Krea2\\characters\\RLY_Thot",
        "ready": [row["slug"] for row in rows if row["ready"]],
        "blocked": [
            {"folder": row["folder"], "slug": row["slug"], "blockers": row["blockers"]}
            for row in rows
            if not row["ready"]
        ],
    }
    ROSTER_INDEX.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def emit_ready_locks(*, overwrite_aspen: bool = False) -> tuple[int, list[str]]:
    rows = census_roster()
    written = 0
    errors: list[str] = []
    for row in rows:
        if not row["ready"]:
            continue
        slug = row["slug"]
        if not isinstance(slug, str):
            errors.append(f"{row['folder']} has no slug")
            continue
        path = lock_path_for_slug(slug)
        if slug == "aspen" and path.is_file() and not overwrite_aspen:
            continue
        try:
            lock = build_lock_from_card(SHELF / row["folder"])
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            errors.append(f"{slug}: {exc}")
            continue
        path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
        written += 1
    write_roster_index(rows)
    return written, errors


def validate_lock_file(
    lock_path: Path,
    schema_path: Path,
    *,
    live_card: Path | None,
    workstation: bool,
) -> tuple[list[str], list[str]]:
    notes: list[str] = []
    errors: list[str] = []
    try:
        lock_payload = _load_json(lock_path)
    except (OSError, json.JSONDecodeError) as exc:
        return [f"unable to load lock: {exc}"], notes
    try:
        schema_payload = _load_json(schema_path)
    except (OSError, json.JSONDecodeError) as exc:
        return [f"unable to load schema: {exc}"], notes
    if not isinstance(lock_payload, dict):
        return ["lock must be a JSON object"], notes
    if not isinstance(schema_payload, dict):
        return ["schema must be a JSON object"], notes
    errors.extend(validate_lock(lock_payload, schema_payload))

    live_card_path = live_card
    if live_card_path is None and workstation:
        candidate = default_live_card_path(lock_payload)
        if candidate is not None and candidate.is_file():
            live_card_path = candidate
            notes.append(f"workstation live card: {live_card_path}")
        else:
            notes.append("live compare skipped: live card not on this machine")
    elif live_card_path is None:
        notes.append("live compare skipped: workstation checks disabled")

    if live_card_path is not None:
        if not live_card_path.is_file():
            errors.append(f"live card path is missing: {live_card_path}")
        else:
            try:
                card_payload = _load_json(live_card_path)
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"unable to load live card: {exc}")
            else:
                if not isinstance(card_payload, dict):
                    errors.append("live card must be a JSON object")
                else:
                    errors.extend(compare_live_card(lock_payload, card_payload))
            metrics_path = live_card_path.parent / "eye_metrics.json"
            if metrics_path.is_file():
                try:
                    metrics_payload = _load_json(metrics_path)
                except (OSError, json.JSONDecodeError) as exc:
                    errors.append(f"unable to load eye_metrics: {exc}")
                else:
                    if isinstance(metrics_payload, dict):
                        errors.extend(compare_eye_metrics(lock_payload, metrics_payload))
                    else:
                        errors.append("eye_metrics must be a JSON object")

    if workstation:
        rel = lock_payload.get("lora_relpath")
        if isinstance(rel, str) and rel.strip():
            lora_path = _lora_disk_path(rel)
            if lora_path.is_file():
                notes.append(f"workstation LoRA hash: {lora_path}")
                errors.extend(compare_lora_hash(lock_payload, lora_path))
            else:
                notes.append("LoRA hash skipped: weight not on this machine")
    return errors, notes


def _print_findings(path: Path, errors: list[str], notes: list[str] | None = None) -> None:
    status = "OK" if not errors else "REJECT"
    print(f"{status}: {path}")
    for note in notes or []:
        print(f"  {note}")
    for error in errors:
        print(f"  {error}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    validate_p = sub.add_parser("validate", help="validate tracked identity locks")
    validate_p.add_argument("--lock", type=Path, default=None)
    validate_p.add_argument("--schema", type=Path, default=None)
    validate_p.add_argument("--live-card", type=Path, default=None)
    validate_p.add_argument("--all", action="store_true", help="validate every docs/rly/*_identity_lock.json")
    validate_p.add_argument(
        "--no-workstation",
        action="store_true",
        help="skip live card, LoRA hash, and eye_metrics checks",
    )
    sub.add_parser("census", help="print lock-readiness for the live RLY shelf")
    emit_p = sub.add_parser("emit", help="write locks from complete live cards")
    emit_p.add_argument("--ready", action="store_true", help="emit every lock-ready slug except existing Aspen")
    args = parser.parse_args(argv)

    if args.command == "census":
        rows = census_roster()
        if not rows:
            print("REJECT: live RLY shelf is not on this machine")
            return 1
        ready = [row for row in rows if row["ready"]]
        print(f"folders {len(rows)} ready {len(ready)} blocked {len(rows) - len(ready)}")
        for row in rows:
            if row["ready"]:
                print(f"READY {row['slug']}")
            else:
                print(f"BLOCK {row['folder']}: {','.join(row['blockers'])}")
        return 0

    if args.command == "emit":
        if not args.ready:
            print("REJECT: emit requires --ready")
            return 1
        written, errors = emit_ready_locks()
        print(f"wrote {written} lock(s); index {ROSTER_INDEX}")
        for error in errors:
            print(f"  {error}")
        return 1 if errors else 0

    schema_path = args.schema if args.schema is not None else DEFAULT_SCHEMA
    workstation = not args.no_workstation
    if args.all:
        paths = iter_lock_paths()
        if not paths:
            print("REJECT: no tracked identity locks")
            return 1
        failed = 0
        for lock_path in paths:
            errors, notes = validate_lock_file(
                lock_path,
                schema_path,
                live_card=None,
                workstation=workstation,
            )
            _print_findings(lock_path, errors, notes)
            if errors:
                failed += 1
        print(f"{'OK' if failed == 0 else 'REJECT'}: {len(paths) - failed}/{len(paths)} locks")
        return 1 if failed else 0

    lock_path = args.lock if args.lock is not None else DEFAULT_LOCK
    errors, notes = validate_lock_file(
        lock_path,
        schema_path,
        live_card=args.live_card,
        workstation=workstation,
    )
    _print_findings(lock_path, errors, notes)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
