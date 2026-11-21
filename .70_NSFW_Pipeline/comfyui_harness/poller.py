from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import requests

from comfyui_harness.paths import MATRIX_SEEDS_OUT

COMFY_URL = "http://127.0.0.1:8188"
COMFY_OUTPUT_DIR = MATRIX_SEEDS_OUT


@dataclass
class PollResult:
    success: bool
    output_paths: list[Path] = field(default_factory=list)
    prompt_id: str = ""
    elapsed_seconds: float = 0.0
    error: str | None = None
    completed_at: str | None = None


def _completed_at(status: dict) -> str | None:
    """Read ComfyUI's terminal event timestamp, when the history entry has one."""
    messages = status.get("messages") or []
    for message in reversed(messages):
        if not isinstance(message, (list, tuple)) or len(message) < 2:
            continue
        event, payload = message[0], message[1]
        if event not in {"execution_success", "execution_error"} or not isinstance(payload, dict):
            continue
        try:
            timestamp = float(payload["timestamp"])
            if timestamp > 1_000_000_000_000:
                timestamp /= 1000
            return datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            return None
    return None


def poll(
    prompt_id: str,
    timeout_seconds: int = 300,
    interval_seconds: float = 2.0,
    *,
    base_url: str | None = None,
    output_dir: Path | None = None,
) -> PollResult:
    """
    GET /history/{prompt_id} every interval until completed=True.
    Extracts PNG paths from outputs[node_id]['images'] list.
    Raises TimeoutError after timeout_seconds.
    """
    start = time.monotonic()
    base_url = base_url or COMFY_URL
    output_dir = output_dir or COMFY_OUTPUT_DIR
    deadline = start + timeout_seconds

    while time.monotonic() < deadline:
        try:
            resp = requests.get(
                f"{base_url}/history/{prompt_id}",
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestException as exc:
            time.sleep(interval_seconds)
            continue

        if prompt_id not in data:
            time.sleep(interval_seconds)
            continue

        entry = data[prompt_id]
        status = entry.get("status", {})

        if status.get("completed", False) and status.get('status_str') != 'error':
            outputs = entry.get("outputs", {})
            paths: list[Path] = []
            for node_output in outputs.values():
                for img in node_output.get("images", []):
                    fname = img.get("filename", "")
                    subfolder = img.get("subfolder", "")
                    if fname and img.get('type', 'output') == 'output':
                        full = (
                            output_dir / subfolder / fname
                            if subfolder
                            else output_dir / fname
                        )
                        if not full.resolve().is_relative_to(output_dir.resolve()):
                            return PollResult(False, error='output outside configured root')
                        paths.append(full)
            elapsed = time.monotonic() - start
            return PollResult(
                success=True,
                output_paths=paths,
                prompt_id=prompt_id,
                elapsed_seconds=elapsed,
                completed_at=_completed_at(status),
            )

        # Check for explicit error status
        if status.get("status_str") == "error":
            elapsed = time.monotonic() - start
            msgs = status.get("messages", [])
            return PollResult(
                success=False,
                prompt_id=prompt_id,
                elapsed_seconds=elapsed,
                error=str(msgs),
                completed_at=_completed_at(status),
            )

        time.sleep(interval_seconds)

    raise TimeoutError(f"ComfyUI prompt {prompt_id!r} did not complete within {timeout_seconds}s")


def wait_for_queue_clear(max_wait: int = 60) -> bool:
    """GET /queue — returns True when queue is empty."""
    deadline = time.monotonic() + max_wait
    while time.monotonic() < deadline:
        try:
            resp = requests.get(f"{COMFY_URL}/queue", timeout=5)
            resp.raise_for_status()
            q = resp.json()
            running = q.get("queue_running", [])
            pending = q.get("queue_pending", [])
            if not running and not pending:
                return True
        except requests.RequestException:
            pass
        time.sleep(2.0)
    return False
