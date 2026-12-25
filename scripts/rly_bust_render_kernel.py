"""Convert, patch, and render RLY still graphs against ComfyUI-Art."""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import warnings
from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from glob import escape
from http.client import HTTPException
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any

from PIL import Image

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

import rly_cast_paths as _cast_paths  # noqa: E402

__all__ = [
    "StillResult",
    "check_comfy_idle",
    "convert_rly_still_workflow",
    "patch_rly_still",
    "render_still",
    "run_manifest_lane",
    "verify_png",
]

_REPO_ROOT = Path(__file__).resolve().parent.parent
_ART = "http://127.0.0.1:8188"
_COMFY_ROOT = _REPO_ROOT / "ComfyUI-Art"
_MEDIA_ROOT = _REPO_ROOT.parent / ".121_Studio_Media" / ".01_StudioShoot"
_WORKFLOW = (
    _COMFY_ROOT / "user" / "default" / "workflows" / "Bench" / "RLY"
    / "RLY_Character_Still.json"
)
_CONVERTER_PATH = Path(__file__).resolve().parent / "workflow_ui_to_api.py"
_AUTHOR_SHELF = _REPO_ROOT / "Models" / "loras" / "Krea2" / "characters" / "RLY_Thot"
_ROUTER_PYTHON = Path(r"E:\.000_Repos\Chromatic_Router\.venv\Scripts\python.exe")
_INVALID_IMAGE = (OSError, SyntaxError, ValueError, Image.DecompressionBombError)
_PNG_END = bytes.fromhex("00000000 49454e44 ae426082")
_REQUIRED_STILL_NODES = (
    "Chromatic_RLYCharacter",
    "Chromatic_PromptSlot[subject]",
    "Chromatic_PromptSlot[action]",
    "sampler",
    "EmptySD3LatentImage",
    "SaveImage",
)
_PRESERVED_ON_REUSE = ("prompt_id", "elapsed_s", "subject_prompt", "review_status", "lora_strength")
_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
_ZONE_INPUTS = ("z1_framing", "z2_pose", "z3_identity", "z4_volume", "z5_finish")
_CORE_PROMPT_SLOTS = frozenset({"subject", "action"})
_LEGACY_S0_SAMPLER = "euler"
_LEGACY_S0_SCHEDULER = "simple"
_S2_SCHEDULERS = frozenset({"beta", "beta57", "beta_57"})
_S0_TOTAL_STEPS = 12
_FTYP_VIDEO_BRANDS = frozenset(
    {
        b"isom",
        b"iso2",
        b"mp41",
        b"mp42",
        b"qt  ",
        b"M4V ",
        b"avc1",
        b"mp71",
        b"f4v ",
        b"3gp4",
        b"3gp5",
        b"3g2a",
        b"3gp6",
    }
)


@dataclass(frozen=True)
class StillResult:
    name: str
    path: Path
    prompt_id: str | None
    reused: bool
    elapsed_s: float
    verified: bool


def _get_json(endpoint: str, *, timeout: float) -> Any:
    with urllib.request.urlopen(f"{_ART}/{endpoint}", timeout=timeout) as response:
        return json.load(response)


def _read_queue() -> object:
    return _get_json("queue", timeout=10)


