#!/usr/bin/env python3
"""Repeatable RLY Krea-2 lab bench runner: plan in, scored evidence out.

Replaces the one-off phase scripts with the pipeline in
``docs/rly/BENCH_METHODOLOGY.md``. One ``rly.lab_bench_plan.v1`` file lists the
cells; each graph comes from ``rly_lab_workflow.build_lab_graph()``.

``--dry-run`` validates everything on the CPU and writes ``plan_validated.json``
with zero network calls. Without it, the cells are rendered one at a time on a
loopback ComfyUI, then scored. Outputs in ``--out-dir``:

    plan_validated.json   every cell, its prompt text, and its graph SHA-256
    stills_manifest.json  rly.lab_stills.v1, checkpointed after every still
    arcface_<slug>.json   rly.identity_eval.v1, one per character
    lab_eval.jsonl        rly.lab_eval.v1
    matrix.html           XY viewer
    RESULTS.md            tables, LoRA deltas, noise floor, caveats
    review_out/           .102 CPU review lane (unless --skip-review-lane)

Plan shape (``host`` and ``lora`` paths use single backslashes once decoded)::

    {"schema": "rly.lab_bench_plan.v1", "title": "...", "cells": [
      {"id": "phx_base_a", "slug": "phoenix", "host": "Krea-2\\\\...\\\\x.safetensors",
       "res_arm": "R0_1mp", "sampler_arm": "S0_control",
       "prompt_arm": "P2_author_prose_sanitized", "seed": 104100,
       "lora": "Krea2\\\\...\\\\y.safetensors", "lora_strength": 1.0}]}

Live runs need the ComfyUI-Art venv. Imports here stay stdlib-only; numpy, cv2,
PIL, and InsightFace load lazily in live mode.

Usage:
    python scripts/rly_lab_bench.py --plan PLAN.json --out-dir OUT --dry-run
    python scripts/rly_lab_bench.py --plan PLAN.json --out-dir OUT \\
        [--comfy-url http://127.0.0.1:8188] [--cache-dir DIR] [--skip-review-lane]
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Mapping, Sequence
import hashlib
from http.client import HTTPException
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import Any
import urllib.error
from urllib.parse import quote, urlsplit
import urllib.request
import uuid

try:
    import rly_lab_readiness as readiness
except ImportError:  # imported from outside scripts/
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import rly_lab_readiness as readiness  # noqa: E402
import rly_cast_paths as cast_paths  # noqa: E402
import rly_lab_workflow as workflow  # noqa: E402
import rly_xy_matrix as xy_matrix  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
PLAN_SCHEMA = "rly.lab_bench_plan.v1"
VALIDATED_SCHEMA = "rly.lab_bench_plan_validated.v1"
STILLS_SCHEMA = "rly.lab_stills.v1"
PROMPTS_SCHEMA = "rly.lab_prompt_arms.v1"
DEFAULT_COMFY_URL = "http://127.0.0.1:8188"
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost"})

LAB_REL = Path("docs") / "rly" / "lab_krea2_author_ab"
ADULT_ROSTER_REL = Path("docs") / "rly" / "prompt_alignments.json"
SHELF_REL = Path("Models") / "loras" / "Krea2" / "characters" / "RLY_Thot"
REVIEW_LANE_REL = (
    Path(".102_Chromatic_Tele") / ".70_NSFW_Pipeline" / "scripts" / "review_lane_cpu.py"
)

PLAN_KEYS = frozenset({"schema", "title", "description", "cells", "scene_class", "allow_legacy_v1"})
CELL_REQUIRED_KEYS = frozenset({"id", "slug", "host", "res_arm", "sampler_arm", "seed"})
CELL_KEYS = CELL_REQUIRED_KEYS | {
    "prompt_arm", "prompt", "lora", "lora_strength", "lora2", "lora2_strength",
    "scene_class",
}
DEFAULT_SCENE_CLASS = "krea2_author_lab"
SPEC_CLIP_ADVISORY_SCENES = readiness.SPEC_CLIP_ADVISORY_SCENE_CLASSES
CELL_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
PROMPT_ARM_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
OOM_RE = re.compile(r"out\s*of\s*memory|allocation on device", re.IGNORECASE)
CUSTOM_PROMPT_ARM = "custom"
PROMPT_META_KEYS = frozenset({"trigger", "helper_words"})
UNDER_21_FOLDER = "archive_rly_under_21"
MAX_CELLS = 256
MAX_PROMPT_CHARS = 8000
MAX_TITLE_CHARS = 200
MAX_ABS_STRENGTH = 4.0

RENDER_TIMEOUT_S = 900.0
REVIEW_TIMEOUT_S = 600.0
POLL_INTERVAL_S = 1.0
MAX_POLL_FAILURES = 5
LIVE_MODULES = ("numpy", "PIL", "cv2", "onnxruntime", "insightface")


class LabBenchError(ValueError):
    """Raised when a plan is invalid or a bench run has to stop."""


# ---------------------------------------------------------------------------
# Plan loading (CPU only, zero network)
# ---------------------------------------------------------------------------


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _text(row: Mapping[str, Any], key: str, label: str, *, max_chars: int = 400) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise LabBenchError(f"{label}.{key} must be a non-empty string")
    if len(value) > max_chars:
        raise LabBenchError(f"{label}.{key} exceeds {max_chars} characters")
    if CONTROL_RE.search(value):
        raise LabBenchError(f"{label}.{key} must not contain control characters")
    return value


def _reject_unknown_keys(row: Mapping[str, Any], allowed: frozenset[str], label: str) -> None:
    unknown = sorted(set(row) - allowed)
    if unknown:  # a typo such as "lora_strenght" would silently render a base cell
        raise LabBenchError(f"{label} has unknown keys: {unknown}")


def _is_live_root(root: Path) -> bool:
    return Path(root).resolve() == REPO_ROOT.resolve()


def _adult_roster_file(root: Path) -> Path:
    if _is_live_root(root):
        return cast_paths.prompt_alignments_path()
    return Path(root) / ADULT_ROSTER_REL


def _blocked_slugs(root: Path) -> set[str]:
    if _is_live_root(root) and cast_paths.veil_rly_root() is not None:
        try:
            archived = set(cast_paths.archived_under_21_slugs())
        except (OSError, ValueError) as exc:
            raise LabBenchError(
                "under-21 archive roster is missing or invalid; refusing to plan"
            ) from exc
    else:
        archived = readiness._archived_slugs(root)
        if archived is None:
            raise LabBenchError("under-21 archive roster is missing or invalid; refusing to plan")
    return {
        readiness._norm_eval_slug(slug) for slug in readiness.EXCLUDED_SLUGS | archived
    }


def _adult_slugs(root: Path) -> set[str]:
    roster = readiness._load_strict_json_object(_adult_roster_file(root), "adult roster")
    characters = roster.get("characters")
    if not isinstance(characters, list):
        raise LabBenchError("adult roster must have a 'characters' list")
    return {
        row["slug"]
        for row in characters
        if isinstance(row, dict)
        and isinstance(row.get("slug"), str)
        and row.get("age_gate") == "adult"
        and type(row.get("age_years")) is int
        and row["age_years"] >= 21
    }


def _check_slug(slug: str, blocked: set[str], adults: set[str], label: str) -> str:
    if not cast_paths.is_safe_slug(slug):
        raise LabBenchError(f"{label}.slug is not a safe slug: {slug!r}")
    if readiness._norm_eval_slug(slug) in blocked:
        raise LabBenchError(f"{label}.slug is excluded or archived under-21: {slug}")
    if slug not in adults:
        raise LabBenchError(f"{label}.slug is not on the active 21+ roster: {slug}")
    return slug


def _check_no_blocked_reference(
    text: str, blocked: set[str], label: str, *, triggers_only: bool
) -> None:
    """Stop a blocked character arriving through a LoRA path or a trigger word."""
    flat = "_" + re.sub(r"[^a-z0-9]+", "_", text.lower()) + "_"
    needles = {f"rly{slug}" for slug in blocked}
    if not triggers_only:
        needles |= blocked | {UNDER_21_FOLDER}
    for needle in sorted(needles):
        if f"_{needle}_" in flat:
            raise LabBenchError(f"{label} references an excluded or archived character: {needle}")


def _weight_exists(root: Path, relative: str) -> bool:
    """Match every path segment by exact case.

    ``is_file()`` ignores case on Windows, but ComfyUI compares names exactly
    and would reject the cell with HTTP 400 in the middle of a run.
    """
    current = root
    for part in relative.split("\\"):
        try:
            if part not in os.listdir(current):
                return False
        except OSError:
            return False
        current = current / part
    return current.is_file()


def _check_weight(value: Any, folders: Sequence[Path], label: str) -> str:
    name = workflow.normalize_weight_path(value, field=label)
    if not name.endswith(".safetensors"):
        raise LabBenchError(f"{label} must be a .safetensors file: {name}")
    if not any(_weight_exists(folder, name) for folder in folders):
        where = " or ".join(str(folder) for folder in folders)
        raise LabBenchError(f"{label} not found (exact case) under {where}: {name}")
    return name


def _check_lora(
    cell: Mapping[str, Any], slot: str, models: Path, blocked: set[str], label: str
) -> tuple[str | None, float]:
    strength_key = f"{slot}_strength"
    if cell.get(slot) is None:
        name = None
        raw_strength = cell.get(strength_key, 0.0)
    else:
        name = _check_weight(cell[slot], [models / "loras"], f"{label}.{slot}")
        _check_no_blocked_reference(name, blocked, f"{label}.{slot}", triggers_only=False)
        if strength_key not in cell:
            raise LabBenchError(f"{label}.{strength_key} is required when {slot} is set")
        raw_strength = cell[strength_key]
    strength = workflow._finite_number(raw_strength, field=f"{label}.{strength_key}")
    if abs(strength) > MAX_ABS_STRENGTH:
        raise LabBenchError(f"{label}.{strength_key} must be within ±{MAX_ABS_STRENGTH}")
    return name, strength + 0.0  # -0.0 would hash to a second prefix for the same base


def _resolve_prompt(
    cell: Mapping[str, Any], anchors: Mapping[str, Any], slug: str, label: str
) -> tuple[str, str]:
    """Return ``(prompt_arm, prompt text)`` from the library or the cell."""
    anchor = anchors.get(slug)
    library = {
        key: value
        for key, value in (anchor.items() if isinstance(anchor, dict) else ())
        if key not in PROMPT_META_KEYS
    }
    arm: str | None = None
    if cell.get("prompt_arm") is not None:
        arm = _text(cell, "prompt_arm", label)
        if not PROMPT_ARM_RE.fullmatch(arm):
            raise LabBenchError(f"{label}.prompt_arm must match {PROMPT_ARM_RE.pattern}")
    stored = library.get(arm) if arm is not None else None
    if cell.get("prompt") is not None:
        prompt = _text(cell, "prompt", label, max_chars=MAX_PROMPT_CHARS)
        if stored is not None and prompt != stored:
            raise LabBenchError(
                f"{label}.prompt differs from the library text for {slug}/{arm}; "
                "give the explicit prompt its own prompt_arm label"
            )
        return arm or CUSTOM_PROMPT_ARM, prompt
    if arm is None:
        raise LabBenchError(f"{label} needs prompt_arm or prompt")
    if stored is None:
        raise LabBenchError(
            f"{label}.prompt_arm {arm!r} has no library text for {slug} "
            f"(available: {sorted(library)})"
        )
    return arm, _text(library, arm, f"prompts_v1.{slug}", max_chars=MAX_PROMPT_CHARS)


def _optional_scene_class(row: Mapping[str, Any], label: str) -> str | None:
    if row.get("scene_class") is None:
        return None
    value = _text(row, "scene_class", label, max_chars=64)
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", value):
        raise LabBenchError(f"{label}.scene_class must be a lowercase identifier: {value!r}")
    return value


def _lint_resolved_prompt(
    prompt: str,
    *,
    scene_class: str | None,
    label: str,
    from_library: bool,
    allow_legacy_v1: bool,
) -> dict[str, Any]:
    """Run prompt-arm hygiene after resolution. Custom arms fail closed."""
    scene = scene_class or DEFAULT_SCENE_CLASS
    require_headroom = scene != "hang_sheet_bare"
    lint = readiness.check_prompt_arm_text(
        prompt,
        require_headroom=require_headroom,
        scene_class=scene,
    )
    record = {
        "ok": bool(lint["ok"]),
        "issues": list(lint["issues"]),
        "scene_class": scene,
        "legacy_library": bool(from_library),
    }
    if lint["ok"]:
        return record
    # Frozen prompts_v1.json still contains teardrop / windblown / flyaway.
    # Record those findings honestly; fail closed unless the plan opts in.
    if from_library and allow_legacy_v1:
        record["legacy_allowed"] = True
        return record
    issues = ", ".join(lint["issues"]) or "prompt lint failed"
    hint = (
        "; frozen prompts_v1.json arms need allow_legacy_v1=true to keep planning"
        if from_library
        else ""
    )
    raise LabBenchError(f"{label}.prompt failed lint: {issues}{hint}")


def _shelf_folder_for_slug(root: Path, slug: str) -> Path:
    shelf = root / SHELF_REL
    if shelf.is_dir():
        for folder in sorted(shelf.iterdir()):
            if folder.is_dir() and readiness._norm_eval_slug(folder.name) == slug:
                return folder
    return shelf / slug


def _author_dir(root: Path, slug: str) -> Path:
    shelf = root / SHELF_REL
    folder = _shelf_folder_for_slug(root, slug)
    result = cast_paths.resolve_author_dir_result(slug, folder)
    if result.status == "rejected":
        raise cast_paths.CastPathError(
            result.reason
            or f"vault author directory for {slug!r} failed containment"
        )
    if result.status == "missing" or result.author_dir is None:
        raise LabBenchError(f"no author plates for {slug} under {shelf}; ArcFace could not score it")
    if result.status not in ("vault_hit", "shelf_fallback"):
        raise LabBenchError(
            f"author directory resolution for {slug!r} returned unexpected status {result.status!r}"
        )
    return result.author_dir


def load_bench_plan(
    plan_path: Path | str,
    *,
    repo_root: Path | str | None = None,
) -> dict[str, Any]:
    """Validate a plan and build every graph. No network, no GPU.

    ``repo_root`` relocates every input (lab manifest, prompts, rosters,
    weights, ComfyUI-Art sources). Any problem raises before a file is written.
    """
    root = (Path(repo_root) if repo_root is not None else REPO_ROOT).resolve()
    plan_path = Path(plan_path)
    plan = readiness._load_strict_json_object(plan_path, "bench plan")
    if plan.get("schema") != PLAN_SCHEMA:
        raise LabBenchError(f"plan schema must be {PLAN_SCHEMA!r} (got {plan.get('schema')!r})")
    _reject_unknown_keys(plan, PLAN_KEYS, "plan")
    title = (
        _text(plan, "title", "plan", max_chars=MAX_TITLE_CHARS)
        if plan.get("title") is not None
        else plan_path.stem
    )
    plan_scene = _optional_scene_class(plan, "plan")
    allow_legacy_v1 = False
    if "allow_legacy_v1" in plan:
        if type(plan.get("allow_legacy_v1")) is not bool:
            raise LabBenchError("plan.allow_legacy_v1 must be a strict bool")
        allow_legacy_v1 = bool(plan["allow_legacy_v1"])
    raw_cells = plan.get("cells")
    if not isinstance(raw_cells, list) or not 1 <= len(raw_cells) <= MAX_CELLS:
        raise LabBenchError(f"plan.cells must be a list of 1..{MAX_CELLS} cells")

    manifest_path = root / LAB_REL / "lab_manifest.json"
    manifest = workflow.load_valid_manifest(manifest_path, repo_root=root)
    spec_clip_max = readiness._bounded_number(
        manifest["evaluation_gates"].get("target_spec_clip_pct_max"),
        "evaluation_gates.target_spec_clip_pct_max", 0, 100,
    )
    prompts_path = root / LAB_REL / "prompts_v1.json"
    prompts = readiness._load_strict_json_object(prompts_path, "prompt library")
    if prompts.get("schema") != PROMPTS_SCHEMA or not isinstance(prompts.get("anchors"), dict):
        raise LabBenchError(f"prompt library must be {PROMPTS_SCHEMA!r} with an 'anchors' object")

    blocked = _blocked_slugs(root)
    adults = _adult_slugs(root)
    models = root / "Models"
    controls = manifest["controls"]
    _check_weight(
        controls.get("studio_clip"), [models / "text_encoders", models / "clip"], "studio_clip"
    )
    _check_weight(controls.get("studio_vae"), [models / "vae"], "studio_vae")
    install = workflow.inspect_install(root / "ComfyUI-Art")

    cells: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    prefix_owner: dict[str, str] = {}
    author_dirs: dict[str, Path] = {}
    for index, raw in enumerate(raw_cells):
        label = f"cells[{index}]"
        if not isinstance(raw, dict):
            raise LabBenchError(f"{label} must be an object")
        cell_id = _text(raw, "id", label)
        if not CELL_ID_RE.fullmatch(cell_id):
            raise LabBenchError(f"{label}.id must match {CELL_ID_RE.pattern}")
        if cell_id.lower() in seen_ids:
            raise LabBenchError(f"duplicate cell id: {cell_id}")
        seen_ids.add(cell_id.lower())
        label = f"cell {cell_id}"
        _reject_unknown_keys(raw, CELL_KEYS, label)
        missing = sorted(CELL_REQUIRED_KEYS - set(raw))
        if missing:
            raise LabBenchError(f"{label} is missing keys: {missing}")

        slug = _check_slug(_text(raw, "slug", label), blocked, adults, label)
        author_dirs.setdefault(slug, _author_dir(root, slug))
        host = _check_weight(raw["host"], [models / "diffusion_models"], f"{label}.host")
        lora, lora_strength = _check_lora(raw, "lora", models, blocked, label)
        lora2, lora2_strength = _check_lora(raw, "lora2", models, blocked, label)
        prompt_arm, prompt = _resolve_prompt(raw, prompts["anchors"], slug, label)
        _check_no_blocked_reference(prompt, blocked, f"{label}.prompt", triggers_only=True)
        cell_scene = _optional_scene_class(raw, label) or plan_scene
        from_library = raw.get("prompt") is None and prompt_arm != CUSTOM_PROMPT_ARM
        prompt_lint = _lint_resolved_prompt(
            prompt,
            scene_class=cell_scene,
            label=label,
            from_library=from_library,
            allow_legacy_v1=allow_legacy_v1,
        )
        try:
            built = workflow.build_lab_graph(
                manifest,
                res_arm_id=_text(raw, "res_arm", label),
                sampler_arm_id=_text(raw, "sampler_arm", label),
                prompt=prompt,
                unet=host,
                lora=lora,
                lora_strength=lora_strength,
                lora2=lora2,
                lora2_strength=lora2_strength,
                anchor=slug,
                prompt_arm=prompt_arm,
                seed=workflow._require_seed(raw["seed"]),
                install=install,
            )
        except ValueError as exc:
            raise LabBenchError(f"{label}: {exc}") from exc
        meta = built["meta"]
        if meta["missing_runtime"]:
            raise LabBenchError(f"{label}: " + "; ".join(meta["missing_runtime"]))
        prefix = meta["filename_prefix"]
        if prefix.lower() in prefix_owner:
            raise LabBenchError(
                f"{label} has the same filename prefix as cell {prefix_owner[prefix.lower()]}: "
                f"{prefix} (same render inputs; explicit prompts need distinct prompt_arm labels)"
            )
        prefix_owner[prefix.lower()] = cell_id
        cells.append(
            {
                "id": cell_id,
                "slug": slug,
                "host": host.rsplit("\\", 1)[-1].removesuffix(".safetensors"),
                "unet": host,
                "res_arm": meta["res_arm"],
                "sampler_arm": meta["sampler_arm"],
                "prompt_arm": prompt_arm,
                "prompt": prompt,
                "prompt_sha256": _sha256_text(prompt),
                "prompt_lint": prompt_lint,
                "scene_class": prompt_lint["scene_class"],
                # The builder nulls a LoRA at strength 0.0: that cell is a true base.
                "lora": meta["lora"],
                "lora_strength": lora_strength,
                "lora2": meta["lora2"],
                "lora2_strength": lora2_strength,
                "seed": meta["seed"],
                "width": meta["width"],
                "height": meta["height"],
                "filename_prefix": prefix,
                "class_types": sorted(set(meta["class_types"])),
                "graph_sha256": _sha256_text(workflow.dumps_strict(built["graph"])),
                "graph": built["graph"],
            }
        )
    return {
        "title": title,
        "plan_path": plan_path,
        "plan_sha256": _sha256_file(plan_path),
        "lab_manifest_sha256": _sha256_file(manifest_path),
        "prompts_sha256": _sha256_file(prompts_path),
        "spec_clip_max": float(spec_clip_max),
        "allow_legacy_v1": allow_legacy_v1,
        "required_classes": sorted({name for cell in cells for name in cell["class_types"]}),
        "author_dirs": author_dirs,
        "cells": cells,
        "repo_root": root,
    }


# ---------------------------------------------------------------------------
# Loopback ComfyUI client
# ---------------------------------------------------------------------------


def _loopback_base_url(comfy_url: str) -> str:
    """Return ``http://host:port`` or refuse anything that is not loopback."""
    try:
        parts = urlsplit(comfy_url)
        port = parts.port
    except (ValueError, AttributeError, TypeError) as exc:
        raise LabBenchError(f"--comfy-url is not a valid URL: {comfy_url!r}") from exc
    if parts.scheme != "http" or parts.hostname not in LOOPBACK_HOSTS:
        raise LabBenchError(
            f"--comfy-url must be loopback http://127.0.0.1 or http://localhost: {comfy_url!r}"
        )
    if parts.username is not None or parts.path not in ("", "/") or parts.query or parts.fragment:
        raise LabBenchError(f"--comfy-url must be only http://host:port: {comfy_url!r}")
    return f"http://{parts.hostname}:{port if port is not None else 8188}"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


