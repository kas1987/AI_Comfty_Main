"""Convert, patch, and render RLY still graphs against ComfyUI-Art."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import warnings
from collections.abc import Callable, Sequence
from copy import deepcopy
from dataclasses import dataclass
from glob import escape
from http.client import HTTPException
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any

from PIL import Image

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
    "KSampler",
    "EmptySD3LatentImage",
    "SaveImage",
)
_PRESERVED_ON_REUSE = ("prompt_id", "elapsed_s", "subject_prompt", "review_status", "lora_strength")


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


def patch_rly_still(
    prompt: dict[str, Any],
    *,
    name: str,
    subject: str,
    action: str,
    filename_prefix: str,
    recipe: dict[str, Any],
) -> dict[str, Any]:
    """Return a patched RLY still graph.

    An optional recipe plate overrides the default. `host`, `clip`, `vae`, and
    `tools` inputs come from the workflow template and are left untouched.
    Raises RuntimeError if any required node type or prompt slot is missing.
    """
    patched = deepcopy(prompt)
    matched: set[str] = set()
    for node in patched.values():
        inputs = node.setdefault("inputs", {})
        class_type = node.get("class_type")
        if class_type == "Chromatic_RLYCharacter":
            inputs.update(
                character=name,
                strength=recipe["lora_strength"],
                plate=recipe.get("plate", "01.jpg"),
            )
            matched.add("Chromatic_RLYCharacter")
        elif class_type == "Chromatic_PromptSlot":
            slot = inputs.get("slot")
            if slot == "subject":
                inputs["text"] = subject
                matched.add("Chromatic_PromptSlot[subject]")
            elif slot == "action":
                inputs["text"] = action
                matched.add("Chromatic_PromptSlot[action]")
        elif class_type == "KSampler":
            inputs.update(
                seed=recipe["seed"],
                steps=recipe["steps"],
                cfg=recipe["cfg"],
                sampler_name=recipe["sampler"],
                scheduler=recipe["scheduler"],
            )
            matched.add("KSampler")
        elif class_type == "EmptySD3LatentImage":
            inputs.update(width=recipe["width"], height=recipe["height"])
            matched.add("EmptySD3LatentImage")
        elif class_type == "SaveImage":
            inputs["filename_prefix"] = filename_prefix
            matched.add("SaveImage")
    missing = [label for label in _REQUIRED_STILL_NODES if label not in matched]
    if missing:
        raise RuntimeError(
            "RLY still graph is missing required node/slot(s): " + ", ".join(missing)
        )
    return patched


def _first_valid_plate(name: str) -> str:
    author_dir = _AUTHOR_SHELF / name / "author"
    if author_dir.is_dir():
        for path in sorted(author_dir.iterdir()):
            if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
                try:
                    with Image.open(path) as image:
                        image.verify()
                    return path.name
                except _INVALID_IMAGE:
                    continue
    warnings.warn(
        f"No valid author plate found for {name!r} in {author_dir}; falling back to '01.jpg'",
        RuntimeWarning,
        stacklevel=2,
    )
    return "01.jpg"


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