def _run_router_status() -> subprocess.CompletedProcess[str]:
    if not _ROUTER_PYTHON.is_file():
        raise RuntimeError(f"Chromatic_Router venv python is missing: {_ROUTER_PYTHON}")
    return subprocess.run(
        [str(_ROUTER_PYTHON), "-m", "chromatic_router", "status"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def check_comfy_idle(
    router_runner: Callable[[], subprocess.CompletedProcess[str]] = _run_router_status,
    queue_reader: Callable[[], object] = _read_queue,
) -> dict[str, Any]:
    """Check the decoded Art queue and ADR 0039 router status before submission."""
    try:
        queue = queue_reader()
    except (OSError, ValueError, HTTPException) as exc:
        raise RuntimeError(f"ComfyUI-Art queue could not be read: {exc}") from exc
    if not isinstance(queue, dict):
        raise RuntimeError("ComfyUI-Art queue must be a JSON object")
    running = queue.get("queue_running")
    pending = queue.get("queue_pending")
    if not isinstance(running, list) or not isinstance(pending, list):
        raise RuntimeError("ComfyUI-Art queue_running and queue_pending must both be JSON arrays")
    if running or pending:
        raise RuntimeError(
            f"ComfyUI-Art :8188 is busy (running={len(running)}, pending={len(pending)})"
        )

    try:
        proc = router_runner()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"Chromatic_Router status could not be read: {exc}") from exc
    stdout = (proc.stdout or "").strip()
    if proc.returncode != 0 or not stdout:
        raise RuntimeError(
            "Chromatic_Router status could not be read "
            f"(returncode={proc.returncode}, stdout_empty={not stdout})"
        )
    try:
        data = json.loads(stdout)
    except ValueError as exc:
        raise RuntimeError(f"Chromatic_Router status could not be parsed: {exc}") from exc
    if not isinstance(data, dict):
        raise RuntimeError("Chromatic_Router status must be a JSON object")
    holder = data.get("holder")
    if holder not in ("idle", "comfy"):
        raise RuntimeError(f"Chromatic_Router holder must be idle or comfy: {holder!r}")
    device = data.get("device")
    return {
        "queue_running": len(running),
        "queue_pending": len(pending),
        "router_holder": holder,
        "device_vram_used_mib": device.get("memory_used_mib") if isinstance(device, dict) else None,
    }


def convert_rly_still_workflow(
    workflow_path: Path = _WORKFLOW,
    *,
    object_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Convert the RLY Character Still UI graph using Art's node definitions."""
    spec = spec_from_file_location("workflow_ui_to_api", _CONVERTER_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load workflow converter: {_CONVERTER_PATH}")
    converter = module_from_spec(spec)
    spec.loader.exec_module(converter)
    if object_info is None:
        object_info = _get_json("object_info", timeout=30)
    return converter.convert_path(workflow_path, object_info)


def _recipe_knob(recipe: dict[str, Any], key: str, override: Any) -> Any:
    """Prefer an explicit kwarg; otherwise take a non-None recipe field."""
    if override is not None:
        return override
    value = recipe.get(key)
    return None if value is None else value


def _finite_zone(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RuntimeError(
            f"RLY zone {label} must be a finite float in [0.0, 2.0], got {value!r}"
        )
    number = float(value)
    if not math.isfinite(number) or number < 0.0 or number > 2.0:
        raise RuntimeError(
            f"RLY zone {label} must be a finite float in [0.0, 2.0], got {value!r}"
        )
    return number


_ZONE_MAPPING_KEYS = frozenset(
    {f"Z{index}" for index in range(1, 6)} | {f"z{index}" for index in range(1, 6)}
)


def _normalize_zones(
    zones: Sequence[float] | Mapping[str, float],
) -> tuple[float, float, float, float, float]:
    if isinstance(zones, Mapping):
        extra = [key for key in zones if key not in _ZONE_MAPPING_KEYS]
        if extra:
            raise RuntimeError(
                "RLY zones mapping has unknown keys: "
                + ", ".join(repr(key) for key in extra)
            )
        values: list[float] = []
        for index in range(1, 6):
            upper = f"Z{index}"
            lower = f"z{index}"
            has_upper = upper in zones
            has_lower = lower in zones
            if not has_upper and not has_lower:
                raise RuntimeError(f"RLY zones mapping is missing {upper}/{lower}")
            if has_upper and has_lower and zones[upper] != zones[lower]:
                raise RuntimeError(
                    f"RLY zones mapping has conflicting {upper} and {lower} values"
                )
            raw = zones[upper] if has_upper else zones[lower]
            values.append(_finite_zone(raw, upper))
        return (values[0], values[1], values[2], values[3], values[4])
    if isinstance(zones, (str, bytes)) or not isinstance(zones, Sequence):
        raise RuntimeError("RLY zones must be a 5-element sequence or a Z1..Z5 mapping")
    if len(zones) != 5:
        raise RuntimeError(f"RLY zones sequence must have length 5, got {len(zones)}")
    normalized = tuple(
        _finite_zone(value, f"Z{index}") for index, value in enumerate(zones, start=1)
    )
    return (normalized[0], normalized[1], normalized[2], normalized[3], normalized[4])


def _looks_like_model_path(value: Any) -> bool:
    if not isinstance(value, str) or not value:
        return False
    lowered = value.lower()
    return ".safetensors" in lowered or ".gguf" in lowered


def _token(value: Any) -> str:
    return str(value).strip().lower() if value is not None else ""


def _prompt_slot_override(recipe: Mapping[str, Any], slot: Any) -> Any:
    if not isinstance(slot, str) or not slot:
        return None
    slots = recipe.get("prompt_slots")
    if isinstance(slots, Mapping) and slot in slots:
        return slots[slot]
    return None


def _legacy_s0_recipe(recipe: Mapping[str, Any]) -> bool:
    return (
        _token(recipe.get("sampler")) == _LEGACY_S0_SAMPLER
        and _token(recipe.get("scheduler")) == _LEGACY_S0_SCHEDULER
    )


def _patch_custom_sampler_knobs(patched: dict[str, Any], recipe: Mapping[str, Any]) -> None:
    """Apply recipe sampling knobs onto a SamplerCustomAdvanced graph.

    S2 contract:
    - Always write ``recipe["cfg"]`` onto every ``CFGGuider``.
    - Write ``recipe["sampler"]`` onto every ``KSamplerSelect`` when the recipe
      is S2-compatible.
    - Write ``recipe["scheduler"]`` / ``recipe["steps"]`` onto ``BasicScheduler``
      nodes when present and the recipe is S2-compatible.
    - On ``BetaSamplingScheduler`` (S2 beta57), map ``s2_pass1_steps`` /
      ``s2_pass2_steps`` when set; otherwise map ``recipe["steps"]`` onto pass 1
      only when it is not the legacy S0 total ``12``.
    - Live bust recipes still carry ``euler`` / ``simple`` / ``12``. Those S0
      knobs are incompatible with the locked S2 graph, so the graph defaults
      stay in place unless ``recipe["s2_strict"]`` is true, which raises
      ``ValueError``. Mixed pairs such as ``dpmpp_sde`` + ``simple`` always
      raise ``ValueError``.
    """
    has_custom = any(
        node.get("class_type") == "SamplerCustomAdvanced" for node in patched.values()
    )
    if not has_custom:
        return

    sampler = recipe.get("sampler")
    scheduler = recipe.get("scheduler")
    steps = recipe.get("steps")
    cfg = recipe.get("cfg")
    sampler_tok = _token(sampler)
    scheduler_tok = _token(scheduler)
    legacy = _legacy_s0_recipe(recipe)
    strict = recipe.get("s2_strict") is True

    if legacy:
        if strict:
            raise ValueError(
                "S2 SamplerCustomAdvanced graph received legacy euler/simple; "
                "pass an S2-compatible sampler/scheduler, or leave recipe['s2_strict'] "
                "unset so live bust recipes keep the graph defaults"
            )
        apply_sampler = False
        apply_scheduler = False
        apply_steps = False
    else:
        if sampler_tok == _LEGACY_S0_SAMPLER or scheduler_tok == _LEGACY_S0_SCHEDULER:
            raise ValueError(
                "S2 SamplerCustomAdvanced graph received incompatible "
                f"sampler/scheduler: sampler={sampler!r}, scheduler={scheduler!r}"
            )
        if scheduler_tok and scheduler_tok not in _S2_SCHEDULERS:
            has_basic = any(
                node.get("class_type") == "BasicScheduler" for node in patched.values()
            )
            if not has_basic:
                raise ValueError(
                    "S2 SamplerCustomAdvanced graph received incompatible "
                    f"scheduler {scheduler!r}; expected beta57/beta or a BasicScheduler node"
                )
        apply_sampler = bool(sampler_tok)
        apply_scheduler = bool(scheduler_tok)
        apply_steps = steps is not None

    beta_nodes: list[dict[str, Any]] = []
    for node in patched.values():
        class_type = node.get("class_type")
        inputs = node.setdefault("inputs", {})
        if class_type == "CFGGuider" and cfg is not None:
            inputs["cfg"] = cfg
        elif class_type == "KSamplerSelect" and apply_sampler:
            inputs["sampler_name"] = sampler
        elif class_type == "BasicScheduler":
            if apply_scheduler:
                inputs["scheduler"] = scheduler
            if apply_steps:
                inputs["steps"] = steps
        elif class_type == "BetaSamplingScheduler":
            beta_nodes.append(node)

    if not beta_nodes or legacy:
        return

    pass1_steps = recipe.get("s2_pass1_steps")
    pass2_steps = recipe.get("s2_pass2_steps")
    if pass1_steps is None and apply_steps and steps != _S0_TOTAL_STEPS:
        pass1_steps = steps
    ordered = sorted(
        beta_nodes,
        key=lambda node: (
            node.get("inputs", {}).get("steps")
            if isinstance(node.get("inputs", {}).get("steps"), (int, float))
            else 0
        ),
    )
    if pass1_steps is not None and ordered:
        ordered[0].setdefault("inputs", {})["steps"] = pass1_steps
    if pass2_steps is not None and len(ordered) > 1:
        ordered[-1].setdefault("inputs", {})["steps"] = pass2_steps


def _normalize_unet_name(unet_name: Any) -> str:
    if not isinstance(unet_name, str) or not unet_name:
        raise RuntimeError("unet_name must be a non-empty string")
    if unet_name != unet_name.strip():
        raise RuntimeError("unet_name must not have leading or trailing whitespace")
    if "\\" * 2 in unet_name:
        raise RuntimeError("unet_name must use single backslashes")
    if unet_name.startswith("/") or unet_name.startswith("\\"):
        raise RuntimeError("unet_name must be a relative path")
    if len(unet_name) >= 2 and unet_name[1] == ":" and unet_name[0].isalpha():
        raise RuntimeError("unet_name must be a relative path")
    if Path(unet_name).is_absolute():
        raise RuntimeError("unet_name must be a relative path")
    segments = [part for part in unet_name.replace("\\", "/").split("/") if part]
    if any(part == ".." for part in segments):
        raise RuntimeError("unet_name must not contain '..' path segments")
    return unet_name


def patch_rly_still(
    prompt: dict[str, Any],
    *,
    name: str,
    subject: str,
    action: str,
    filename_prefix: str,
    recipe: dict[str, Any],
    include_text_layers: bool | None = None,
    zones: Sequence[float] | Mapping[str, float] | None = None,
    unet_name: str | None = None,
) -> dict[str, Any]:
    """Return a patched RLY still graph.

    An optional recipe plate overrides the default. Optional `include_text_layers`,
    `zones`, and `unet_name` may be passed as keyword arguments or supplied on
    `recipe`. Missing / `None` values leave template and node defaults untouched.
    `host`, `clip`, `vae`, and `tools` inputs come from the workflow template
    unless `unet_name` is set. Extra `Chromatic_PromptSlot` nodes (`lighting`,
    `style`, and titled wardrobe/anatomy/framing slots) are cleared to `""`
    unless `recipe["prompt_slots"]` supplies that slot. On a
    `SamplerCustomAdvanced` graph, `CFGGuider.cfg` always comes from the recipe;
    S2-compatible `sampler` / `scheduler` / `steps` are patched onto
    `KSamplerSelect` and the scheduler nodes. Legacy bust recipes that still
    carry `euler` / `simple` keep the S2 graph defaults so live callers keep
    working; set `recipe["s2_strict"]` to raise `ValueError` instead. Raises
    RuntimeError if any required node type or prompt slot is missing, if
    optional knobs fail validation, or if `unet_name` is set and the graph does
    not contain exactly one `UNETLoader`.
    """
    resolved_text_layers = _recipe_knob(recipe, "include_text_layers", include_text_layers)
    if resolved_text_layers is not None and not isinstance(resolved_text_layers, bool):
        raise RuntimeError(
            f"include_text_layers must be a bool, got {resolved_text_layers!r}"
        )
    resolved_zones = _recipe_knob(recipe, "zones", zones)
    normalized_zones = None if resolved_zones is None else _normalize_zones(resolved_zones)
    resolved_unet = _recipe_knob(recipe, "unet_name", unet_name)
    if resolved_unet is None:
        host = recipe.get("host")
        if _looks_like_model_path(host):
            resolved_unet = host
    if resolved_unet is not None:
        resolved_unet = _normalize_unet_name(resolved_unet)

    patched = deepcopy(prompt)
    matched: set[str] = set()
    unet_nodes: list[dict[str, Any]] = []
    for node in patched.values():
        inputs = node.setdefault("inputs", {})
        class_type = node.get("class_type")
        if class_type == "Chromatic_RLYCharacter":
            inputs.update(
                character=name,
                strength=recipe["lora_strength"],
                plate=recipe.get("plate", "01.jpg"),
            )
            if resolved_text_layers is not None:
                inputs["include_text_layers"] = resolved_text_layers
            if normalized_zones is not None:
                for input_name, value in zip(_ZONE_INPUTS, normalized_zones, strict=True):
                    inputs[input_name] = value
            matched.add("Chromatic_RLYCharacter")
        elif class_type == "Chromatic_PromptSlot":
            slot = inputs.get("slot")
            if slot == "subject":
                inputs["text"] = subject
                matched.add("Chromatic_PromptSlot[subject]")
            elif slot == "action":
                inputs["text"] = action
                matched.add("Chromatic_PromptSlot[action]")
            else:
                override = _prompt_slot_override(recipe, slot)
                inputs["text"] = "" if override is None else override
        elif class_type == "KSampler":
            inputs.update(
                seed=recipe["seed"],
                steps=recipe["steps"],
                cfg=recipe["cfg"],
                sampler_name=recipe["sampler"],
                scheduler=recipe["scheduler"],
            )
            matched.add("sampler")
        elif class_type == "RandomNoise":
            inputs["noise_seed"] = recipe["seed"]
            matched.add("sampler")
        elif class_type == "SamplerCustomAdvanced":
            matched.add("sampler")
        elif class_type == "EmptySD3LatentImage":
            inputs.update(width=recipe["width"], height=recipe["height"])
            matched.add("EmptySD3LatentImage")
        elif class_type == "SaveImage":
            inputs["filename_prefix"] = filename_prefix
            matched.add("SaveImage")
        elif class_type == "UNETLoader":
            unet_nodes.append(node)
    missing = [label for label in _REQUIRED_STILL_NODES if label not in matched]
    if missing:
        raise RuntimeError(
            "RLY still graph is missing required node/slot(s): " + ", ".join(missing)
        )
    if resolved_unet is not None:
        if len(unet_nodes) != 1:
            if not unet_nodes:
                raise RuntimeError("RLY still graph is missing required node: UNETLoader")
            raise RuntimeError(
                f"RLY still graph has {len(unet_nodes)} UNETLoader nodes; expected 1"
            )
        unet_nodes[0].setdefault("inputs", {})["unet_name"] = resolved_unet
    _patch_custom_sampler_knobs(patched, recipe)
    return patched


def _is_ftyp_video(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            header = handle.read(12)
    except OSError:
        return False
    return len(header) >= 12 and header[4:8] == b"ftyp" and header[8:12] in _FTYP_VIDEO_BRANDS


def _is_readable_still(path: Path) -> bool:
    if not path.is_file() or _is_ftyp_video(path):
        return False
    try:
        with Image.open(path) as image:
            image.verify()
        return True
    except _INVALID_IMAGE:
        return False


def _safe_character_name(name: Any) -> str:
    if not isinstance(name, str) or not name:
        raise RuntimeError("character name must be a non-empty string")
    if "\x00" in name or ".." in name or "/" in name or "\\" in name:
        raise RuntimeError(f"unsafe character name: {name!r}")
    if Path(name).name != name:
        raise RuntimeError(f"unsafe character name: {name!r}")
    return name


def _resolved_under(path: Path, root: Path) -> Path | None:
    try:
        resolved = path.resolve()
        root_resolved = root.resolve()
    except OSError:
        return None
    if not resolved.is_relative_to(root_resolved):
        return None
    return resolved


def _contained_files(paths: Sequence[Path], root: Path) -> list[Path]:
    contained: list[Path] = []
    for path in paths:
        resolved = _resolved_under(path, root)
        if resolved is None or not resolved.is_file():
            continue
        contained.append(resolved)
    return contained


def _first_readable_name(paths: Sequence[Path], *, root: Path) -> str | None:
    for path in _contained_files(paths, root):
        if path.suffix.lower() in _IMAGE_SUFFIXES and _is_readable_still(path):
            return path.name
    return None


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Fail closed on duplicate JSON keys. Matches lab-readiness parsing."""
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON key: {key!r}")
        out[key] = value
    return out


def _character_slug(safe_name: str, char_dir: Path) -> str:
    """Prefer a safe card slug; otherwise normalize the shelf folder name."""
    card = char_dir / "character.json"
    if card.is_file() and _resolved_under(card, char_dir) is not None:
        try:
            payload = json.loads(
                card.read_text(encoding="utf-8-sig"),
                object_pairs_hook=_reject_duplicate_keys,
            )
        except json.JSONDecodeError:
            payload = None
        except ValueError as exc:
            if "duplicate JSON key" in str(exc):
                raise ValueError(
                    f"character.json has a duplicate JSON key: {card}"
                ) from exc
            payload = None
        except (OSError, UnicodeError, RecursionError):
            payload = None
        if isinstance(payload, dict):
            raw = payload.get("slug")
            if isinstance(raw, str):
                candidate = raw.strip().lower()
                if _cast_paths.is_safe_slug(candidate):
                    return candidate
    return re.sub(r"[\s_-]+", "_", safe_name.strip().lower())


def _author_plate_from_dir(author_dir: Path, containment_root: Path) -> str | None:
    if author_dir.is_dir() and _resolved_under(author_dir, containment_root) is not None:
        return _first_readable_name(
            sorted(author_dir.iterdir()), root=containment_root
        )
    return None


def _warn_missing_plate(safe_name: str, author_dir: Path) -> str:
    warnings.warn(
        f"No valid author plate found for {safe_name!r} in {author_dir}; falling back to '01.jpg'",
        RuntimeWarning,
        stacklevel=3,
    )
    return "01.jpg"


def _first_valid_plate(name: str) -> str:
    safe_name = _safe_character_name(name)
    char_dir = _AUTHOR_SHELF / safe_name
    if _resolved_under(char_dir, _AUTHOR_SHELF) is None and char_dir.exists():
        raise RuntimeError(
            f"character directory for {safe_name!r} resolves outside the author shelf"
        )
    # Chromatic and StudioShoot pickers dual-read author plates from the vault
    # too. This helper therefore returns a basename only; vault-selected names
    # match end-to-end when the picker opens the same resolved folder.
    slug = _character_slug(safe_name, char_dir)
    result = _cast_paths.resolve_author_dir_result(slug, char_dir)
    if result.status == "rejected":
        raise _cast_paths.CastPathError(
            result.reason
            or f"vault author directory for {slug!r} failed containment"
        )
    author_dir = char_dir / "author"
    if result.status == "vault_hit":
        if result.author_dir is None or result.containment_root is None:
            raise _cast_paths.CastPathError(
                f"author directory resolution for {slug!r} is incomplete"
            )
        # Whole-folder vault precedence: an empty vault slug dir stays a vault
        # hit and must not merge shelf author/ or character-folder files.
        author_dir = result.author_dir
        author_hit = _author_plate_from_dir(author_dir, result.containment_root)
        if author_hit is not None:
            return author_hit
        return _warn_missing_plate(safe_name, author_dir)
    if result.status == "shelf_fallback":
        if result.author_dir is not None and result.containment_root is not None:
            author_dir = result.author_dir
            author_hit = _author_plate_from_dir(author_dir, result.containment_root)
            if author_hit is not None:
                return author_hit
    if char_dir.is_dir() and _resolved_under(char_dir, _AUTHOR_SHELF) is not None:
        preview_hit = _first_readable_name(
            sorted(
                path
                for path in char_dir.glob("*.preview.jpg")
                if path.is_file() and not path.name.endswith(".poster.jpg")
            ),
            root=char_dir,
        )
        if preview_hit is not None:
            return preview_hit
        root_hit = _first_readable_name(
            sorted(
                path
                for path in char_dir.iterdir()
                if path.is_file()
                and not path.name.endswith(".preview.jpg")
                and not path.name.endswith(".poster.jpg")
            ),
            root=char_dir,
        )
        if root_hit is not None:
            return root_hit
    return _warn_missing_plate(safe_name, author_dir)


def verify_png(path: Path) -> None:
    """Validate a PNG with Pillow, raising RuntimeError with the file path."""
    try:
        with path.open("rb") as stream:
            with Image.open(stream) as image:
                if image.format != "PNG":
                    raise ValueError(f"expected PNG, found {image.format}")
                image.verify()
            # Pillow stops at the IEND header and may accept a partial checksum.
            stream.seek(-len(_PNG_END), os.SEEK_END)
            if stream.read() != _PNG_END:
                raise ValueError("missing or corrupt PNG IEND chunk")
    except _INVALID_IMAGE as exc:
        raise RuntimeError(f"Cannot verify PNG {path}: {exc}") from exc


def _post_prompt(prompt: dict[str, Any], *, client_id: str) -> dict[str, Any]:
    payload = json.dumps({"prompt": prompt, "client_id": client_id}).encode("utf-8")
    request = urllib.request.Request(
        f"{_ART}/prompt", data=payload, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(body[:2000]) from exc


def _wait_prompt(prompt_id: str, *, timeout: float) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while (remaining := deadline - time.monotonic()) > 0:
        history = _get_json(f"history/{prompt_id}", timeout=min(30, remaining))
        if prompt_id in history:
            entry = history[prompt_id]
            status = entry.get("status") or {}
            if status.get("status_str") == "error":
                raise RuntimeError(json.dumps(status)[:2000])
            if status.get("completed") or entry.get("outputs"):
                return entry
        time.sleep(min(2, max(0, deadline - time.monotonic())))
    raise TimeoutError(f"ComfyUI-Art prompt {prompt_id} did not complete within {timeout}s")


def _output_paths(entry: dict[str, Any]) -> list[Path]:
    paths = []
    comfy_output_root = _COMFY_ROOT / "output"
    for node_out in (entry.get("outputs") or {}).values():
        for item in node_out.get("images") or []:
            relative = Path(item.get("subfolder") or "") / item["filename"]
            media_path = _MEDIA_ROOT / relative
            comfy_path = comfy_output_root / relative
            if media_path.is_file():
                paths.append(media_path)
            elif comfy_path.is_file():
                paths.append(comfy_path)
            else:
                raise RuntimeError(
                    f"ComfyUI-Art output {relative} was not found under "
                    f"{_MEDIA_ROOT} or {comfy_output_root}"
                )
    return paths


def _check_png_size(path: Path, expected_size: tuple[int, int]) -> None:
    try:
        with Image.open(path) as image:
            actual_size = image.size
    except _INVALID_IMAGE as exc:
        raise RuntimeError(f"Cannot read PNG dimensions for {path}: {exc}") from exc
    if actual_size != expected_size:
        raise RuntimeError(
            f"PNG {path} has size {actual_size}, expected {expected_size}"
        )


def render_still(
    *,
    name: str,
    subject: str,
    action: str,
    filename_prefix: str,
    recipe: dict[str, Any],
    reuse_dir: Path,
    reuse_stem: str,
    client_id: str,
    base_prompt: dict[str, Any] | None = None,
    expected_size: tuple[int, int] | None = None,
    timeout: float = 900.0,
    preflight: Callable[[], object] | None = None,
    poster: Callable[..., dict[str, Any]] | None = None,
    waiter: Callable[..., dict[str, Any]] | None = None,
    output_finder: Callable[[dict[str, Any]], Sequence[Path]] | None = None,
    verifier: Callable[[Path], None] | None = None,
) -> StillResult:
    """Reuse the latest valid still or submit one render and verify its result.

    The poster receives `client_id` by keyword, and the waiter receives `timeout`
    by keyword. A verifier can reject a candidate by raising RuntimeError.
    When `expected_size` is provided, reuse candidates whose decoded
    `(width, height)` does not match are skipped.
    """
    verify = verifier if verifier is not None else verify_png
    for path in sorted(reuse_dir.glob(f"{escape(reuse_stem)}_*.png"), reverse=True):
        if not path.is_file():
            continue
        try:
            verify(path)
            if expected_size is not None:
                _check_png_size(path, expected_size)
        except (RuntimeError, OSError, SyntaxError, ValueError):
            continue
        return StillResult(name, path, None, reused=True, elapsed_s=0.0, verified=True)

    (preflight if preflight is not None else check_comfy_idle)()
    if base_prompt is None:
        base_prompt = convert_rly_still_workflow()
    if not recipe.get("plate"):
        recipe = {**recipe, "plate": _first_valid_plate(name)}
    prompt = patch_rly_still(
        base_prompt,
        name=name,
        subject=subject,
        action=action,
        filename_prefix=filename_prefix,
        recipe=recipe,
    )

    post = poster if poster is not None else _post_prompt
    wait = waiter if waiter is not None else _wait_prompt
    find = output_finder if output_finder is not None else _output_paths
    started = time.monotonic()
    queued = post(prompt, client_id=client_id)
    prompt_id = queued.get("prompt_id")
    if (
        queued.get("error")
        or queued.get("node_errors")
        or not isinstance(prompt_id, str)
        or not prompt_id
    ):
        raise RuntimeError(f"ComfyUI-Art did not accept the prompt: {json.dumps(queued)[:2000]}")
    paths = find(wait(prompt_id, timeout=timeout))
    if not paths:
        raise RuntimeError(f"ComfyUI-Art prompt {prompt_id} returned no still output")
    if len(paths) > 1:
        raise RuntimeError(
            f"ComfyUI-Art prompt {prompt_id} returned {len(paths)} outputs; expected 1: "
            + ", ".join(str(p) for p in paths)
        )
    path = paths[0]
    verify(path)
    if expected_size is not None:
        _check_png_size(path, expected_size)
    return StillResult(
        name,
        path,
        prompt_id,
        reused=False,
        elapsed_s=round(time.monotonic() - started, 1),
        verified=True,
    )


def _load_existing_rows(
    out_path: Path,
    row_key: Callable[[dict[str, Any]], Any],
    *,
    rows_key: str = "stills",
) -> dict[Any, dict[str, Any]]:
    if not out_path.is_file():
        return {}
    payload = json.loads(out_path.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict) and isinstance(payload.get(rows_key), list):
        items = payload[rows_key]
    else:
        raise RuntimeError(
            f"Manifest at {out_path} must be a JSON array or an object with a {rows_key!r} array"
        )
    rows: dict[Any, dict[str, Any]] = {}
    for row in items:
        if isinstance(row, dict):
            rows[row_key(row)] = row
    return rows


def _write_manifest(
    out_path: Path,
    rows: list[dict[str, Any]],
    *,
    envelope_builder: Callable[[list[dict[str, Any]]], dict[str, Any]] | None = None,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload: Any = envelope_builder(rows) if envelope_builder is not None else rows
    data = json.dumps(payload, indent=2, allow_nan=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=out_path.parent, prefix=f".{out_path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(data)
        tmp_path.replace(out_path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def _merge_reused_row(
    row: dict[str, Any],
    existing: dict[str, Any] | None,
) -> dict[str, Any]:
    merged = dict(row)
    if existing is not None:
        for field in _PRESERVED_ON_REUSE:
            if field in existing and (existing[field] is not None or field not in merged):
                merged[field] = existing[field]
        # A reused PNG that never recorded lora_strength must not inherit a
        # newly overridden strength from the current run.
        if "lora_strength" not in existing:
            merged.pop("lora_strength", None)
        elif (
            "lora_strength" in row
            and existing.get("lora_strength") != row.get("lora_strength")
        ):
            merged["lora_strength"] = existing["lora_strength"]
    if not merged.get("review_status"):
        merged["review_status"] = "unreviewed"
    return merged


def run_manifest_lane(
    items: Sequence[dict[str, Any]],
    out_path: Path,
    *,
    row_key: Callable[[dict[str, Any]], Any],
    render_item: Callable[
        [dict[str, Any], dict[str, Any] | None], tuple[dict[str, Any], StillResult]
    ],
    rows_key: str = "stills",
    envelope_builder: Callable[[list[dict[str, Any]]], dict[str, Any]] | None = None,
    sort_rows: bool = True,
) -> list[dict[str, Any]]:
    """Run a checkpointed RLY manifest loop without clobbering reused metadata.

    Loads any existing JSON array or `{rows_key: [...]}` object from `out_path`
    keyed by `row_key`, calls `render_item(item, existing_row)` for each item,
    preserves existing `prompt_id`, `elapsed_s`, `subject_prompt`,
    `review_status`, and recorded `lora_strength` when `result.reused` is True
    (defaulting missing `review_status` to `"unreviewed"`; never stamping a
    new overridden `lora_strength` onto a reused row that lacks one), retains
    untouched existing rows on
    subset runs (`--slug` / `--limit`), and atomically checkpoints `out_path`
    on new renders or metadata changes. Skips any pre-loop `check_comfy_idle()`
    so pure-reuse runs work offline; per-miss preflight remains inside
    `render_still()`.
    """
    existing_by_key = _load_existing_rows(out_path, row_key, rows_key=rows_key)

    def _ordered_rows() -> list[dict[str, Any]]:
        if sort_rows:
            return [existing_by_key[k] for k in sorted(existing_by_key)]
        return list(existing_by_key.values())

    for item in items:
        existing = existing_by_key.get(row_key(item))
        row, result = render_item(item, existing)
        if result.reused:
            final_row = _merge_reused_row(row, existing)
            changed = existing is None or final_row != existing
        else:
            final_row = dict(row)
            final_row.setdefault("review_status", "unreviewed")
            changed = True
        existing_by_key[row_key(final_row)] = final_row
        if changed:
            _write_manifest(out_path, _ordered_rows(), envelope_builder=envelope_builder)
    ordered = _ordered_rows()
    if not out_path.is_file():
        _write_manifest(out_path, ordered, envelope_builder=envelope_builder)
    return ordered
