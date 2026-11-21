"""Deterministic local ComfyUI-Art lifecycle for the Matrix Seeding Hub."""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import urlopen

from comfyui_harness.generation_run import COMFY_URL
from comfyui_harness.paths import MATRIX_SEEDS_OUT

HUB_ROOT = Path(__file__).resolve().parents[2]
ART_ROOT = HUB_ROOT / "ComfyUI-Art"
ART_PYTHON = ART_ROOT / ".venv" / "Scripts" / "python.exe"
ART_MAIN = ART_ROOT / "main.py"

# Must match Start_ComfyUI_Art.bat (listen/port/output/whitelist). Hub does not change the set.
COMFY_LISTEN = "127.0.0.1"
COMFY_PORT = 8188
WHITELIST_CUSTOM_NODES = (
    "websocket_image_save.py",
    "ComfyUI-GGUF",
    "ComfyUI-Pixaroma",
    "ComfyUI-KJNodes",
    "StudioShoot",
    "ComfyUI-Lora-Manager",
    "lora-manager-ui-dev",
    "ComfyUI-outputlists-combiner",
    "comfyui-image-browser",
    "rgthree-comfy",
    "cg-use-everywhere",
    "ComfyUI_essentials",
    "ComfyUI-Inspire-Pack",
    "ComfyUI-Impact-Pack",
    "ComfyUI-Impact-Subpack",
    "ComfyUI_UltimateSDUpscale",
    "comfyui-reactor-node",  # face-swap (Codeberg uncensored); SFW GitHub ReActor blocks NSFW
    "ComfyUI-FaceLock",  # same-angle keeper restore; Atlas Face Lock numbers in the report
    "ComfyUI-BustLock",
    "ComfyUI-CumPlate",
    "ComfyUI_Anthropometric_Metrics",
    "ComfyUI_Biometric_Auditor",
    "SesquiLSR",  # Krea 2 latent upscale (Wan 2.1 format), ~12 MB weights in-repo
)

_spawned_proc: subprocess.Popen | None = None


def default_base_url() -> str:
    return f"http://{COMFY_LISTEN}:{COMFY_PORT}"


def art_launch_argv() -> list[str]:
    return [
        str(ART_PYTHON),
        str(ART_MAIN),
        "--listen",
        COMFY_LISTEN,
        "--port",
        str(COMFY_PORT),
        "--enable-manager",
        "--output-directory",
        str(MATRIX_SEEDS_OUT),
        "--disable-all-custom-nodes",
        "--whitelist-custom-nodes",
        *WHITELIST_CUSTOM_NODES,
    ]


def probe(base_url: str | None = None, *, timeout: float = 2.0) -> dict[str, Any]:
    """Return {ready, url, detail}. Uses /system_stats only (no auth, local)."""
    url = (base_url or COMFY_URL or default_base_url()).rstrip("/")
    stats_url = f"{url}/system_stats"
    try:
        with urlopen(stats_url, timeout=timeout) as resp:
            body = resp.read(256)
            ready = resp.status == 200
            return {
                "ready": ready,
                "url": url,
                "detail": "ok" if ready else f"status {resp.status}",
                "bytes": len(body),
            }
    except URLError as exc:
        return {"ready": False, "url": url, "detail": str(exc.reason if hasattr(exc, "reason") else exc)}
    except Exception as exc:  # noqa: BLE001 — surface any probe failure to UI
        return {"ready": False, "url": url, "detail": str(exc)}


def ensure_running(
    *,
    base_url: str | None = None,
    timeout_seconds: float = 120.0,
    poll_seconds: float = 2.0,
    spawn: bool = True,
) -> dict[str, Any]:
    """Probe ComfyUI; if down and spawn=True, start Art with fixed argv and wait until ready."""
    global _spawned_proc
    url = (base_url or default_base_url()).rstrip("/")
    status = probe(url)
    if status["ready"]:
        return {
            "ready": True,
            "url": url,
            "spawned": False,
            "detail": "already running",
            "pid": None,
        }

    if not spawn:
        return {
            "ready": False,
            "url": url,
            "spawned": False,
            "detail": status["detail"],
            "pid": None,
        }

    if not ART_PYTHON.is_file() or not ART_MAIN.is_file():
        return {
            "ready": False,
            "url": url,
            "spawned": False,
            "detail": f"missing Art runtime ({ART_PYTHON} / {ART_MAIN})",
            "pid": None,
        }

    if _spawned_proc is not None and _spawned_proc.poll() is None:
        # Already spawning from a prior ensure call.
        pass
    else:
        MATRIX_SEEDS_OUT.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        _spawned_proc = subprocess.Popen(
            art_launch_argv(),
            cwd=str(ART_ROOT),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    deadline = time.monotonic() + timeout_seconds
    last = status
    while time.monotonic() < deadline:
        last = probe(url)
        if last["ready"]:
            return {
                "ready": True,
                "url": url,
                "spawned": True,
                "detail": "started",
                "pid": _spawned_proc.pid if _spawned_proc else None,
            }
        if _spawned_proc is not None and _spawned_proc.poll() is not None:
            return {
                "ready": False,
                "url": url,
                "spawned": True,
                "detail": f"process exited code {_spawned_proc.returncode}; last={last['detail']}",
                "pid": _spawned_proc.pid,
            }
        time.sleep(poll_seconds)

    return {
        "ready": False,
        "url": url,
        "spawned": True,
        "detail": f"timeout after {timeout_seconds}s; last={last.get('detail')}",
        "pid": _spawned_proc.pid if _spawned_proc else None,
    }