# No proxies and no redirects: either could carry a "loopback" call off the machine.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())


def _http_json(url: str, payload: Any = None, *, timeout: float = 30.0) -> Any:
    """GET ``url``, or POST ``payload`` as JSON. Never retries."""
    data = None if payload is None else json.dumps(payload, allow_nan=False).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with _OPENER.open(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        body = exc.read(2000).decode("utf-8", errors="replace")
        raise LabBenchError(f"ComfyUI returned HTTP {exc.code} for {url}: {body}") from exc
    except (OSError, HTTPException, ValueError) as exc:
        raise LabBenchError(f"ComfyUI request failed for {url}: {exc}") from exc


def check_comfy_live_nodes(comfy_url: str, required_classes: Iterable[str]) -> dict[str, Any]:
    """Ask the running daemon for each node class before anything is queued.

    A node pack can be on disk and still be withheld by the daemon's
    ``--whitelist-custom-nodes`` list, which the CPU dry-run cannot see.
    """
    base = _loopback_base_url(comfy_url)
    if isinstance(required_classes, str):
        raise TypeError("required_classes must be a collection of class names")
    checked = sorted(set(required_classes))
    missing: list[str] = []
    for name in checked:
        info = _http_json(f"{base}/object_info/{quote(name, safe='')}")
        if not isinstance(info, dict) or name not in info:
            missing.append(name)
    if missing:
        raise LabBenchError(
            f"live ComfyUI is missing node classes: {', '.join(missing)} "
            "(check the daemon --whitelist-custom-nodes list); nothing was queued"
        )
    return {"ok": True, "checked": checked}


def _check_idle(base: str) -> None:
    """Require an empty queue and a Chromatic Router holder of idle or comfy."""
    import rly_bust_render_kernel as kernel

    kernel.check_comfy_idle(
        router_runner=kernel._run_router_status,
        queue_reader=lambda: _http_json(f"{base}/queue"),
    )


def _failure_text(status: Mapping[str, Any]) -> str:
    details = []
    for message in status.get("messages") or []:
        if not isinstance(message, (list, tuple)) or len(message) != 2:
            continue
        event, data = message
        if event in ("execution_error", "execution_interrupted") and isinstance(data, dict):
            details.append(
                f"{event} in {data.get('node_type')}: "
                f"{data.get('exception_type')}: {data.get('exception_message')}"
            )
    text = ("; ".join(details) or json.dumps(status, default=str))[:2000]
    return f"GPU out of memory: {text}" if OOM_RE.search(text) else text


def _wait_for_prompt(base: str, prompt_id: str, timeout_s: float) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_s
    failures = 0
    while time.monotonic() < deadline:
        try:
            history = _http_json(f"{base}/history/{quote(prompt_id, safe='')}")
            failures = 0
        except LabBenchError:
            # A model load can stall the daemon briefly; a dead daemon keeps failing.
            failures += 1
            if failures >= MAX_POLL_FAILURES:
                raise
            history = {}
        entry = history.get(prompt_id) if isinstance(history, dict) else None
        if isinstance(entry, dict):
            status = entry.get("status") or {}
            if status.get("status_str") == "error":
                raise LabBenchError(_failure_text(status))
            if status.get("completed") or entry.get("outputs"):
                return entry
        time.sleep(POLL_INTERVAL_S)
    raise LabBenchError(
        f"timed out after {timeout_s:g}s; prompt {prompt_id} may still be running on the GPU"
    )


def _render_cell(
    base: str, cell: Mapping[str, Any], *, client_id: str, timeout_s: float
) -> dict[str, Any]:
    """Queue one cell, wait for it, and verify its single PNG."""
    import rly_bust_render_kernel as kernel

    started = time.monotonic()
    queued = _http_json(
        f"{base}/prompt", {"prompt": cell["graph"], "client_id": client_id}, timeout=60.0
    )
    prompt_id = queued.get("prompt_id") if isinstance(queued, dict) else None
    if not isinstance(prompt_id, str) or not prompt_id or queued.get("node_errors"):
        raise LabBenchError(f"ComfyUI did not accept the graph: {json.dumps(queued)[:2000]}")
    entry = _wait_for_prompt(base, prompt_id, timeout_s)
    elapsed = round(time.monotonic() - started, 2)
    paths = kernel._output_paths(entry)
    if len(paths) != 1:
        raise LabBenchError(f"prompt {prompt_id} returned {len(paths)} stills, expected 1")
    kernel.verify_png(paths[0])
    kernel._check_png_size(paths[0], (cell["width"], cell["height"]))
    row = {key: value for key, value in cell.items() if key not in ("graph", "class_types")}
    row.update(
        still_path=str(paths[0]),
        prompt_id=prompt_id,
        elapsed_s=elapsed,
        review_status="unreviewed",
    )
    return row


# ---------------------------------------------------------------------------
# RESULTS.md
# ---------------------------------------------------------------------------


def _md(value: Any) -> str:
    return " ".join(str(value).split()).replace("|", "\\|")


def _table(header: Sequence[str], rows: Iterable[Sequence[Any]], *, text_columns: int) -> list[str]:
    align = ["---"] * text_columns + ["---:"] * (len(header) - text_columns)
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(align) + "|"]
    lines += ["| " + " | ".join(_md(value) for value in row) + " |" for row in rows]
    return lines


