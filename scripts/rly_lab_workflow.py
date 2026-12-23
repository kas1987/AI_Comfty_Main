#!/usr/bin/env python3
"""CPU-only ComfyUI API graph builder for the RLY Krea-2 author A/B lab.

Builds pure API-format graphs for ADR 0046 resolution arms and ADR 0047
sampler arms. Manifests are validated through
``rly_lab_readiness.validate_lab_manifest()``. Node ``class_type`` values
and input keys are checked against the installed ComfyUI-Art Python defs
under ``nodes.py``, ``comfy_extras/``, and ``custom_nodes/``.

True-base LoRA policy (``fences.require_true_strength_zero_base``):
``lora_strength == 0.0`` **omits** ``LoraLoader`` entirely. A LoRA node
with strength 0.0 is not emitted. The optional second LoRA follows the
same rule. Non-zero strength requires a relative
LoRA path with single backslashes, no ``..`` segments, and a non-empty
string.

This module never queues ComfyUI, never touches the GPU, and never
downloads weights.

Usage:
    python scripts/rly_lab_workflow.py build --manifest PATH --res-arm ID \\
        --sampler-arm ID --prompt STR [--unet STR] [--lora STR --lora-strength FLOAT] \\
        [--seed INT] [--out PATH]
    python scripts/rly_lab_workflow.py matrix-dry-run --manifest PATH
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Mapping, Sequence

try:
    from rly_lab_readiness import validate_lab_manifest
except ImportError:  # run as a script from outside scripts/
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from rly_lab_readiness import validate_lab_manifest  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
COMFY_ROOT = REPO_ROOT / "ComfyUI-Art"
DEFAULT_MANIFEST = (
    REPO_ROOT / "docs" / "rly" / "lab_krea2_author_ab" / "lab_manifest.json"
)
DEFAULT_PROMPT = "rly lab dry-run still, adult portrait, natural light"
LDS_CLASS = "LDSKrea2PresetSampler"
LDS_PRESET = "balanced"
LDS_PACK_SAMPLER = "lds_krea_sampler"
TRUE_BASE_POLICY = "omit_lora_loader"
TILE_SIZE = 512
TILE_OVERLAP = 64
TEMPORAL_SIZE = 64
TEMPORAL_OVERLAP = 8
CLIP_TYPE = "krea2"
WEIGHT_DTYPE = "default"
CLIP_DEVICE = "default"
AURA_SAMPLING = "flow"
BETA57_ALPHA = 0.5
BETA57_BETA = 0.7
BETA57_SCHEDULER = "beta57"
SLUG_TOKEN_MAX = 32
SEED_MAX = 2**64 - 1

# Required input keys taken from the installed node defs (verified at build).
NODE_REQUIRED_INPUTS: dict[str, tuple[str, ...]] = {
    "UNETLoader": ("unet_name", "weight_dtype"),
    "CLIPLoader": ("clip_name", "type"),
    "VAELoader": ("vae_name",),
    "LoraLoader": ("model", "clip", "lora_name", "strength_model", "strength_clip"),
    "CLIPTextEncode": ("text", "clip"),
    "ConditioningZeroOut": ("conditioning",),
    "EmptySD3LatentImage": ("width", "height", "batch_size"),
    "KSampler": (
        "model",
        "seed",
        "steps",
        "cfg",
        "sampler_name",
        "scheduler",
        "positive",
        "negative",
        "latent_image",
        "denoise",
    ),
    "VAEDecode": ("samples", "vae"),
    "VAEDecodeTiled": (
        "samples",
        "vae",
        "tile_size",
        "overlap",
        "temporal_size",
        "temporal_overlap",
    ),
    "SaveImage": ("images", "filename_prefix"),
    "ModelSamplingAuraFlow": ("model", "shift"),
    "KSamplerSelect": ("sampler_name",),
    "BasicScheduler": ("model", "scheduler", "steps", "denoise"),
    "BetaSamplingScheduler": ("model", "steps", "alpha", "beta"),
    "SplitSigmas": ("sigmas", "step"),
    "RandomNoise": ("noise_seed",),
    "CFGGuider": ("model", "positive", "negative", "cfg"),
    "SamplerCustomAdvanced": ("noise", "guider", "sampler", "sigmas", "latent_image"),
    LDS_CLASS: ("preset",),
}

NODE_OPTIONAL_INPUTS: dict[str, tuple[str, ...]] = {
    "CLIPLoader": ("device",),
    "ModelSamplingAuraFlow": ("sampling",),
}

_CLASS_RE_CACHE: dict[str, re.Pattern[str]] = {}


class LabWorkflowError(ValueError):
    """Raised when a lab graph cannot be built or validated."""


def dumps_strict(payload: Any) -> str:
    """Serialize JSON and refuse NaN / Infinity."""
    return json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False)


def atomic_write_json(path: Path, payload: Any) -> None:
    """Write strict JSON via temp file, flush, fsync, then replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    text = dumps_strict(payload) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=str(target.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _class_pattern(name: str) -> re.Pattern[str]:
    cached = _CLASS_RE_CACHE.get(name)
    if cached is None:
        cached = re.compile(rf"^class {re.escape(name)}\b", re.MULTILINE)
        _CLASS_RE_CACHE[name] = cached
    return cached


def _iter_schema_files(comfy_root: Path) -> list[Path]:
    files: list[Path] = []
    nodes_py = comfy_root / "nodes.py"
    if nodes_py.is_file():
        files.append(nodes_py)
    extras = comfy_root / "comfy_extras"
    if extras.is_dir():
        files.extend(sorted(extras.glob("*.py")))
    custom = comfy_root / "custom_nodes"
    lds_dir = custom / "lds_krea_sampler"
    if lds_dir.is_dir():
        files.extend(sorted(lds_dir.glob("*.py")))
    return files


def inspect_install(comfy_root: Path | None = None) -> dict[str, Any]:
    """Read installed node defs and sampler/scheduler name lists."""
    root = Path(comfy_root) if comfy_root is not None else COMFY_ROOT
    class_sources: dict[str, str] = {}
    class_files: dict[str, str] = {}
    for path in _iter_schema_files(root):
        text = _read_text(path)
        rel = path.relative_to(root).as_posix() if path.is_relative_to(root) else path.name
        for class_name in NODE_REQUIRED_INPUTS:
            if class_name in class_sources:
                continue
            if _class_pattern(class_name).search(text):
                class_sources[class_name] = text
                class_files[class_name] = rel

    samplers_py = root / "comfy" / "samplers.py"
    sampler_names: list[str] = []
    scheduler_names: list[str] = []
    if samplers_py.is_file():
        samplers_text = _read_text(samplers_py)
        sampler_names = _extract_quoted_list(samplers_text, "KSAMPLER_NAMES")
        extra = _extract_quoted_list(samplers_text, "SAMPLER_NAMES")
        if extra:
            sampler_names = extra
        scheduler_names = _extract_scheduler_names(samplers_text)

    missing_classes = sorted(
        name for name in NODE_REQUIRED_INPUTS if name not in class_sources
    )
    return {
        "comfy_root": str(root),
        "class_files": class_files,
        "class_sources": class_sources,
        "sampler_names": sampler_names,
        "scheduler_names": scheduler_names,
        "missing_classes": missing_classes,
        "lds_pack_present": (root / "custom_nodes" / "lds_krea_sampler").is_dir(),
        "lds_class_present": LDS_CLASS in class_sources,
    }


def _extract_quoted_list(text: str, assign_name: str) -> list[str]:
    match = re.search(
        rf"{re.escape(assign_name)}\s*=\s*\[(.*?)\]",
        text,
        re.DOTALL,
    )
    if not match:
        # SAMPLER_NAMES = KSAMPLER_NAMES + ["ddim", ...]
        match = re.search(
            rf"{re.escape(assign_name)}\s*=\s*KSAMPLER_NAMES\s*\+\s*\[(.*?)\]",
            text,
            re.DOTALL,
        )
        if not match:
            return []
        extras = re.findall(r'"([^"]+)"', match.group(1))
        base = _extract_quoted_list(text, "KSAMPLER_NAMES")
        return base + extras
    return re.findall(r'"([^"]+)"', match.group(1))


def _extract_scheduler_names(text: str) -> list[str]:
    match = re.search(
        r"SCHEDULER_HANDLERS\s*=\s*\{(.*?)\n\}",
        text,
        re.DOTALL,
    )
    if not match:
        return []
    return re.findall(r'"([^"]+)"\s*:', match.group(1))


def _source_has_input(source: str, key: str) -> bool:
    return f'"{key}"' in source or f"'{key}'" in source


def verify_class_inputs(
    class_type: str,
    inputs: Mapping[str, Any],
    install: Mapping[str, Any],
) -> None:
    sources: Mapping[str, str] = install["class_sources"]
    source = sources.get(class_type)
    if source is None:
        raise LabWorkflowError(f"installed class_type missing: {class_type}")
    required = NODE_REQUIRED_INPUTS.get(class_type)
    if required is None:
        raise LabWorkflowError(f"no required-input table for {class_type}")
    for key in required:
        if not _source_has_input(source, key):
            raise LabWorkflowError(
                f"{class_type} installed def is missing required input {key!r}"
            )
        if key not in inputs:
            raise LabWorkflowError(f"{class_type} graph is missing input {key!r}")
    allowed = set(required) | set(NODE_OPTIONAL_INPUTS.get(class_type, ()))
    extra = sorted(set(inputs) - allowed)
    if extra:
        raise LabWorkflowError(f"{class_type} has unknown inputs: {extra}")
    for key in inputs:
        if key not in allowed:
            continue
        if not _source_has_input(source, key):
            raise LabWorkflowError(
                f"{class_type} installed def is missing input {key!r}"
            )


def normalize_weight_path(value: Any, *, field: str) -> str:
    """Validate a Comfy widget weight path: relative, single backslash, no '..'."""
    if not isinstance(value, str) or not value.strip():
        raise LabWorkflowError(f"{field} must be a non-empty string")
    if value != value.strip():
        raise LabWorkflowError(f"{field} must not have leading or trailing whitespace")
    if "\x00" in value:
        raise LabWorkflowError(f"{field} must not contain NUL")
    if "\\\\" in value:
        raise LabWorkflowError(f"{field} must use single backslashes")
    if "//" in value.replace("\\", "/"):
        raise LabWorkflowError(f"{field} must not contain '//' path separators")
    if value.startswith("/") or value.startswith("\\"):
        raise LabWorkflowError(f"{field} must be a relative path")
    if len(value) >= 2 and value[1] == ":" and value[0].isalpha():
        raise LabWorkflowError(f"{field} must be a relative path")
    if Path(value).is_absolute():
        raise LabWorkflowError(f"{field} must be a relative path")
    segments = [part for part in value.replace("\\", "/").split("/") if part != ""]
    if not segments:
        raise LabWorkflowError(f"{field} must be a non-empty string")
    if any(part == ".." for part in segments):
        raise LabWorkflowError(f"{field} must not contain '..' path segments")
    if any(part == "." for part in segments):
        raise LabWorkflowError(f"{field} must not contain '.' path segments")
    if "/" in value:
        raise LabWorkflowError(f"{field} must use backslash separators, not '/'")
    if ":" in value:
        raise LabWorkflowError(f"{field} must not contain ':'")
    if value.endswith("\\") or value.endswith("/"):
        raise LabWorkflowError(f"{field} must not end with a path separator")
    if any(part.endswith(" ") or part.endswith(".") for part in segments):
        raise LabWorkflowError(
            f"{field} path segments must not end with a space or dot"
        )
    return value


def _finite_number(value: Any, *, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise LabWorkflowError(f"{field} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise LabWorkflowError(f"{field} must be a finite number")
    return number


def _strict_int(value: Any, *, field: str) -> int:
    if type(value) is not int:
        raise LabWorkflowError(f"{field} must be an int")
    return value


def _require_seed(value: Any) -> int:
    seed = _strict_int(value, field="seed")
    if seed < 0 or seed > SEED_MAX:
        raise LabWorkflowError(f"seed must be in 0..{SEED_MAX}")
    return seed


def load_valid_manifest(
    manifest_path: Path,
    *,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    path = Path(manifest_path)
    report = validate_lab_manifest(path, repo_root=repo_root)
    if not report.get("ok"):
        errors = report.get("errors") or ["manifest validation failed"]
        raise LabWorkflowError("; ".join(str(item) for item in errors))
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw, parse_constant=_reject_json_constant)
    except (OSError, ValueError, TypeError) as exc:
        raise LabWorkflowError(f"manifest unreadable after validation: {exc}") from exc
    if not isinstance(data, dict):
        raise LabWorkflowError("manifest must be a JSON object")
    return data


def _reject_json_constant(name: str) -> None:
    raise ValueError(f"non-finite JSON constant: {name}")


def _arm_by_id(arms: Any, arm_id: str, *, kind: str) -> dict[str, Any]:
    if not isinstance(arms, list):
        raise LabWorkflowError(f"{kind} arms missing from manifest")
    for arm in arms:
        if isinstance(arm, dict) and arm.get("id") == arm_id:
            return arm
    raise LabWorkflowError(f"unknown {kind} arm: {arm_id}")


def parse_vae_decode(spec: Any) -> tuple[str, int | None, int | None]:
    if spec == "VAEDecode":
        return "VAEDecode", None, None
    if isinstance(spec, str):
        match = re.fullmatch(r"VAEDecodeTiled\((\d+),(\d+)\)", spec)
        if match:
            tile = int(match.group(1))
            overlap = int(match.group(2))
            if tile != TILE_SIZE or overlap != TILE_OVERLAP:
                raise LabWorkflowError(
                    f"VAEDecodeTiled must be ({TILE_SIZE},{TILE_OVERLAP}), got {spec}"
                )
            return "VAEDecodeTiled", tile, overlap
    raise LabWorkflowError(f"unsupported vae_decode spec: {spec!r}")


def _node(class_type: str, inputs: dict[str, Any], title: str) -> dict[str, Any]:
    return {
        "class_type": class_type,
        "inputs": inputs,
        "_meta": {"title": title},
    }


def _link(node_id: str, slot: int = 0) -> list[Any]:
    return [node_id, slot]


class _Graph:
    def __init__(self) -> None:
        self.nodes: dict[str, dict[str, Any]] = {}
        self._next = 1

    def add(self, class_type: str, inputs: dict[str, Any], title: str) -> str:
        node_id = str(self._next)
        self._next += 1
        self.nodes[node_id] = _node(class_type, inputs, title)
        return node_id


def _collect_runtime_gaps(
    sampler_arm: Mapping[str, Any],
    install: Mapping[str, Any],
) -> list[str]:
    gaps: list[str] = []
    sampler_names = set(install.get("sampler_names") or [])
    scheduler_names = set(install.get("scheduler_names") or [])
    stages = sampler_arm.get("stages") or []
    for stage in stages:
        if not isinstance(stage, dict):
            continue
        sampler = stage.get("sampler")
        scheduler = stage.get("scheduler")
        if sampler == LDS_PACK_SAMPLER:
            if not install.get("lds_class_present"):
                gaps.append(
                    "missing node class LDSKrea2PresetSampler "
                    "(pack lds_krea_sampler; not a KSampler sampler_name)"
                )
        elif isinstance(sampler, str) and sampler not in sampler_names:
            gaps.append(f"missing sampler {sampler}")
        if scheduler == BETA57_SCHEDULER:
            sources = install.get("class_sources") or {}
            if not (
                "BetaSamplingScheduler" in sources and "SplitSigmas" in sources
            ):
                gaps.append(f"missing scheduler {scheduler}")
        elif isinstance(scheduler, str) and scheduler not in scheduler_names:
            gaps.append(f"missing scheduler {scheduler}")
    # Preserve order, drop duplicates.
    seen: set[str] = set()
    ordered: list[str] = []
    for item in gaps:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def _cap_slug_token(text: str, *, fallback: str) -> str:
    if len(text) <= SLUG_TOKEN_MAX:
        return text
    capped = text[:SLUG_TOKEN_MAX].rstrip("_-.")
    return capped or fallback


def _sanitize_token(value: Any, *, fallback: str) -> str:
    if value is None:
        return fallback
    text = str(value).strip()
    if not text:
        return fallback
    text = re.sub(r"[^A-Za-z0-9_-]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_-.")
    return _cap_slug_token(text or fallback, fallback=fallback)


def _host_stem(unet_name: str) -> str:
    base = unet_name.replace("\\", "/").rsplit("/", 1)[-1]
    if "." in base:
        base = base.rsplit(".", 1)[0]
    return _sanitize_token(base, fallback="host")


def _fmt_strength(value: float) -> str:
    text = f"{value:.4f}".rstrip("0")
    if text.endswith("."):
        text += "0"
    if not text:
        text = "0p0"
    if text.startswith("-."):
        text = "-0" + text[1:]
    elif text.startswith("."):
        text = "0" + text
    return text.replace("-", "m").replace(".", "p")


def _lora_tag(lora_strength: float, lora2_strength: float) -> str:
    first = lora_strength != 0.0
    second = lora2_strength != 0.0
    if not first and not second:
        return "base"
    if first and second:
        return f"lA{_fmt_strength(lora_strength)}_lB{_fmt_strength(lora2_strength)}"
    if first:
        return f"lA{_fmt_strength(lora_strength)}"
    return f"lB{_fmt_strength(lora2_strength)}"


def _prefix_identity_hash(
    *,
    res_arm_id: str,
    sampler_arm_id: str,
    unet_name: str,
    anchor: str | None,
    prompt_arm: str | None,
    lora: str | None,
    lora_strength: float,
    lora2: str | None,
    lora2_strength: float,
    seed: int,
) -> str:
    canonical = json.dumps(
        [
            res_arm_id,
            sampler_arm_id,
            unet_name,
            anchor,
            prompt_arm,
            lora,
            lora_strength,
            lora2,
            lora2_strength,
            seed,
        ],
        ensure_ascii=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:10]


def _filename_prefix(
    *,
    res_arm_id: str,
    sampler_arm_id: str,
    unet_name: str,
    anchor: str | None,
    prompt_arm: str | None,
    lora: str | None,
    lora_strength: float,
    lora2: str | None,
    lora2_strength: float,
    seed: int,
) -> str:
    host = _cap_slug_token(_host_stem(unet_name), fallback="host")
    anchor_token = _sanitize_token(anchor, fallback="noanchor")
    prompt_token = _sanitize_token(prompt_arm, fallback="nopromptarm")
    tag = _cap_slug_token(_lora_tag(lora_strength, lora2_strength), fallback="base")
    seed_token = _cap_slug_token(f"s{seed}", fallback="s0")
    parts = [
        _sanitize_token(res_arm_id, fallback="res"),
        _sanitize_token(sampler_arm_id, fallback="sampler"),
        host,
        anchor_token,
        prompt_token,
        tag,
        seed_token,
    ]
    digest = _prefix_identity_hash(
        res_arm_id=res_arm_id,
        sampler_arm_id=sampler_arm_id,
        unet_name=unet_name,
        anchor=anchor,
        prompt_arm=prompt_arm,
        lora=lora,
        lora_strength=lora_strength,
        lora2=lora2,
        lora2_strength=lora2_strength,
        seed=seed,
    )
    return "rly/lab/" + "_".join(parts) + f"_h{digest}"


def _add_loaders(
    graph: _Graph,
    *,
    unet_name: str,
    clip_name: str,
    vae_name: str,
    lora_name: str | None,
    lora_strength: float,
    lora2_name: str | None = None,
    lora2_strength: float = 0.0,
) -> tuple[str, str, str]:
    unet_id = graph.add(
        "UNETLoader",
        {"unet_name": unet_name, "weight_dtype": WEIGHT_DTYPE},
        "UNET",
    )
    clip_id = graph.add(
        "CLIPLoader",
        {"clip_name": clip_name, "type": CLIP_TYPE, "device": CLIP_DEVICE},
        "CLIP",
    )
    vae_id = graph.add("VAELoader", {"vae_name": vae_name}, "VAE")
    model_id, model_slot = unet_id, 0
    clip_out, clip_slot = clip_id, 0
    for name, strength, label in (
        (lora_name, lora_strength, "--lora"),
        (lora2_name, lora2_strength, "--lora2"),
    ):
        if strength == 0.0:
            continue
        if name is None:
            raise LabWorkflowError(
                f"non-zero lora_strength requires {label}"
                if label == "--lora"
                else "non-zero lora2_strength requires --lora2"
            )
        lora_id = graph.add(
            "LoraLoader",
            {
                "model": _link(model_id, model_slot),
                "clip": _link(clip_out, clip_slot),
                "lora_name": name,
                "strength_model": strength,
                "strength_clip": strength,
            },
            "LoRA" if label == "--lora" else "LoRA 2",
        )
        model_id, model_slot = lora_id, 0
        clip_out, clip_slot = lora_id, 1
    return model_id, clip_out, vae_id


def _add_conditioning(
    graph: _Graph, *, clip_id: str, clip_slot: int, prompt: str
) -> tuple[str, str]:
    pos_id = graph.add(
        "CLIPTextEncode",
        {"text": prompt, "clip": _link(clip_id, clip_slot)},
        "Positive",
    )
    neg_id = graph.add(
        "ConditioningZeroOut",
        {"conditioning": _link(pos_id, 0)},
        "Zero Negative",
    )
    return pos_id, neg_id


def _add_latent(graph: _Graph, *, width: int, height: int) -> str:
    return graph.add(
        "EmptySD3LatentImage",
        {"width": width, "height": height, "batch_size": 1},
        f"Latent {width}x{height}",
    )


def _add_decode_save(
    graph: _Graph,
    *,
    latent_id: str,
    vae_id: str,
    vae_class: str,
    tile: int | None,
    overlap: int | None,
    prefix: str,
) -> None:
    if vae_class == "VAEDecode":
        decode_id = graph.add(
            "VAEDecode",
            {"samples": _link(latent_id, 0), "vae": _link(vae_id, 0)},
            "VAE Decode",
        )
    else:
        decode_id = graph.add(
            "VAEDecodeTiled",
            {
                "samples": _link(latent_id, 0),
                "vae": _link(vae_id, 0),
                "tile_size": int(tile if tile is not None else TILE_SIZE),
                "overlap": int(overlap if overlap is not None else TILE_OVERLAP),
                "temporal_size": TEMPORAL_SIZE,
                "temporal_overlap": TEMPORAL_OVERLAP,
            },
            "VAE Decode Tiled",
        )
    graph.add(
        "SaveImage",
        {"images": _link(decode_id, 0), "filename_prefix": prefix},
        "Save Lab Still",
    )


def _stage_cfg(stage: Mapping[str, Any]) -> float:
    if "cfg" in stage:
        return _finite_number(stage.get("cfg"), field="stage.cfg")
    return 1.0


def _build_s0(
    graph: _Graph,
    *,
    model_id: str,
    pos_id: str,
    neg_id: str,
    latent_id: str,
    stage: Mapping[str, Any],
    seed: int,
) -> str:
    sampler = stage.get("sampler")
    scheduler = stage.get("scheduler")
    steps = _strict_int(stage.get("steps"), field="stage.steps")
    denoise = _finite_number(stage.get("denoise"), field="stage.denoise")
    cfg = _stage_cfg(stage)
    return graph.add(
        "KSampler",
        {
            "model": _link(model_id, 0),
            "seed": seed,
            "steps": steps,
            "cfg": cfg,
            "sampler_name": sampler,
            "scheduler": scheduler,
            "positive": _link(pos_id, 0),
            "negative": _link(neg_id, 0),
            "latent_image": _link(latent_id, 0),
            "denoise": denoise,
        },
        "KSampler S0",
    )


def _build_custom_stage(
    graph: _Graph,
    *,
    model_id: str,
    pos_id: str,
    neg_id: str,
    latent_id: str,
    sampler_link: list[Any],
    scheduler: str,
    steps: int,
    denoise: float,
    cfg: float,
    seed: int,
    title: str,
) -> str:
    noise_id = graph.add("RandomNoise", {"noise_seed": seed}, f"{title} Noise")
    sched_id = graph.add(
        "BasicScheduler",
        {
            "model": _link(model_id, 0),
            "scheduler": scheduler,
            "steps": steps,
            "denoise": denoise,
        },
        f"{title} Scheduler",
    )
    guider_id = graph.add(
        "CFGGuider",
        {
            "model": _link(model_id, 0),
            "positive": _link(pos_id, 0),
            "negative": _link(neg_id, 0),
            "cfg": cfg,
        },
        f"{title} Guider",
    )
    return graph.add(
        "SamplerCustomAdvanced",
        {
            "noise": _link(noise_id, 0),
            "guider": _link(guider_id, 0),
            "sampler": sampler_link,
            "sigmas": _link(sched_id, 0),
            "latent_image": _link(latent_id, 0),
        },
        title,
    )


def _build_custom_stage_sigmas(
    graph: _Graph,
    *,
    model_id: str,
    pos_id: str,
    neg_id: str,
    latent_id: str,
    sampler_link: list[Any],
    sigmas_link: list[Any],
    cfg: float,
    seed: int,
    title: str,
) -> str:
    noise_id = graph.add("RandomNoise", {"noise_seed": seed}, f"{title} Noise")
    guider_id = graph.add(
        "CFGGuider",
        {
            "model": _link(model_id, 0),
            "positive": _link(pos_id, 0),
            "negative": _link(neg_id, 0),
            "cfg": cfg,
        },
        f"{title} Guider",
    )
    return graph.add(
        "SamplerCustomAdvanced",
        {
            "noise": _link(noise_id, 0),
            "guider": _link(guider_id, 0),
            "sampler": sampler_link,
            "sigmas": sigmas_link,
            "latent_image": _link(latent_id, 0),
        },
        title,
    )


def _beta57_sigmas_link(
    graph: _Graph,
    *,
    model_id: str,
    steps: int,
    denoise: float,
    title: str,
) -> list[Any]:
    """Core beta57 sigmas reproducing BasicScheduler(steps, denoise).

    Pass 1 (denoise 1.0): BetaSamplingScheduler(steps=5) directly.
    Pass 2 (steps=3, denoise 0.45): BasicScheduler computes
    total=int(3/0.45)=6 and keeps sigmas[-(3+1):]; that tail is exactly
    SplitSigmas(step=3) low slot [1] of a 6-step beta schedule.
    """
    if denoise >= 1.0:
        beta_id = graph.add(
            "BetaSamplingScheduler",
            {
                "model": _link(model_id, 0),
                "steps": steps,
                "alpha": BETA57_ALPHA,
                "beta": BETA57_BETA,
            },
            f"{title} Beta57",
        )
        return _link(beta_id, 0)
    if denoise <= 0.0:
        raise LabWorkflowError("beta57 stage denoise must be > 0")
    total_steps = int(steps / denoise)
    if total_steps < steps:
        total_steps = steps
    split_step = total_steps - steps
    beta_id = graph.add(
        "BetaSamplingScheduler",
        {
            "model": _link(model_id, 0),
            "steps": total_steps,
            "alpha": BETA57_ALPHA,
            "beta": BETA57_BETA,
        },
        f"{title} Beta57",
    )
    split_id = graph.add(
        "SplitSigmas",
        {"sigmas": _link(beta_id, 0), "step": split_step},
        f"{title} SplitSigmas",
    )
    return _link(split_id, 1)


def _build_s2(
    graph: _Graph,
    *,
    model_id: str,
    pos_id: str,
    neg_id: str,
    latent_id: str,
    stages: Sequence[Mapping[str, Any]],
    seed: int,
) -> str:
    if len(stages) != 2:
        raise LabWorkflowError("S2_christine_2stage requires exactly 2 stages")
    current_latent = latent_id
    last_id = latent_id
    for index, stage in enumerate(stages, start=1):
        if stage.get("scheduler") != BETA57_SCHEDULER:
            raise LabWorkflowError(
                f"S2 stage scheduler must be {BETA57_SCHEDULER!r}, "
                f"got {stage.get('scheduler')!r}"
            )
        sampler = stage.get("sampler")
        select_id = graph.add(
            "KSamplerSelect",
            {"sampler_name": sampler},
            f"S2_christine_2stage Select {index}",
        )
        steps = _strict_int(stage.get("steps"), field="stage.steps")
        denoise = _finite_number(stage.get("denoise"), field="stage.denoise")
        sigmas_link = _beta57_sigmas_link(
            graph,
            model_id=model_id,
            steps=steps,
            denoise=denoise,
            title=f"S2 pass {index}",
        )
        last_id = _build_custom_stage_sigmas(
            graph,
            model_id=model_id,
            pos_id=pos_id,
            neg_id=neg_id,
            latent_id=current_latent,
            sampler_link=_link(select_id, 0),
            sigmas_link=sigmas_link,
            cfg=_stage_cfg(stage),
            seed=seed,
            title=f"SamplerCustomAdvanced S2_christine_2stage pass {index}",
        )
        current_latent = last_id
    return last_id


def _build_s1(
    graph: _Graph,
    *,
    model_id: str,
    pos_id: str,
    neg_id: str,
    latent_id: str,
    stage: Mapping[str, Any],
    seed: int,
) -> str:
    sampler = stage.get("sampler")
    if sampler != LDS_PACK_SAMPLER:
        raise ValueError(
            f"S1 stage sampler must be {LDS_PACK_SAMPLER!r}, got {sampler!r}"
        )
    lds_id = graph.add(LDS_CLASS, {"preset": LDS_PRESET}, "LDS Krea2 AB2")
    return _build_custom_stage(
        graph,
        model_id=model_id,
        pos_id=pos_id,
        neg_id=neg_id,
        latent_id=latent_id,
        sampler_link=_link(lds_id, 0),
        scheduler=str(stage.get("scheduler")),
        steps=_strict_int(stage.get("steps"), field="stage.steps"),
        denoise=_finite_number(stage.get("denoise"), field="stage.denoise"),
        cfg=_stage_cfg(stage),
        seed=seed,
        title="SamplerCustomAdvanced S1",
    )


def _build_two_stage(
    graph: _Graph,
    *,
    model_id: str,
    pos_id: str,
    neg_id: str,
    latent_id: str,
    stages: Sequence[Mapping[str, Any]],
    seed: int,
    arm_id: str,
) -> str:
    if len(stages) != 2:
        raise LabWorkflowError(f"{arm_id} requires exactly 2 stages")
    current_latent = latent_id
    last_id = latent_id
    for index, stage in enumerate(stages, start=1):
        sampler = stage.get("sampler")
        select_id = graph.add(
            "KSamplerSelect",
            {"sampler_name": sampler},
            f"{arm_id} Select {index}",
        )
        last_id = _build_custom_stage(
            graph,
            model_id=model_id,
            pos_id=pos_id,
            neg_id=neg_id,
            latent_id=current_latent,
            sampler_link=_link(select_id, 0),
            scheduler=str(stage.get("scheduler")),
            steps=_strict_int(stage.get("steps"), field="stage.steps"),
            denoise=_finite_number(stage.get("denoise"), field="stage.denoise"),
            cfg=_stage_cfg(stage),
            seed=seed,
            title=f"SamplerCustomAdvanced {arm_id} pass {index}",
        )
        current_latent = last_id
    return last_id


def validate_graph_links(graph: Mapping[str, Any]) -> None:
    if not isinstance(graph, dict) or not graph:
        raise LabWorkflowError("graph must be a non-empty object")
    node_ids = set(graph)
    for node_id, node in graph.items():
        if not isinstance(node, dict):
            raise LabWorkflowError(f"node {node_id} must be an object")
        inputs = node.get("inputs")
        if not isinstance(inputs, dict):
            raise LabWorkflowError(f"node {node_id} inputs must be an object")
        for key, value in inputs.items():
            if (
                isinstance(value, list)
                and len(value) == 2
                and isinstance(value[0], str)
                and type(value[1]) is int
            ):
                target, slot = value
                if target not in node_ids:
                    raise LabWorkflowError(
                        f"node {node_id} input {key} links to missing node {target}"
                    )
                if slot < 0:
                    raise LabWorkflowError(
                        f"node {node_id} input {key} has negative slot {slot}"
                    )


def _walk_strings(value: Any) -> list[str]:
    found: list[str] = []
    if isinstance(value, str):
        found.append(value)
    elif isinstance(value, dict):
        for item in value.values():
            found.extend(_walk_strings(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_walk_strings(item))
    return found


def _check_path_text(text: str) -> None:
    if "\\\\" in text:
        raise LabWorkflowError("graph contains a double backslash")
    if "//" in text.replace("\\", "/"):
        raise LabWorkflowError("graph contains a double slash separator")
    if re.match(r"^[A-Za-z]:[\\/]", text) or text.startswith("\\\\"):
        raise LabWorkflowError("graph contains an absolute path")


def _assert_no_abs_or_double_sep(graph: Mapping[str, Any]) -> None:
    for node in graph.values():
        if not isinstance(node, dict):
            for text in _walk_strings(node):
                _check_path_text(text)
            continue
        class_type = node.get("class_type")
        for key, value in node.items():
            if key == "inputs" and isinstance(value, dict):
                for input_key, input_value in value.items():
                    if class_type == "CLIPTextEncode" and input_key == "text":
                        continue
                    for text in _walk_strings(input_value):
                        _check_path_text(text)
            else:
                for text in _walk_strings(value):
                    _check_path_text(text)


def build_lab_graph(
    manifest: Mapping[str, Any],
    *,
    res_arm_id: str,
    sampler_arm_id: str,
    prompt: str,
    unet: str | None = None,
    lora: str | None = None,
    lora_strength: float = 0.0,
    lora2: str | None = None,
    lora2_strength: float = 0.0,
    anchor: str | None = None,
    prompt_arm: str | None = None,
    seed: int | None = None,
    comfy_root: Path | None = None,
    install: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    if not isinstance(prompt, str) or not prompt.strip():
        raise LabWorkflowError("prompt must be a non-empty string")
    strength = _finite_number(lora_strength, field="lora_strength")
    strength2 = _finite_number(lora2_strength, field="lora2_strength")
    if anchor is not None and not isinstance(anchor, str):
        raise LabWorkflowError("anchor must be a string")
    if prompt_arm is not None and not isinstance(prompt_arm, str):
        raise LabWorkflowError("prompt_arm must be a string")
    catalog = dict(install) if install is not None else inspect_install(comfy_root)
    missing_classes = [
        name
        for name in (
            "UNETLoader",
            "CLIPLoader",
            "VAELoader",
            "CLIPTextEncode",
            "ConditioningZeroOut",
            "EmptySD3LatentImage",
            "SaveImage",
        )
        if name not in catalog.get("class_sources", {})
    ]
    if missing_classes:
        raise LabWorkflowError(f"installed core classes missing: {missing_classes}")

    controls = manifest.get("controls")
    if not isinstance(controls, dict):
        raise LabWorkflowError("manifest controls must be an object")
    if controls.get("latent_node") != "EmptySD3LatentImage":
        raise LabWorkflowError("controls.latent_node must be EmptySD3LatentImage")

    res_arm = _arm_by_id(
        manifest.get("resolution_arms_adr_0046"), res_arm_id, kind="resolution"
    )
    sampler_arm = _arm_by_id(
        manifest.get("sampler_arms_adr_0047"), sampler_arm_id, kind="sampler"
    )
    width = _strict_int(res_arm.get("width"), field="width")
    height = _strict_int(res_arm.get("height"), field="height")
    vae_class, tile, overlap = parse_vae_decode(res_arm.get("vae_decode"))
    if vae_class not in catalog.get("class_sources", {}):
        raise LabWorkflowError(f"installed class_type missing: {vae_class}")

    unet_name = normalize_weight_path(
        unet if unet is not None else controls.get("studio_host_control"),
        field="unet",
    )
    clip_name = normalize_weight_path(controls.get("studio_clip"), field="clip")
    vae_name = normalize_weight_path(controls.get("studio_vae"), field="vae")

    lora_name: str | None = None
    if lora is not None:
        lora_name = normalize_weight_path(lora, field="lora")
    if strength == 0.0:
        lora_name = None  # true base: omit LoraLoader even if --lora was passed
    elif lora_name is None:
        raise LabWorkflowError("non-zero lora_strength requires --lora")
    lora2_name: str | None = None
    if lora2 is not None:
        lora2_name = normalize_weight_path(lora2, field="lora2")
    if strength2 == 0.0:
        lora2_name = None
    elif lora2_name is None:
        raise LabWorkflowError("non-zero lora2_strength requires --lora2")
    if (
        strength != 0.0
        and strength2 != 0.0
        and lora_name is not None
        and lora2_name is not None
        and lora_name.replace("\\", "/").lower()
        == lora2_name.replace("\\", "/").lower()
    ):
        raise ValueError("lora and lora2 must not name the same active LoRA")

    if seed is None:
        seed = _require_seed(controls.get("seed"))
    else:
        seed = _require_seed(seed)

    stages = sampler_arm.get("stages")
    if not isinstance(stages, list) or not stages:
        raise LabWorkflowError(f"sampler arm {sampler_arm_id} has no stages")

    graph = _Graph()
    model_id, clip_id, vae_id = _add_loaders(
        graph,
        unet_name=unet_name,
        clip_name=clip_name,
        vae_name=vae_name,
        lora_name=lora_name,
        lora_strength=strength,
        lora2_name=lora2_name,
        lora2_strength=strength2,
    )
    model_slot_id = model_id
    aura_shift = sampler_arm.get("aura_shift")
    if aura_shift is not None:
        shift = _finite_number(aura_shift, field="aura_shift")
        if "ModelSamplingAuraFlow" not in catalog.get("class_sources", {}):
            raise LabWorkflowError("installed class_type missing: ModelSamplingAuraFlow")
        model_slot_id = graph.add(
            "ModelSamplingAuraFlow",
            {
                "model": _link(model_id, 0),
                "shift": shift,
                "sampling": AURA_SAMPLING,
            },
            "AuraFlow shift",
        )

    clip_slot = 1 if (strength != 0.0 or strength2 != 0.0) else 0
    pos_id, neg_id = _add_conditioning(
        graph, clip_id=clip_id, clip_slot=clip_slot, prompt=prompt
    )
    latent_id = _add_latent(graph, width=width, height=height)

    if sampler_arm_id == "S0_control":
        sampled_id = _build_s0(
            graph,
            model_id=model_slot_id,
            pos_id=pos_id,
            neg_id=neg_id,
            latent_id=latent_id,
            stage=stages[0],
            seed=seed,
        )
    elif sampler_arm_id == "S1_lds_ab2":
        if LDS_CLASS not in catalog.get("class_sources", {}):
            raise LabWorkflowError(
                "installed class_type missing: LDSKrea2PresetSampler"
            )
        s1_sampler = stages[0].get("sampler") if isinstance(stages[0], dict) else None
        if s1_sampler != LDS_PACK_SAMPLER:
            raise ValueError(
                f"S1 stage sampler must be {LDS_PACK_SAMPLER!r}, got {s1_sampler!r}"
            )
        sampled_id = _build_s1(
            graph,
            model_id=model_slot_id,
            pos_id=pos_id,
            neg_id=neg_id,
            latent_id=latent_id,
            stage=stages[0],
            seed=seed,
        )
    elif sampler_arm_id == "S2_christine_2stage":
        for _cls in ("BetaSamplingScheduler", "SplitSigmas"):
            if _cls not in catalog.get("class_sources", {}):
                raise LabWorkflowError(f"installed class_type missing: {_cls}")
        sampled_id = _build_s2(
            graph,
            model_id=model_slot_id,
            pos_id=pos_id,
            neg_id=neg_id,
            latent_id=latent_id,
            stages=stages,
            seed=seed,
        )
    elif sampler_arm_id == "S3_jada_2stage":
        sampled_id = _build_two_stage(
            graph,
            model_id=model_slot_id,
            pos_id=pos_id,
            neg_id=neg_id,
            latent_id=latent_id,
            stages=stages,
            seed=seed,
            arm_id=sampler_arm_id,
        )
    else:
        raise LabWorkflowError(f"unsupported sampler arm: {sampler_arm_id}")

    prefix = _filename_prefix(
        res_arm_id=res_arm_id,
        sampler_arm_id=sampler_arm_id,
        unet_name=unet_name,
        anchor=anchor,
        prompt_arm=prompt_arm,
        lora=lora_name,
        lora_strength=strength,
        lora2=lora2_name,
        lora2_strength=strength2,
        seed=seed,
    )
    _add_decode_save(
        graph,
        latent_id=sampled_id,
        vae_id=vae_id,
        vae_class=vae_class,
        tile=tile,
        overlap=overlap,
        prefix=prefix,
    )

    api_graph = graph.nodes
    validate_graph_links(api_graph)
    class_types = [node["class_type"] for node in api_graph.values()]
    if "EmptyLatentImage" in class_types:
        raise LabWorkflowError("EmptyLatentImage is forbidden; use EmptySD3LatentImage")
    if "EmptySD3LatentImage" not in class_types:
        raise LabWorkflowError("graph must contain EmptySD3LatentImage")
    if strength == 0.0 and strength2 == 0.0 and "LoraLoader" in class_types:
        raise LabWorkflowError("true-base graphs must omit LoraLoader")

    for node in api_graph.values():
        verify_class_inputs(node["class_type"], node["inputs"], catalog)
    _assert_no_abs_or_double_sep(api_graph)
    dumps_strict(api_graph)

    gaps = _collect_runtime_gaps(sampler_arm, catalog)
    meta = {
        "res_arm": res_arm_id,
        "sampler_arm": sampler_arm_id,
        "width": width,
        "height": height,
        "vae_decode": res_arm.get("vae_decode"),
        "seed": seed,
        "unet": unet_name,
        "clip": clip_name,
        "vae": vae_name,
        "lora": lora_name,
        "lora_strength": strength,
        "lora2": lora2_name,
        "lora2_strength": strength2,
        "lora_tag": _lora_tag(strength, strength2),
        "host_stem": _host_stem(unet_name),
        "anchor": anchor,
        "prompt_arm": prompt_arm,
        "filename_prefix": prefix,
        "true_base": strength == 0.0 and strength2 == 0.0,
        "true_base_policy": TRUE_BASE_POLICY,
        "lds_class": LDS_CLASS if sampler_arm_id == "S1_lds_ab2" else None,
        "lds_preset": LDS_PRESET if sampler_arm_id == "S1_lds_ab2" else None,
        "aura_shift": aura_shift,
        "missing_runtime": gaps,
        "node_count": len(api_graph),
        "class_types": class_types,
    }
    return {"graph": api_graph, "meta": meta}


def build_from_manifest_path(
    manifest_path: Path,
    **kwargs: Any,
) -> dict[str, Any]:
    manifest = load_valid_manifest(manifest_path)
    return build_lab_graph(manifest, **kwargs)


def matrix_dry_run(
    manifest_path: Path,
    *,
    prompt: str = DEFAULT_PROMPT,
    comfy_root: Path | None = None,
) -> dict[str, Any]:
    manifest = load_valid_manifest(manifest_path)
    install = inspect_install(comfy_root)
    res_arms = manifest.get("resolution_arms_adr_0046") or []
    sampler_arms = manifest.get("sampler_arms_adr_0047") or []
    combos: list[dict[str, Any]] = []
    missing: list[str] = []
    for res in res_arms:
        for sampler in sampler_arms:
            built = build_lab_graph(
                manifest,
                res_arm_id=str(res["id"]),
                sampler_arm_id=str(sampler["id"]),
                prompt=prompt,
                install=install,
            )
            combos.append(
                {
                    "res_arm": built["meta"]["res_arm"],
                    "sampler_arm": built["meta"]["sampler_arm"],
                    "node_count": built["meta"]["node_count"],
                    "true_base": built["meta"]["true_base"],
                    "missing_runtime": built["meta"]["missing_runtime"],
                    "class_types": built["meta"]["class_types"],
                }
            )
            for gap in built["meta"]["missing_runtime"]:
                if gap not in missing:
                    missing.append(gap)
    expected = len(res_arms) * len(sampler_arms)
    report = {
        "ok": len(combos) == expected and expected == 12,
        "combinations": len(combos),
        "expected": 12,
        "true_base_policy": TRUE_BASE_POLICY,
        "missing_runtime": missing,
        "install": {
            "lds_class": LDS_CLASS,
            "lds_class_present": install.get("lds_class_present"),
            "scheduler_names": install.get("scheduler_names"),
            "sampler_has_exp_heun_2_x0": "exp_heun_2_x0"
            in (install.get("sampler_names") or []),
            "sampler_has_er_sde": "er_sde" in (install.get("sampler_names") or []),
            "sampler_has_dpmpp_sde": "dpmpp_sde" in (install.get("sampler_names") or []),
            "scheduler_has_beta57": "beta57" in (install.get("scheduler_names") or []),
            "beta_sampling_scheduler_present": "BetaSamplingScheduler"
            in (install.get("class_sources") or {}),
            "split_sigmas_present": "SplitSigmas"
            in (install.get("class_sources") or {}),
            "core_beta57_present": (
                "BetaSamplingScheduler" in (install.get("class_sources") or {})
                and "SplitSigmas" in (install.get("class_sources") or {})
            ),
            "scheduler_has_beta": "beta" in (install.get("scheduler_names") or []),
            "scheduler_has_sgm_uniform": "sgm_uniform"
            in (install.get("scheduler_names") or []),
        },
        "combos": combos,
    }
    dumps_strict(report)
    if not report["ok"]:
        raise LabWorkflowError(
            f"matrix-dry-run expected 12 combinations, built {len(combos)}"
        )
    return report


def _emit(payload: Mapping[str, Any]) -> None:
    print(dumps_strict(payload))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build")
    p_build.add_argument("--manifest", required=True)
    p_build.add_argument("--res-arm", required=True)
    p_build.add_argument("--sampler-arm", required=True)
    p_build.add_argument("--prompt", required=True)
    p_build.add_argument("--unet", default=None)
    p_build.add_argument("--lora", default=None)
    p_build.add_argument("--lora-strength", type=float, default=0.0)
    p_build.add_argument("--lora2", default=None)
    p_build.add_argument("--lora2-strength", type=float, default=0.0)
    p_build.add_argument("--anchor", default=None)
    p_build.add_argument("--prompt-arm", default=None)
    p_build.add_argument("--seed", type=int, default=None)
    p_build.add_argument("--out", default=None)

    p_dry = sub.add_parser("matrix-dry-run")
    p_dry.add_argument("--manifest", required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            built = build_from_manifest_path(
                Path(args.manifest),
                res_arm_id=args.res_arm,
                sampler_arm_id=args.sampler_arm,
                prompt=args.prompt,
                unet=args.unet,
                lora=args.lora,
                lora_strength=args.lora_strength,
                lora2=args.lora2,
                lora2_strength=args.lora2_strength,
                anchor=args.anchor,
                prompt_arm=args.prompt_arm,
                seed=args.seed,
            )
            if args.out:
                out_resolved = Path(args.out).resolve()
                manifest_resolved = Path(args.manifest).resolve()
                if out_resolved == manifest_resolved:
                    raise LabWorkflowError(
                        "--out must not overwrite --manifest"
                    )
                atomic_write_json(Path(args.out), built["graph"])
            _emit(
                {
                    "ok": True,
                    "out": args.out,
                    "meta": built["meta"],
                    "graph": None if args.out else built["graph"],
                }
            )
            return 0
        report = matrix_dry_run(Path(args.manifest))
        _emit(report)
        return 0 if report["ok"] else 2
    except (LabWorkflowError, ValueError, TypeError, OSError) as exc:
        _emit({"ok": False, "errors": [str(exc)]})
        return 2


if __name__ == "__main__":
    sys.exit(main())
