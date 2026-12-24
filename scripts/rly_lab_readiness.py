#!/usr/bin/env python3
"""CPU-only readiness checks for the RLY Krea2 author A/B lab (ADR 0049).

Provides manifest validation, 1024px-normalized image quality metrics,
prompt-arm text hygiene checks, and the ``rly.lab_eval.v1`` JSONL export.
Pure stdlib at import time; PIL, numpy and cv2 are imported lazily by the
image functions only. No GPU, network, ComfyUI, or LM Studio calls.

Image normalization (ADR 0046): every image is rescaled so its long edge
equals ``max_edge`` (default 1024) with LANCZOS, whether that means
downscaling or upscaling, matching the 978px-still benchmark convention.
``spec_clip_pct`` is the percentage of grayscale pixels at or above
``spec_threshold`` (default 250).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import unicodedata
from typing import Any, Sequence
from urllib.parse import unquote

try:
    from rly_author_corpus import (
        FTYP_VIDEO_BRANDS,
        MAX_IMAGE_FILE_BYTES,
        MAX_IMAGE_PIXELS_LIMIT,
        MAX_JSON_FIELD_BYTES,
        _HEADROOM_RE,
        _HEX_COLOR_RE,
        _compute_prompt_features,
        _is_contained,
        _read_bounded_json_file,
        _safe_json_loads,
        _write_sidecar_atomic,
    )
except ImportError:  # run as a script from outside scripts/
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from rly_author_corpus import (  # noqa: E402
        FTYP_VIDEO_BRANDS,
        MAX_IMAGE_FILE_BYTES,
        MAX_IMAGE_PIXELS_LIMIT,
        MAX_JSON_FIELD_BYTES,
        _HEADROOM_RE,
        _HEX_COLOR_RE,
        _compute_prompt_features,
        _is_contained,
        _read_bounded_json_file,
        _safe_json_loads,
        _write_sidecar_atomic,
    )

try:
    import rly_cast_paths as cast_paths
except ImportError:  # run as a script from outside scripts/
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import rly_cast_paths as cast_paths  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
_LIVE_REPO_ROOT = Path(__file__).resolve().parent.parent
EXPECTED_SCHEMA = "rly.lab_krea2_author_ab.v1"
REQUIRED_KEYS = (
    "fences",
    "controls",
    "prompt_arms_adr_0045",
    "resolution_arms_adr_0046",
    "sampler_arms_adr_0047",
    "evaluation_gates",
    "challenger_weights_adr_0048",
)
EXPECTED_FENCES = {
    "gpu_auto_run": False,
    "modify_model_hosts": False,
    "modify_prompt_alignments": False,
    "delete_existing_weights": False,
    "allow_1p5x_bilinear_upscale": False,
    "require_true_strength_zero_base": True,
}
EXCLUDED_SLUGS = frozenset({"eliza_ibarra", "georgia_metart", "ines_cudna"})
_SLUG_CHARS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789_")
_HEX_CHARS = frozenset("0123456789abcdef")
ARCHIVE_REL = Path("docs") / "rly" / "archive" / "under_21" / "roster.json"
LAB_EVAL_SCHEMA = "rly.lab_eval.v1"
IDENTITY_EVAL_SCHEMA = "rly.identity_eval.v1"
_COS_LIMIT = 1.0 + 1e-6
IDENTITY_FIELD_RANGES = {
    "cos_auth": (-_COS_LIMIT, _COS_LIMIT),
    "cos_auth_max": (-_COS_LIMIT, _COS_LIMIT),
    "cos_base": (-_COS_LIMIT, _COS_LIMIT),
    "mae_base": (0, 255),
}
# Word-boundary contamination lints (P1). Longest moisture phrases first so
# ``wet-slick`` / ``wet look`` occupy their span before bare ``wet`` / ``slick``.
# Separators ``-``, ``_``, and space are interchangeable; inflections fold to
# the canonical issue name (``slicked`` → ``slick``, ``glisten`` → ``glistening``).
_SEP = r"[-_ ]?"
_MOISTURE_TOKEN_RES = (
    ("wet-slick", re.compile(rf"(?<!\w)wet{_SEP}slick(?!\w)", re.IGNORECASE)),
    ("wet look", re.compile(rf"(?<!\w)wet{_SEP}look(?!\w)", re.IGNORECASE)),
    ("wet", re.compile(r"(?<!\w)wet(?!\w)", re.IGNORECASE)),
    ("glistening", re.compile(r"(?<!\w)glisten(?:ing|s|ed)?(?!\w)", re.IGNORECASE)),
    ("oiled", re.compile(r"(?<!\w)oiled(?!\w)", re.IGNORECASE)),
    ("slick", re.compile(r"(?<!\w)slick(?:ed|ing|s)?(?!\w)", re.IGNORECASE)),
)
_HAIR_MOTION_TOKEN_RES = (
    ("windblown", re.compile(rf"(?<!\w)wind{_SEP}blown(?!\w)", re.IGNORECASE)),
    ("flyaway", re.compile(rf"(?<!\w)fly{_SEP}away(?!\w)", re.IGNORECASE)),
)
_TEARDROP_RE = re.compile(rf"(?<!\w)tear{_SEP}drop(?!\w)", re.IGNORECASE)
KREA2_TEARDROP_SCENE_CLASSES = frozenset(
    {
        "editorial_clothed_studio",
        "editorial_clothed_white_wall",
        "glam_chrome_neon",
        "hang_sheet_bare",
        "side_profile",
        "krea2_bust_lab",
        "krea2_author_lab",
    }
)
# Explicit scene escapes only. Undeclared strings such as ``studio_dry`` stay forbidden.
TEARDROP_ALLOW_SCENE_CLASSES = frozenset({"non_krea2_legacy", "allow_teardrop"})
# Common Cyrillic/Greek Latin lookalikes. Applied only to the forbid-scan copy.
_CONFUSABLES = str.maketrans(
    {
        "А": "A",
        "В": "B",
        "Е": "E",
        "К": "K",
        "М": "M",
        "Н": "H",
        "О": "O",
        "Р": "P",
        "С": "C",
        "Т": "T",
        "У": "Y",
        "Х": "X",
        "а": "a",
        "е": "e",
        "о": "o",
        "р": "p",
        "с": "c",
        "у": "y",
        "х": "x",
        "і": "i",
        "І": "I",
        "ѕ": "s",
        "Ѕ": "S",
        "ј": "j",
        "Ј": "J",
        "һ": "h",
        "ԁ": "d",
        "ԛ": "q",
        "ԝ": "w",
        "Α": "A",
        "Β": "B",
        "Ε": "E",
        "Ζ": "Z",
        "Η": "H",
        "Ι": "I",
        "Κ": "K",
        "Μ": "M",
        "Ν": "N",
        "Ο": "O",
        "Ρ": "P",
        "Τ": "T",
        "Υ": "Y",
        "Χ": "X",
        "α": "a",
        "ε": "e",
        "ι": "i",
        "κ": "k",
        "ν": "v",
        "ο": "o",
        "ρ": "p",
        "τ": "t",
        "υ": "u",
        "χ": "x",
    }
)
SPEC_CLIP_ADVISORY_SCENE_CLASSES = frozenset(
    {"editorial_clothed_white_wall", "glam_chrome_neon"}
)


def _strict_bool(value: Any, expected: bool) -> bool:
    return type(value) is bool and value is expected


def _strict_pos_int(value: Any) -> bool:
    return type(value) is int and value > 0


def _is_safe_slug(value: Any) -> bool:
    return (
        isinstance(value, str)
        and bool(value)
        and value == value.lower()
        and all(ch in _SLUG_CHARS for ch in value)
        and not value.startswith("_")
        and not value.endswith("_")
    )


def _is_live_checkout(repo_root: Path) -> bool:
    try:
        return Path(repo_root).resolve() == _LIVE_REPO_ROOT.resolve()
    except (OSError, RuntimeError, ValueError):
        return False


def _archive_roster_path(repo_root: Path) -> Path:
    """Resolve the under-21 source for a live checkout or a fixture root.

    An explicitly supplied fixture ``repo_root`` always reads
    ``<repo_root>/docs/rly/archive/under_21/roster.json``. The live checkout
    routes through ``rly_cast_paths`` so a configured ``VEIL_RLY_ROOT`` can
    use the clean-clone exclusion registry or the Veil archive roster.
    """
    root = Path(repo_root)
    if _is_live_checkout(root):
        return cast_paths.under21_exclusion_path()
    return root / ARCHIVE_REL


def _archive_containment_root(repo_root: Path) -> Path:
    root = Path(repo_root)
    if _is_live_checkout(root):
        veil = cast_paths.veil_rly_root()
        if veil is not None:
            return veil
        return _LIVE_REPO_ROOT
    return root


def _archived_slugs(repo_root: Path) -> set[str] | None:
    """Return archived slugs, or None when archive is missing/invalid.

    None covers both a missing roster and an existing-but-invalid roster;
    callers that need to distinguish them should check roster existence.
    Any malformed content in an existing roster returns None (fail-closed)
    rather than an empty set.

    A live checkout (no custom fixture ``repo_root``) reads through
    ``cast_paths.archived_under_21_slugs()`` so the 4-slug static floor,
    empty-list rejection, and strict slug checks apply identically to the
    excluded registry and the archive roster. Fixture roots keep parsing
    ``<repo_root>/docs/rly/archive/under_21/roster.json``.
    """
    root = Path(repo_root)
    if _is_live_checkout(root):
        try:
            return set(cast_paths.archived_under_21_slugs())
        except (cast_paths.CastPathError, ValueError, OSError, json.JSONDecodeError):
            return None
    roster_path = _archive_roster_path(root)
    if not roster_path.is_file():
        return None
    if not _is_contained(roster_path, _archive_containment_root(root).resolve()):
        return None
    # Size/shape gate stays on the corpus reader so export-eval's
    # MAX_JSON_FIELD_BYTES monkeypatch still hits the stills manifest first.
    if not isinstance(_read_bounded_json_file(roster_path), dict):
        return None
    # Strict parse: duplicate keys (e.g. {"slugs":["winnie"],"slugs":[]})
    # must fail closed rather than last-key-wins into an empty archive.
    try:
        raw = roster_path.read_bytes()
        data = json.loads(
            raw.decode("utf-8-sig"),
            parse_constant=_reject_json_constant,
            parse_float=_finite_json_float,
            object_pairs_hook=_reject_duplicate_keys,
        )
    except (OSError, ValueError, RecursionError, UnicodeError):
        return None
    if not isinstance(data, dict):
        return None
    recognized = ("slugs", "archived_slugs", "roster", "characters")
    present = [key for key in recognized if key in data]
    if not present:
        return None
    slugs: set[str] = set()
    for key in present:
        entries = data.get(key)
        if not isinstance(entries, list):
            return None
        for entry in entries:
            if isinstance(entry, str):
                if not entry.strip():
                    return None
                slugs.add(entry.strip().lower())
            elif isinstance(entry, dict):
                matched = False
                for field in ("slug", "name", "id"):
                    val = entry.get(field)
                    if isinstance(val, str) and val.strip():
                        slugs.add(val.strip().lower())
                        matched = True
                        break
                if not matched:
                    return None
            else:
                return None
    return slugs


def validate_lab_manifest(
    manifest_path: Path,
    *,
    repo_root: Path | None = None,
    check_archive: bool = True,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    counts: dict[str, int] = {}
    anchor_slugs: list[str] = []

    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    manifest_path = Path(manifest_path)
    data = _read_bounded_json_file(manifest_path)
    if data is None:
        return {
            "ok": False,
            "errors": ["manifest unreadable, oversized, or invalid/non-finite JSON"],
            "warnings": warnings,
            "counts": counts,
            "anchor_slugs": anchor_slugs,
        }

    if data.get("schema") != EXPECTED_SCHEMA:
        errors.append(f"schema must be {EXPECTED_SCHEMA!r}")
    for key in REQUIRED_KEYS:
        if key not in data:
            errors.append(f"missing required key: {key}")

    fences = data.get("fences")
    if not isinstance(fences, dict):
        errors.append("fences must be an object")
    else:
        if set(fences) != set(EXPECTED_FENCES):
            unexpected = sorted(set(fences) - set(EXPECTED_FENCES))
            missing_f = sorted(set(EXPECTED_FENCES) - set(fences))
            if unexpected:
                errors.append(f"fences has unexpected keys: {unexpected}")
            if missing_f:
                errors.append(f"fences missing keys: {missing_f}")
        for name, expected in EXPECTED_FENCES.items():
            if not _strict_bool(fences.get(name), expected):
                errors.append(f"fences.{name} must be {expected} (strict bool)")

    controls = data.get("controls")
    if not isinstance(controls, dict):
        errors.append("controls must be an object")
    else:
        raw_slugs = controls.get("anchor_slugs")
        if not isinstance(raw_slugs, list) or not raw_slugs:
            errors.append("controls.anchor_slugs must be a non-empty list")
        else:
            archived: set[str] | None = None
            if check_archive:
                archived = _archived_slugs(root)
                if archived is None:
                    if _archive_roster_path(root).is_file():
                        errors.append(
                            "under-21 archive roster is unreadable or invalid; archive check failed"
                        )
                    else:
                        warnings.append("under-21 archive roster not found; archive check skipped")
            seen_anchor: set[str] = set()
            for slug in raw_slugs:
                if not _is_safe_slug(slug):
                    errors.append(f"controls.anchor_slugs entry is not a safe slug: {slug!r}")
                    continue
                if slug in seen_anchor:
                    errors.append(f"controls.anchor_slugs contains duplicate slug: {slug}")
                else:
                    seen_anchor.add(slug)
                anchor_slugs.append(slug)
                if slug in EXCLUDED_SLUGS:
                    errors.append(f"controls.anchor_slugs contains excluded slug: {slug}")
                if archived is not None and slug in archived:
                    errors.append(f"controls.anchor_slugs contains archived under-21 slug: {slug}")
    counts["anchor_slugs"] = len(anchor_slugs)

    for key in ("prompt_arms_adr_0045", "evaluation_gates"):
        val = data.get(key)
        if key.endswith("gates"):
            if not isinstance(val, dict):
                errors.append(f"{key} must be an object")
            counts[key] = len(val) if isinstance(val, dict) else 0
        else:
            if not isinstance(val, list) or not val:
                errors.append(f"{key} must be a non-empty list")
            counts[key] = len(val) if isinstance(val, list) else 0

    res_arms = data.get("resolution_arms_adr_0046")
    if not isinstance(res_arms, list) or not res_arms:
        errors.append("resolution_arms_adr_0046 must be a non-empty list")
        counts["resolution_arms_adr_0046"] = 0
    else:
        counts["resolution_arms_adr_0046"] = len(res_arms)
        seen_ids: set[str] = set()
        for arm in res_arms:
            if not isinstance(arm, dict):
                errors.append("resolution arm must be an object")
                continue
            arm_id = arm.get("id")
            if not isinstance(arm_id, str) or not arm_id:
                errors.append("resolution arm missing id")
            elif arm_id in seen_ids:
                errors.append(f"duplicate resolution arm id: {arm_id}")
            else:
                seen_ids.add(arm_id)
            for dim in ("width", "height"):
                val = arm.get(dim)
                if not _strict_pos_int(val) or val % 8 != 0:
                    errors.append(f"resolution arm {arm_id!r} {dim} must be a positive int divisible by 8")

    sampler_arms = data.get("sampler_arms_adr_0047")
    if not isinstance(sampler_arms, list) or not sampler_arms:
        errors.append("sampler_arms_adr_0047 must be a non-empty list")
        counts["sampler_arms_adr_0047"] = 0
    else:
        counts["sampler_arms_adr_0047"] = len(sampler_arms)
        seen_ids = set()
        for arm in sampler_arms:
            if not isinstance(arm, dict):
                errors.append("sampler arm must be an object")
                continue
            arm_id = arm.get("id")
            if not isinstance(arm_id, str) or not arm_id:
                errors.append("sampler arm missing id")
            elif arm_id in seen_ids:
                errors.append(f"duplicate sampler arm id: {arm_id}")
            else:
                seen_ids.add(arm_id)
            stages = arm.get("stages")
            if not isinstance(stages, list) or not stages:
                errors.append(f"sampler arm {arm_id!r} stages must be a non-empty list")
                continue
            for stage in stages:
                if not isinstance(stage, dict):
                    errors.append(f"sampler arm {arm_id!r} stage must be an object")
                    continue
                if not _strict_pos_int(stage.get("steps")):
                    errors.append(f"sampler arm {arm_id!r} stage steps must be a positive int")
                denoise = stage.get("denoise")
                if (
                    isinstance(denoise, bool)
                    or not isinstance(denoise, (int, float))
                    or not math.isfinite(float(denoise))
                    or not (0 < float(denoise) <= 1)
                ):
                    errors.append(f"sampler arm {arm_id!r} stage denoise must be finite and in (0, 1]")

    weights = data.get("challenger_weights_adr_0048")
    if not isinstance(weights, list):
        errors.append("challenger_weights_adr_0048 must be a list")
        counts["challenger_weights_adr_0048"] = 0
    else:
        counts["challenger_weights_adr_0048"] = len(weights)
        seen_names: set[str] = set()
        seen_dests: set[str] = set()
        for entry in weights:
            if not isinstance(entry, dict):
                errors.append("challenger weight entry must be an object")
                continue
            raw_name = entry.get("name")
            if not isinstance(raw_name, str) or not raw_name.strip():
                errors.append("challenger name must be a non-empty string")
                name = "?"
            else:
                name = raw_name
                if name in seen_names:
                    errors.append(f"duplicate challenger name: {name}")
                else:
                    seen_names.add(name)
            sha = entry.get("sha256")
            if not (isinstance(sha, str) and len(sha) == 64 and all(c in _HEX_CHARS for c in sha)):
                errors.append(f"challenger {name!r} sha256 must be 64-char lowercase hex")
            if not _strict_pos_int(entry.get("size_bytes")):
                errors.append(f"challenger {name!r} size_bytes must be a positive int")
            dest = entry.get("dest_rel")
            if not isinstance(dest, str) or not dest:
                errors.append(f"challenger {name!r} dest_rel must be a non-empty string")
            else:
                if "\\" in dest:
                    errors.append(f"challenger {name!r} dest_rel must use POSIX separators")
                if dest.startswith("/"):
                    errors.append(f"challenger {name!r} dest_rel must be relative")
                if len(dest) >= 2 and dest[1] == ":":
                    errors.append(f"challenger {name!r} dest_rel must not contain a drive letter")
                if ".." in dest.split("/"):
                    errors.append(f"challenger {name!r} dest_rel must not contain '..'")
                if "\x00" in dest:
                    errors.append(f"challenger {name!r} dest_rel must not contain NUL")
                _segments = dest.split("/")
                if "" in _segments:
                    errors.append(f"challenger {name!r} dest_rel must not contain empty segments")
                if "." in _segments:
                    errors.append(f"challenger {name!r} dest_rel must not contain '.' segments")
                if dest in seen_dests:
                    errors.append(f"duplicate challenger dest_rel: {dest}")
                else:
                    seen_dests.add(dest)

    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "counts": counts,
        "anchor_slugs": anchor_slugs,
    }


def measure_image_metrics_1024(
    image_path: Path,
    *,
    max_edge: int = 1024,
    spec_threshold: int = 250,
) -> dict[str, Any]:
    image_path = Path(image_path)
    if type(max_edge) is not int or not (1 <= max_edge <= 4096):
        raise ValueError("max_edge must be an int in [1, 4096]")
    if type(spec_threshold) is not int or not (0 <= spec_threshold <= 255):
        raise ValueError("spec_threshold must be an int in [0, 255]")
    if image_path.is_symlink():
        raise ValueError(f"image path is a symlink: {image_path}")
    if not image_path.is_file():
        raise ValueError(f"image not found or not a regular file: {image_path}")
    if image_path.stat().st_size > MAX_IMAGE_FILE_BYTES:
        raise ValueError("image exceeds MAX_IMAGE_FILE_BYTES")
    with image_path.open("rb") as handle:
        header = handle.read(16)
    _ftyp_brands_lower = {brand.lower() for brand in FTYP_VIDEO_BRANDS}
    if len(header) >= 12 and header[4:8] == b"ftyp" and header[8:12].lower() in _ftyp_brands_lower:
        raise ValueError("image is an ftyp video container, not a still")

    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Pillow (PIL) is required for image metrics") from exc
    try:
        import numpy as np
    except ImportError as exc:
        raise RuntimeError("numpy is required for image metrics") from exc
    try:
        import cv2
    except ImportError:
        cv2 = None  # pure-numpy fallback below

    with Image.open(image_path) as img:
        orig_width, orig_height = int(img.size[0]), int(img.size[1])
        if orig_width * orig_height > MAX_IMAGE_PIXELS_LIMIT:
            raise ValueError("image exceeds MAX_IMAGE_PIXELS_LIMIT")
        rgb = img.convert("RGB")
        long_edge = max(orig_width, orig_height)
        if long_edge != max_edge:
            scale = max_edge / float(long_edge)
            norm_size = (
                max(1, int(round(orig_width * scale))),
                max(1, int(round(orig_height * scale))),
            )
            rgb = rgb.resize(norm_size, Image.LANCZOS)
        gray_img = rgb.convert("L")
        gray = np.asarray(gray_img, dtype=np.uint8)
    norm_height, norm_width = int(gray.shape[0]), int(gray.shape[1])

    if cv2 is not None:
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        blurred = cv2.GaussianBlur(gray.astype(np.float32), (0, 0), 1.0)
        noise = float(np.std(gray.astype(np.float32) - blurred))
    else:
        padded = np.pad(gray.astype(np.float64), 1, mode="edge")
        lap = (
            padded[:-2, 1:-1] + padded[2:, 1:-1] + padded[1:-1, :-2]
            + padded[1:-1, 2:] - 4.0 * padded[1:-1, 1:-1]
        )
        lap_var = float(lap.var())
        g32 = gray.astype(np.float32)
        p = np.pad(g32, 1, mode="edge")
        box = (
            p[:-2, :-2] + p[:-2, 1:-1] + p[:-2, 2:] + p[1:-1, :-2]
            + p[1:-1, 1:-1] + p[1:-1, 2:] + p[2:, :-2] + p[2:, 1:-1] + p[2:, 2:]
        ) / 9.0
        noise = float(np.std(g32 - box))

    spec_clip = float(np.count_nonzero(gray >= spec_threshold) * 100.0 / gray.size)
    result: dict[str, Any] = {
        "ok": True,
        "lap1024": lap_var,
        "spec_clip_pct": spec_clip,
        "spec_threshold": int(spec_threshold),
        "noise_proxy": noise,
        "orig_width": orig_width,
        "orig_height": orig_height,
        "norm_width": norm_width,
        "norm_height": norm_height,
        "megapixels": orig_width * orig_height / 1_000_000.0,
        "max_edge": int(max_edge),
    }
    for key, val in result.items():
        if isinstance(val, float) and not math.isfinite(val):
            raise ValueError(f"non-finite metric: {key}")
    return result


def _strip_format_chars(text: str) -> str:
    return "".join(ch for ch in text if unicodedata.category(ch) != "Cf")


def _forbid_scan_copy(text: str) -> str:
    """Normalize a scan-only copy for forbid-list matching.

    The original prompt string is left unchanged for display and other checks.
    """
    folded = unicodedata.normalize("NFKC", _strip_format_chars(text))
    return _strip_format_chars(folded).translate(_CONFUSABLES)


def _normalize_allow_tokens(allow_tokens: Sequence[str] | None) -> set[str]:
    if allow_tokens is None:
        return set()
    if isinstance(allow_tokens, (str, bytes)):
        raise TypeError("allow_tokens must be a sequence of strings, not a bare string/bytes")
    allowed: set[str] = set()
    for token in allow_tokens:
        if isinstance(token, str) and token.strip():
            allowed.add(re.sub(r"\s+", " ", token.strip().lower()))
    return allowed


def _token_allowed(token: str, allowed: set[str]) -> bool:
    return re.sub(r"\s+", " ", token.strip().lower()) in allowed


def _matched_forbid_tokens(
    text: str, patterns: Sequence[tuple[str, re.Pattern[str]]]
) -> list[str]:
    occupied: list[tuple[int, int]] = []
    found: list[str] = []
    for token, cre in patterns:
        hit = False
        for match in cre.finditer(text):
            span = match.span()
            if any(not (span[1] <= start or span[0] >= end) for start, end in occupied):
                continue
            occupied.append(span)
            hit = True
        if hit:
            found.append(token)
    return found


def _teardrop_forbidden(scene_class: str | None) -> bool:
    """Forbid ``teardrop`` on every scene unless an explicit escape is declared."""
    if scene_class is None or not str(scene_class).strip():
        return True
    return str(scene_class).strip() not in TEARDROP_ALLOW_SCENE_CLASSES


def check_prompt_arm_text(
    text: str,
    *,
    trained_words: Sequence[str] = (),
    require_headroom: bool = True,
    forbid_artifacts: bool = True,
    scene_class: str | None = None,
    allow_tokens: Sequence[str] = (),
) -> dict[str, Any]:
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if isinstance(trained_words, (str, bytes)):
        raise TypeError("trained_words must be a sequence of strings, not a bare string/bytes")
    if scene_class is not None and not isinstance(scene_class, str):
        raise TypeError("scene_class must be a string or None")
    words = [w.strip() for w in trained_words if isinstance(w, str) and w.strip()]
    allowed = _normalize_allow_tokens(allow_tokens)
    scene = scene_class.strip() if isinstance(scene_class, str) and scene_class.strip() else None
    primary = words[0] if words else None
    features = _compute_prompt_features(text, primary, list(words))
    artifact_flags = _safe_json_loads(features.get("artifact_flags_json") or "[]")
    if not isinstance(artifact_flags, list):
        artifact_flags = []
    artifact_flags = [str(f) for f in artifact_flags]
    if re.search(r"zidius[ _\-]?art", text, re.I) and "zidius_art" not in artifact_flags:
        artifact_flags.append("zidius_art")
        artifact_flags.sort()

    missing: list[str] = []
    for word in words:
        if not re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, re.IGNORECASE):
            missing.append(word)

    has_headroom = bool(_HEADROOM_RE.search(text))
    has_hex = bool(_HEX_COLOR_RE.search(text))
    issues: list[str] = []
    if not text.strip():
        issues.append("empty_text")
    for word in missing:
        issues.append(f"missing_trained_word: {word}")
    if forbid_artifacts:
        for flag in artifact_flags:
            issues.append(f"artifact: {flag}")
    if require_headroom and not has_headroom:
        issues.append("missing_headroom")

    moisture_ok = scene == "wet_look_declared"
    hair_ok = scene == "hair_motion_declared"
    scan = _forbid_scan_copy(text)
    for token in _matched_forbid_tokens(scan, _MOISTURE_TOKEN_RES):
        if moisture_ok or _token_allowed(token, allowed):
            continue
        issues.append(f"forbid:{token}")
    for token in _matched_forbid_tokens(scan, _HAIR_MOTION_TOKEN_RES):
        if hair_ok or _token_allowed(token, allowed):
            continue
        issues.append(f"forbid:{token}")
    if _TEARDROP_RE.search(scan) and _teardrop_forbidden(scene) and not _token_allowed(
        "teardrop", allowed
    ):
        issues.append("forbid:teardrop")

    return {
        "ok": not issues,
        "issues": issues,
        "missing_trained_words": missing,
        "artifact_flags": artifact_flags,
        "has_headroom": has_headroom,
        "word_count": int(features.get("word_count", 0)),
        "has_hex_color": has_hex,
        "scene_class": scene,
    }


# ---------------------------------------------------------------------------
# export-eval: rly.lab_eval.v1 producer (lab-to-review-lane bridge)
# ---------------------------------------------------------------------------


def _finite_json_float(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):  # e.g. 1e999, which parse_constant never sees
        raise ValueError(f"non-finite JSON number not allowed: {text}")
    return value


def _reject_json_constant(text: str) -> Any:
    raise ValueError(f"non-finite JSON constant not allowed: {text}")


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON key: {key!r}")
        out[key] = value
    return out


def _load_strict_json_object(path: Path, label: str) -> dict[str, Any]:
    """Read a size-bounded, finite-only JSON object or raise ``ValueError``."""
    if not path.is_file():
        raise ValueError(f"{label} not found: {path}")
    with path.open("rb") as handle:
        raw = handle.read(MAX_JSON_FIELD_BYTES + 1)
    if len(raw) > MAX_JSON_FIELD_BYTES:
        raise ValueError(f"{label} exceeds {MAX_JSON_FIELD_BYTES} bytes: {path}")
    try:
        data = json.loads(
            raw.decode("utf-8-sig"),
            parse_constant=_reject_json_constant,
            parse_float=_finite_json_float,
            object_pairs_hook=_reject_duplicate_keys,
        )
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"{label} is not strict JSON: {path} ({exc})") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{label} must be a JSON object: {path}")
    return data


def _norm_eval_slug(raw: str) -> str:
    return re.sub(r"[\s_-]+", "_", raw.strip().lower())


def _norm_eval_path(raw: str) -> str:
    """Join key; must stay equivalent to the consumer's ``_norm_still_path``."""
    return unquote(raw.strip()).replace("\\", "/").lower()