def _num(value: float | None, digits: int, *, signed: bool = False) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.{digits}f}" if signed else f"{value:.{digits}f}"


def _mean(values: Iterable[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return math.fsum(known) / len(known) if known else None


def _minus(a: float | None, b: float | None) -> float | None:
    return None if a is None or b is None else a - b


def _active_lora(row: Mapping[str, Any], slot: str) -> tuple[str, float] | None:
    """Return ``(path, strength)``, or None when the slot is a true base."""
    strength = float(row.get(f"{slot}_strength") or 0.0)
    return None if strength == 0.0 else (str(row.get(slot) or "unnamed"), strength)


def _lora_label(row: Mapping[str, Any]) -> str:
    parts = []
    for slot in ("lora", "lora2"):
        active = _active_lora(row, slot)
        if active is not None:
            name = active[0].replace("\\", "/").rsplit("/", 1)[-1].removesuffix(".safetensors")
            parts.append(f"{name} @ {active[1]:g}")
    return " + ".join(parts) or "base"


def _config_key(row: Mapping[str, Any]) -> tuple[Any, ...]:
    """Everything that defines a cell except its seed. LoRA slots come last."""
    return (
        row.get("slug"),
        row.get("unet") or row.get("host"),
        row.get("res_arm"),
        row.get("sampler_arm"),
        row.get("prompt_arm"),
        row.get("prompt_sha256"),
        _active_lora(row, "lora"),
        _active_lora(row, "lora2"),
    )


def _join_rows(
    eval_rows: Sequence[Mapping[str, Any]], manifest_rows: Sequence[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    """Join one-to-one on the still path, in manifest order."""
    high = sys.float_info.max
    scores: dict[str, dict[str, Any]] = {}
    for index, row in enumerate(eval_rows):
        label = f"eval_rows[{index}]"
        key = readiness._norm_eval_path(readiness._required_text(dict(row), "still_path", label))
        if key in scores:
            raise LabBenchError(f"{label}.still_path is a duplicate: {row['still_path']}")
        metrics: dict[str, Any] = {
            field: readiness._bounded_number(row.get(field), f"{label}.{field}", 0, top)
            for field, top in (("lap1024", high), ("spec_clip_pct", 100), ("noise_proxy", high))
        }
        for field in ("cos_auth", "cos_auth_max"):
            value = row.get(field)
            low, top = readiness.IDENTITY_FIELD_RANGES[field]
            metrics[field] = (
                None
                if value is None
                else readiness._bounded_number(value, f"{label}.{field}", low, top)
            )
        scores[key] = metrics
    joined: list[dict[str, Any]] = []
    for index, row in enumerate(manifest_rows):
        label = f"manifest_rows[{index}]"
        path = readiness._required_text(dict(row), "still_path", label)
        metrics = scores.pop(readiness._norm_eval_path(path), None)
        if metrics is None:
            raise LabBenchError(f"{label} has no unique eval row: {path}")
        joined.append({**row, **metrics})
    if scores:
        raise LabBenchError(f"eval rows are missing from the manifest: {sorted(scores)}")
    if not joined:
        raise LabBenchError("cannot report on zero stills")
    return joined


def _lora_deltas(
    rows: Sequence[dict[str, Any]],
) -> tuple[list[tuple[dict[str, Any], dict[str, Any], str]], list[str]]:
    """Pair each strength-1.0 slot with the same cell at 0.0 in that slot only."""
    index = {(_config_key(row), row.get("seed")): row for row in rows}
    pairs: list[tuple[dict[str, Any], dict[str, Any], str]] = []
    unpaired: list[str] = []
    for row in rows:
        key = _config_key(row)
        slots = [
            (offset, slot)
            for offset, slot in ((-2, "lora"), (-1, "lora2"))
            if key[offset] is not None and key[offset][1] == 1.0
        ]
        found = False
        for offset, slot in slots:
            base_key = list(key)
            base_key[offset] = None
            base = index.get((tuple(base_key), row.get("seed")))
            if base is not None:
                pairs.append((row, base, slot))
                found = True
        if slots and not found:
            unpaired.append(_cell_name(row))
    return pairs, unpaired


def _cell_name(row: Mapping[str, Any]) -> str:
    return str(row.get("id") or Path(str(row["still_path"])).stem)


def render_bench_markdown(
    eval_rows: Sequence[Mapping[str, Any]],
    manifest_rows: Sequence[Mapping[str, Any]],
    *,
    title: str,
    eps_floor: float = 0.03,
    spec_clip_max: float = 0.2,
) -> str:
    """Render the bench report. Same rows in, same bytes out.

    The noise floor is ``max(eps_floor, |seedA - seedB|)`` on ``cos_auth``,
    taking the widest spread among cells that differ only by seed.
    """
    readiness._bounded_number(eps_floor, "eps_floor", 0, 2)
    readiness._bounded_number(spec_clip_max, "spec_clip_max", 0, 100)
    rows = _join_rows(eval_rows, manifest_rows)

    def gate(value: float, scene_class: Any = None) -> str:
        if value <= spec_clip_max:
            return "PASS"
        scene = str(scene_class).strip() if isinstance(scene_class, str) else ""
        if scene in SPEC_CLIP_ADVISORY_SCENES:
            return "ADVISORY"
        return "**FAIL**"

    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(_config_key(row), []).append(row)
    if any(len({row.get("seed") for row in members}) != len(members) for members in groups.values()):
        raise LabBenchError("two stills share every bench setting and the seed")

    spreads: list[tuple[float, list[dict[str, Any]]]] = []
    group_table = []
    for members in groups.values():
        scored = [row["cos_auth"] for row in members if row["cos_auth"] is not None]
        spread = round(max(scored) - min(scored), 6) if len(scored) > 1 else None
        if spread is not None:
            spreads.append((spread, members))
        head = members[0]
        group_table.append(
            (
                head.get("slug"), head.get("host"), head.get("res_arm"), head.get("sampler_arm"),
                head.get("prompt_arm"), _lora_label(head), len(members), len(scored),
                _num(_mean(scored), 4), _num(spread, 4),
                _num(_mean(row["lap1024"] for row in members), 1),
                _num(_mean(row["spec_clip_pct"] for row in members), 4),
                _num(_mean(row["noise_proxy"] for row in members), 2),
                _num(_mean(row.get("elapsed_s") for row in members), 2),
            )
        )
    widest = max(spreads, key=lambda item: item[0], default=None)
    eps = max(float(eps_floor), widest[0]) if widest else float(eps_floor)

    pairs, unpaired = _lora_deltas(rows)
    delta_table = []
    for row, base, slot in pairs:
        delta = _minus(row["cos_auth"], base["cos_auth"])
        if delta is None:
            verdict = "n/a"
        else:
            verdict = "above ε" if round(abs(delta), 6) > eps else "within ε"
        delta_table.append(
            (
                _cell_name(row), _cell_name(base), slot, verdict, row.get("seed"),
                _num(base["cos_auth"], 4), _num(row["cos_auth"], 4), _num(delta, 4, signed=True),
                _num(_minus(row["lap1024"], base["lap1024"]), 1, signed=True),
                _num(_minus(row["spec_clip_pct"], base["spec_clip_pct"]), 4, signed=True),
                _num(_minus(row["noise_proxy"], base["noise_proxy"]), 2, signed=True),
            )
        )

    failed = [
        _cell_name(row)
        for row in rows
        if row["spec_clip_pct"] > spec_clip_max
        and gate(row["spec_clip_pct"], row.get("scene_class")) == "**FAIL**"
    ]
    advisory = [
        _cell_name(row)
        for row in rows
        if row["spec_clip_pct"] > spec_clip_max
        and gate(row["spec_clip_pct"], row.get("scene_class")) == "ADVISORY"
    ]
    unscored_rows = [row for row in rows if row["cos_auth"] is None]
    seeds = sorted({row["seed"] for row in rows if row.get("seed") is not None})
    lines = [f"# {_md(title)}", ""]
    lines.append(
        f"- Stills: {len(rows)} ({len(groups)} configurations, {len(seeds)} seed"
        f"{'' if len(seeds) == 1 else 's'})"
    )
    lines.append(
        f"- Highlight clip gate (`spec_clip_pct` ≤ {spec_clip_max:g}): "
        f"{len(rows) - len(failed) - len(advisory)} PASS, {len(failed)} FAIL"
        + (f" ({_md(', '.join(failed))})" if failed else "")
        + (f", {len(advisory)} ADVISORY ({_md(', '.join(advisory))})" if advisory else "")
    )
    if widest:
        source = " / ".join(_cell_name(row) for row in widest[1])
        lines.append(
            f"- Noise floor ε = max({eps_floor:.4f}, {widest[0]:.4f}) = **{eps:.4f}** `cos_auth` "
            f"(widest seed spread: {_md(source)})"
        )
    else:
        lines.append(
            f"- Noise floor ε = **{eps:.4f}** `cos_auth` (the fixed floor; no scored seed "
            "repeats to measure)"
        )

    lines += ["", "## Per-cell results", ""]
    lines += _table(
        ("Cell", "Slug", "Host", "Res", "Sampler", "Prompt", "LoRA", "Clip gate", "Seed", "s",
         "cos_auth", "cos_auth_max", "lap1024", "spec%", "noise"),
        (
            (
                _cell_name(row), row.get("slug"), row.get("host"), row.get("res_arm"),
                row.get("sampler_arm"), row.get("prompt_arm"), _lora_label(row),
                gate(row["spec_clip_pct"], row.get("scene_class")),
                row.get("seed"), _num(row.get("elapsed_s"), 2),
                _num(row["cos_auth"], 4), _num(row["cos_auth_max"], 4), _num(row["lap1024"], 1),
                _num(row["spec_clip_pct"], 4), _num(row["noise_proxy"], 2),
            )
            for row in rows
        ),
        text_columns=8,
    )

    lines += ["", "## Group averages", "", "Cells that differ only by seed are averaged.", ""]
    lines += _table(
        ("Slug", "Host", "Res", "Sampler", "Prompt", "LoRA", "n", "scored", "avg cos_auth",
         "seed spread", "avg lap1024", "avg spec%", "avg noise", "avg s"),
        group_table,
        text_columns=6,
    )

    lines += ["", "## LoRA steering (1.0 - 0.0)", ""]
    if delta_table:
        lines.append("Each pair shares every other setting and the seed.")
        lines.append("")
        lines += _table(
            ("1.0 cell", "0.0 cell", "Slot", "Identity", "Seed", "cos 0.0", "cos 1.0", "Δ cos_auth",
             "Δ lap1024", "Δ spec%", "Δ noise"),
            delta_table,
            text_columns=4,
        )
    else:
        lines.append("No matched 1.0 / 0.0 pairs in this bench.")
    if unpaired:
        lines += ["", f"1.0 cells without a matched 0.0 base: {_md(', '.join(unpaired))}."]

    lines += ["", "## Caveats", ""]
    repeated = sum(len(members) > 1 for members in groups.values())
    if repeated == 0:
        scope = (
            "Single-seed scope: no configuration was repeated on a second seed. "
            "Do not promote a setting from one still."
        )
    else:
        most = max(len(members) for members in groups.values())
        scope = (
            f"Multi-seed scope: {repeated} of {len(groups)} configurations have repeats, "
            f"with at most {most} seeds each."
            + (" The rest are single stills." if repeated < len(groups) else "")
        )
    lines.append(f"- {scope} Seeds: {', '.join(str(seed) for seed in seeds) or 'not recorded'}.")
    lines.append(
        "- `lap1024` and `noise_proxy` use the `LANCZOS` + Gaussian method in "
        "`scripts/rly_lab_readiness.py` (long edge 1024, sigma 1.0). Do not compare them with "
        "`INTER_AREA` + median-blur numbers."
    )
    lines.append(
        "- `cos_auth` is ArcFace similarity to the author centroid. ε applies to `cos_auth` only."
    )
    if unscored_rows:
        bits = []
        for row in unscored_rows:
            name = _cell_name(row)
            extras = [
                str(row[key])
                for key in ("identity_status", "fail_reason")
                if row.get(key)
            ]
            bits.append(f"{name} ({', '.join(extras)})" if extras else name)
        lines.append(
            f"- No ArcFace score for: {_md(', '.join(bits))}. "
            "These stills are left out of `cos_auth` averages and deltas."
        )
    lines.append(
        "- These metrics rank cells. A human eye read is still required before any default changes."
    )
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Bench run
# ---------------------------------------------------------------------------


def _log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _validated_payload(plan: Mapping[str, Any], *, dry_run: bool) -> dict[str, Any]:
    return {
        "schema": VALIDATED_SCHEMA,
        "dry_run": dry_run,
        "title": plan["title"],
        "plan": str(plan["plan_path"]),
        "plan_sha256": plan["plan_sha256"],
        "lab_manifest_sha256": plan["lab_manifest_sha256"],
        "prompts_sha256": plan["prompts_sha256"],
        "allow_legacy_v1": plan.get("allow_legacy_v1", False),
        "required_classes": plan["required_classes"],
        "cell_count": len(plan["cells"]),
        "cells": [
            {key: value for key, value in cell.items() if key != "graph"} for cell in plan["cells"]
        ],
    }


def _render_all(
    plan: Mapping[str, Any], base: str, stills_path: Path, *, timeout_s: float
) -> list[dict[str, Any]]:
    """Render in plan order, saving the manifest after every finished still."""
    cells = plan["cells"]
    rows: list[dict[str, Any]] = []

    def save(status: str, error: str | None = None) -> None:
        payload = {
            "schema": STILLS_SCHEMA,
            "title": plan["title"],
            "plan_sha256": plan["plan_sha256"],
            "status": status,
            "planned": len(cells),
            "stills": rows,
        }
        if error is not None:
            payload["error"] = error
        workflow.atomic_write_json(stills_path, payload)

    client_id = f"rly-lab-bench-{uuid.uuid4()}"
    current = cells[0]["id"]
    save("running")
    try:
        for index, cell in enumerate(cells):
            current = cell["id"]
            if index:
                _check_idle(base)
            row = _render_cell(base, cell, client_id=client_id, timeout_s=timeout_s)
            rows.append(row)
            save("running")
            _log(f"[{index + 1}/{len(cells)}] {current} {row['elapsed_s']}s {row['still_path']}")
    except BaseException as exc:  # Ctrl+C must also leave an honest manifest
        save("aborted", f"{current}: {exc or type(exc).__name__}")
        if isinstance(exc, Exception):
            raise LabBenchError(
                f"bench aborted at cell {current} ({len(rows)}/{len(cells)} stills kept in "
                f"{stills_path}): {exc}"
            ) from exc
        raise
    save("complete")
    return rows


def _score_identity(
    plan: Mapping[str, Any], rows: Sequence[dict[str, Any]], out_dir: Path, cache_dir: Path
) -> list[Path]:
    """Write one ArcFace report per character, on the CPU."""
    import rly_identity_eval as identity

    embed = identity.make_insightface_embedder(device="cpu")
    reports: list[Path] = []
    for slug in sorted({row["slug"] for row in rows}):
        report = identity.evaluate_images(
            plan["author_dirs"][slug],
            [
                {"id": row["id"], "slug": slug, "still_path": row["still_path"]}
                for row in rows
                if row["slug"] == slug
            ],
            cache_dir=cache_dir,
            embed_fn=embed,
            device="cpu",
            character_key=slug,
        )
        path = out_dir / f"arcface_{slug}.json"
        identity.atomic_write_json(path, report)
        reports.append(path)
    return reports


def _attach_identity_diagnostics(
    rows: Sequence[dict[str, Any]], report_paths: Sequence[Path]
) -> None:
    """Copy optional identity fail fields onto stills rows for RESULTS.md."""
    index: dict[str, dict[str, Any]] = {}
    for report_path in report_paths:
        report = readiness._load_strict_json_object(Path(report_path), "identity report")
        for item in report.get("rows") or []:
            if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                continue
            index[readiness._norm_eval_path(item["path"])] = item
    for row in rows:
        path = row.get("still_path")
        if not isinstance(path, str):
            continue
        ident = index.get(readiness._norm_eval_path(path))
        if ident is None:
            continue
        for key in ("identity_status", "fail_reason", "face_count", "det_score"):
            if key in ident:
                row[key] = ident[key]


def _write_matrix(
    lab_eval: Path, stills_path: Path, rows: Sequence[dict[str, Any]], output: Path, title: str
) -> None:
    payload = xy_matrix.build_lab_xy_payload(lab_eval, stills_path, title=title)
    # Without this axis a base still and its LoRA still are indistinguishable.
    labels = {row["still_path"]: _lora_label(row) for row in rows}
    order: dict[str, int] = {}
    for item in payload["items"]:
        label = labels[item["path"]]
        item["lora"] = label
        item["lora_order"] = order.setdefault(label, len(order))
        item["label"] = f"{item['label']} · {label}"
    payload["axes"].append({"id": "lora", "label": "LoRA", "order_key": "lora_order"})
    payload["filters"].append("lora")
    xy_matrix.write_matrix_html(payload, output, link_mode="file")


def _review_lane_script(root: Path) -> Path:
    return root.parent / REVIEW_LANE_REL


def _run_review_lane(root: Path, stills_path: Path, lab_eval: Path, out_dir: Path) -> None:
    output = out_dir / "review_out"
    proc = subprocess.run(
        [
            sys.executable, str(_review_lane_script(root)),
            "--source", "rly_manifest",
            "--manifest-json", str(stills_path),
            "--rly-roster", str(_adult_roster_file(root)),
            "--lab-eval-jsonl", str(lab_eval),
            "--output-dir", str(output),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=REVIEW_TIMEOUT_S,
        check=False,
    )
    if proc.returncode != 0 or not (output / "review_summary.json").is_file():
        detail = (proc.stderr or proc.stdout or "").strip()[-2000:]
        raise LabBenchError(f"review lane failed (exit {proc.returncode}): {detail}")


def _check_live_runtime(plan: Mapping[str, Any], *, skip_review_lane: bool) -> None:
    """Find scoring problems before any GPU time is spent."""
    missing = [name for name in LIVE_MODULES if importlib.util.find_spec(name) is None]
    if missing:
        raise LabBenchError(
            f"live mode needs {', '.join(missing)}; run it with "
            r"ComfyUI-Art\.venv\Scripts\python.exe"
        )
    script = _review_lane_script(plan["repo_root"])
    if not skip_review_lane and not script.is_file():
        raise LabBenchError(f"review lane not found: {script} (pass --skip-review-lane to omit it)")


def run_bench(
    plan_path: Path | str,
    out_dir: Path | str,
    *,
    dry_run: bool = True,
    comfy_url: str = DEFAULT_COMFY_URL,
    cache_dir: Path | str | None = None,
    skip_review_lane: bool = False,
    repo_root: Path | str | None = None,
    timeout_s: float = RENDER_TIMEOUT_S,
) -> dict[str, Any]:
    """Validate a plan and, when ``dry_run`` is False, render and score it."""
    base = _loopback_base_url(comfy_url)
    plan = load_bench_plan(plan_path, repo_root=repo_root)
    out = Path(out_dir).resolve()
    validated_path = out / "plan_validated.json"
    stills_path = out / "stills_manifest.json"
    if plan["plan_path"].resolve() in (validated_path, stills_path):
        raise LabBenchError("the plan file would be overwritten; choose another --out-dir")
    if stills_path.exists():
        raise LabBenchError(f"{out} already holds a bench run; choose a new --out-dir")
    workflow.atomic_write_json(validated_path, _validated_payload(plan, dry_run=dry_run))
    summary: dict[str, Any] = {
        "ok": True,
        "dry_run": dry_run,
        "cells": len(plan["cells"]),
        "plan_validated": str(validated_path),
    }
    if dry_run:
        return summary

    _check_live_runtime(plan, skip_review_lane=skip_review_lane)
    _check_idle(base)
    check_comfy_live_nodes(base, plan["required_classes"])
    rows = _render_all(plan, base, stills_path, timeout_s=timeout_s)

    lab_eval = out / "lab_eval.jsonl"
    matrix = out / "matrix.html"
    results = out / "RESULTS.md"
    try:
        reports = _score_identity(
            plan, rows, out, Path(cache_dir) if cache_dir is not None else out / "arcface_cache"
        )
        _attach_identity_diagnostics(rows, reports)
        readiness.export_lab_eval_jsonl(
            stills_path, lab_eval, identity_reports=reports, repo_root=plan["repo_root"]
        )
        eval_rows = [json.loads(line) for line in lab_eval.read_text("utf-8").splitlines()]
        xy_matrix.atomic_write_text(
            results,
            render_bench_markdown(
                eval_rows, rows, title=plan["title"], spec_clip_max=plan["spec_clip_max"]
            ),
        )
        _write_matrix(lab_eval, stills_path, rows, matrix, plan["title"])
        if not skip_review_lane:
            _run_review_lane(plan["repo_root"], stills_path, lab_eval, out)
    except Exception as exc:
        raise LabBenchError(
            f"all {len(rows)} stills rendered, but scoring failed: {exc}. The stills are listed in "
            f"{stills_path}; finish with steps 3-5 of docs/rly/BENCH_METHODOLOGY.md"
        ) from exc
    summary.update(
        stills_manifest=str(stills_path),
        lab_eval=str(lab_eval),
        matrix=str(matrix),
        results=str(results),
        review_lane=None if skip_review_lane else str(out / "review_out"),
    )
    return summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--plan", required=True, type=Path, help=f"{PLAN_SCHEMA} JSON")
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument(
        "--dry-run", action="store_true",
        help="validate only; without this flag the bench renders on the GPU",
    )
    parser.add_argument("--comfy-url", default=DEFAULT_COMFY_URL, help="loopback only")
    parser.add_argument(
        "--cache-dir", type=Path, default=None,
        help="author centroid cache to share between runs (default: OUT/arcface_cache)",
    )
    parser.add_argument(
        "--skip-review-lane", action="store_true", help="do not run the .102 CPU review lane"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        summary = run_bench(
            args.plan,
            args.out_dir,
            dry_run=args.dry_run,
            comfy_url=args.comfy_url,
            cache_dir=args.cache_dir,
            skip_review_lane=args.skip_review_lane,
        )
    except cast_paths.CastPathError as exc:
        print(json.dumps({"ok": False, "errors": [str(exc)]}))
        return 2
    except (ValueError, TypeError, RuntimeError, OSError) as exc:
        print(json.dumps({"ok": False, "errors": [str(exc)]}))
        return 2
    print(json.dumps(summary, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
