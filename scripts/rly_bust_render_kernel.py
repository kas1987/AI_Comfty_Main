"""Convert, patch, and render RLY still graphs against ComfyUI-Art."""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.request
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
_CONVERTER_PATH = _REPO_ROOT / ".scratch" / "workflow_ui_to_api.py"
_AUTHOR_SHELF = _REPO_ROOT / "Models" / "loras" / "Krea2" / "characters" / "RLY_Thot"
_ROUTER_PYTHON = Path(r"E:\.000_Repos\Chromatic_Router\.venv\Scripts\python.exe")
_INVALID_IMAGE = (OSError, SyntaxError, ValueError, Image.DecompressionBombError)
_PNG_END = bytes.fromhex("00000000 49454e44 ae426082")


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
    """Return a patched graph. An optional recipe plate overrides the default."""
    patched = deepcopy(prompt)
    for node in patched.values():
        inputs = node.setdefault("inputs", {})
        class_type = node.get("class_type")
        if class_type == "Chromatic_RLYCharacter":
            inputs.update(
                character=name,
                strength=recipe["lora_strength"],
                plate=recipe.get("plate", "01.jpg"),
            )
        elif class_type == "Chromatic_PromptSlot":
            slot = inputs.get("slot")
            if slot == "subject":
                inputs["text"] = subject
            elif slot == "action":
                inputs["text"] = action
        elif class_type == "KSampler":
            inputs.update(
                seed=recipe["seed"],
                steps=recipe["steps"],
                cfg=recipe["cfg"],
                sampler_name=recipe["sampler"],
                scheduler=recipe["scheduler"],
            )
        elif class_type == "EmptySD3LatentImage":
            inputs.update(width=recipe["width"], height=recipe["height"])
        elif class_type == "SaveImage":
            inputs["filename_prefix"] = filename_prefix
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
    for node_out in (entry.get("outputs") or {}).values():
        for item in node_out.get("images") or []:
            relative = Path(item.get("subfolder") or "") / item["filename"]
            media_path = _MEDIA_ROOT / relative
            comfy_path = _COMFY_ROOT / "output" / relative
            if not media_path.is_file() and comfy_path.is_file():
                paths.append(comfy_path)
            else:
                paths.append(media_path)
    return paths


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
    """
    verify = verifier if verifier is not None else verify_png
    for path in sorted(reuse_dir.glob(f"{escape(reuse_stem)}_*.png"), reverse=True):
        if not path.is_file():
            continue
        try:
            verify(path)
        except (RuntimeError, OSError, SyntaxError, ValueError):
            continue
        return StillResult(name, path, None, reused=True, elapsed_s=0.0, verified=True)

    (preflight if preflight is not None else check_comfy_idle)()
    if base_prompt is None:
        base_prompt = convert_rly_still_workflow()
    if "plate" not in recipe:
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
    path = paths[0]
    verify(path)
    return StillResult(
        name,
        path,
        prompt_id,
        reused=False,
        elapsed_s=round(time.monotonic() - started, 1),
        verified=True,
    )