def _required_text(row: dict[str, Any], key: str, label: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise ValueError(f"{label}.{key} must be a nonblank string")
    return value


def _bounded_number(value: Any, label: str, low: float, high: float) -> int | float:
    """Accept only finite int/float in range; bools and numeric strings fail."""
    if type(value) not in (int, float) or not (low <= value <= high) or value == math.inf:
        raise ValueError(f"{label} must be a finite number in [{low}, {high}]")
    return value


def _load_eval_stills(manifest_path: Path, blocked: set[str]) -> list[tuple[str, str]]:
    """Return ``(slug, still_path)`` pairs; no image is opened here."""
    stills = _load_strict_json_object(manifest_path, "stills manifest").get("stills")
    if not isinstance(stills, list) or not stills:
        raise ValueError("stills manifest must have a non-empty 'stills' list")
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for idx, row in enumerate(stills):
        label = f"stills[{idx}]"
        if not isinstance(row, dict):
            raise ValueError(f"{label} must be an object")
        slug = _required_text(row, "slug", label)
        still_path = _required_text(row, "still_path", label)
        norm_slug = _norm_eval_slug(slug)
        # ASCII-only, so a look-alike character cannot dodge the block list.
        if not _is_safe_slug(norm_slug):
            raise ValueError(f"{label}.slug is not a safe slug: {slug!r}")
        if norm_slug in blocked:
            raise ValueError(f"{label}.slug is excluded or archived under-21: {slug}")
        key = _norm_eval_path(still_path)
        if key.startswith("//") or still_path.strip().replace("\\", "/").startswith("//"):
            raise ValueError(f"{label}.still_path must not be a UNC/network path")
        if key in seen:
            raise ValueError(f"{label}.still_path is a duplicate: {still_path}")
        seen.add(key)
        pairs.append((slug, still_path))
    return pairs


def _load_identity_index(
    report_paths: Sequence[Path], blocked: set[str]
) -> dict[str, dict[str, Any]]:
    """Index ``rly.identity_eval.v1`` rows by normalized path across reports."""
    index: dict[str, dict[str, Any]] = {}
    for report_path in report_paths:
        report = _load_strict_json_object(report_path, "identity report")
        if report.get("schema") != IDENTITY_EVAL_SCHEMA:
            raise ValueError(f"identity report schema must be {IDENTITY_EVAL_SCHEMA!r}: {report_path}")
        character: str | None = None
        if report.get("character_key") is not None:
            character = _norm_eval_slug(_required_text(report, "character_key", "identity report"))
            if character in blocked:
                raise ValueError(f"identity report is for an excluded or archived slug: {character}")
        rows = report.get("rows")
        if not isinstance(rows, list):
            raise ValueError(f"identity report 'rows' must be a list: {report_path}")
        for idx, row in enumerate(rows):
            label = f"{report_path.name} rows[{idx}]"
            if not isinstance(row, dict):
                raise ValueError(f"{label} must be an object")
            key = _norm_eval_path(_required_text(row, "path", label))
            if key in index:
                raise ValueError(f"{label}.path is a duplicate: {row['path']}")
            if "cos_auth" not in row:
                raise ValueError(f"{label} is missing cos_auth")
            scores: dict[str, Any] = {"character": character}
            for field, (low, high) in IDENTITY_FIELD_RANGES.items():
                value = row.get(field)
                scores[field] = (
                    None if value is None else _bounded_number(value, f"{label}.{field}", low, high)
                )
            index[key] = scores
    return index


def _still_stat_fingerprint(st: Any) -> tuple[int, int, int, int]:
    """Identity tuple used to detect mid-measurement still replacement."""
    return (st.st_size, st.st_mtime_ns, st.st_ino, st.st_ctime_ns)


def _measure_eval_still(still_path: str) -> dict[str, Any]:
    """Hash and measure one still, refusing a file that changes in between."""
    path = Path(still_path.strip())
    try:
        before = path.stat()
        metrics = measure_image_metrics_1024(path)
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        after = path.stat()
    except Exception as exc:  # PIL/cv2 raise types outside ValueError/OSError
        raise ValueError(f"cannot measure still {still_path}: {exc}") from exc
    if _still_stat_fingerprint(before) != _still_stat_fingerprint(after):
        raise ValueError(f"still changed while it was being measured: {still_path}")
    if metrics["max_edge"] != 1024 or metrics["spec_threshold"] != 250:
        raise ValueError("lab eval requires max_edge=1024 and spec_threshold=250")
    return {
        "sha256": digest.hexdigest(),
        "lap1024": _bounded_number(metrics["lap1024"], "lap1024", 0, math.inf),
        "spec_clip_pct": _bounded_number(metrics["spec_clip_pct"], "spec_clip_pct", 0, 100),
        "noise_proxy": _bounded_number(metrics["noise_proxy"], "noise_proxy", 0, math.inf),
        "max_edge": 1024,
        "spec_threshold": 250,
    }


def export_lab_eval_jsonl(
    stills_manifest: Path,
    output: Path,
    *,
    identity_reports: Sequence[Path] = (),
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Write one ``rly.lab_eval.v1`` JSON line per still; all rows or nothing.

    Without identity reports every identity field is null ("unscored"). With
    them, each still must appear in exactly one report. Any problem raises
    before ``output`` is touched, so an earlier export is left as it was.
    """
    if isinstance(identity_reports, (str, bytes, Path)):
        raise TypeError("identity_reports must be a sequence of paths")
    manifest_path = Path(stills_manifest)
    output = Path(output)
    report_paths = [Path(p) for p in identity_reports]

    archived = _archived_slugs(Path(repo_root) if repo_root is not None else REPO_ROOT)
    if archived is None:
        raise ValueError("under-21 archive roster is missing or invalid; refusing to export")
    blocked = {_norm_eval_slug(slug) for slug in EXCLUDED_SLUGS | archived}

    stills = _load_eval_stills(manifest_path, blocked)
    output_resolved = output.resolve()
    sources = [manifest_path, *report_paths, *(Path(p.strip()) for _, p in stills)]
    if any(source.resolve() == output_resolved for source in sources):
        raise ValueError(f"output would overwrite an input file: {output}")

    identity = _load_identity_index(report_paths, blocked)
    if report_paths:
        for slug, still_path in stills:
            scores = identity.get(_norm_eval_path(still_path))
            if scores is None:
                raise ValueError(f"still is missing from every identity report: {still_path}")
            if scores["character"] not in (None, _norm_eval_slug(slug)):
                raise ValueError(
                    f"identity report character_key {scores['character']!r} does not match "
                    f"slug {slug!r}: {still_path}"
                )

    try:
        import cv2  # noqa: F401  (the numpy fallback is not comparable)
    except ImportError as exc:
        raise RuntimeError("cv2 is required for export-eval") from exc

    lines: list[str] = []
    unscored = 0
    for slug, still_path in stills:
        scores = identity.get(_norm_eval_path(still_path), {})
        row = {
            "schema": LAB_EVAL_SCHEMA,
            "slug": slug,
            "still_path": still_path,
            **_measure_eval_still(still_path),
            **{field: scores.get(field) for field in IDENTITY_FIELD_RANGES},
        }
        unscored += row["cos_auth"] is None
        # ASCII escapes keep U+2028 and friends from splitting a JSONL line.
        lines.append(json.dumps(row, allow_nan=False, separators=(",", ":")))

    output.parent.mkdir(parents=True, exist_ok=True)
    _write_sidecar_atomic(output, "\n".join(lines) + "\n")
    return {
        "ok": True,
        "schema": LAB_EVAL_SCHEMA,
        "output": str(output),
        "rows": len(lines),
        "identity_unscored": unscored,
    }


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, allow_nan=False))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate-manifest")
    p_val.add_argument("--manifest", required=True)
    p_val.add_argument("--repo-root", default=None)

    p_meas = sub.add_parser("measure")
    p_meas.add_argument("--image", required=True)
    p_meas.add_argument("--max-edge", type=int, default=1024)
    p_meas.add_argument("--spec-threshold", type=int, default=250)

    p_chk = sub.add_parser("check-prompt")
    p_chk.add_argument("--text", required=True)
    p_chk.add_argument("--trained-word", action="append", default=[])
    p_chk.add_argument("--no-headroom", action="store_true")
    p_chk.add_argument("--scene-class", default=None)
    p_chk.add_argument("--allow-token", action="append", default=[])

    p_exp = sub.add_parser("export-eval")
    p_exp.add_argument("--stills-manifest", required=True)
    p_exp.add_argument("--identity-report", action="append", default=[], help="repeatable")
    p_exp.add_argument("--output", required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "validate-manifest":
            report = validate_lab_manifest(
                Path(args.manifest),
                repo_root=Path(args.repo_root) if args.repo_root else None,
            )
            _emit(report)
            return 0 if report["ok"] else 2
        if args.command == "measure":
            report = measure_image_metrics_1024(
                Path(args.image), max_edge=args.max_edge, spec_threshold=args.spec_threshold
            )
            _emit(report)
            return 0
        if args.command == "export-eval":
            report = export_lab_eval_jsonl(
                Path(args.stills_manifest),
                Path(args.output),
                identity_reports=[Path(p) for p in args.identity_report],
            )
            _emit(report)
            return 0
        report = check_prompt_arm_text(
            args.text,
            trained_words=list(args.trained_word),
            require_headroom=not args.no_headroom,
            scene_class=args.scene_class,
            allow_tokens=list(args.allow_token),
        )
        _emit(report)
        return 0 if report["ok"] else 2
    except (ValueError, TypeError, RuntimeError, OSError) as exc:
        _emit({"ok": False, "errors": [str(exc)]})
        return 2


if __name__ == "__main__":
    sys.exit(main())
