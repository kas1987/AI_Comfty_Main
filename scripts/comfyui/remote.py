"""Publish loopback ComfyUI (and optional Atlas Viewer) ports to the local tailnet."""
from __future__ import annotations

import argparse
from collections.abc import Callable
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import shutil
import subprocess
import sys

TAILSCALE_EXE = Path(r"C:\Program Files\Tailscale\tailscale.exe")


class TailscaleError(RuntimeError):
    """Raised when Tailscale probing or publishing fails."""


class TailscaleNotRunningError(TailscaleError):
    """Raised when Tailscale is installed but not connected to a tailnet."""


@dataclass(frozen=True)
class TailscalePublishResult:
    """Published tailnet endpoints for a local ComfyUI session."""

    port: int
    atlas_port: int | None
    dns_name: str
    backend_state: str
    comfy_url: str
    atlas_url: str | None = None


def _resolve_tailscale_exe() -> str:
    if TAILSCALE_EXE.exists():
        return str(TAILSCALE_EXE)
    found = shutil.which("tailscale")
    if found:
        return found
    raise TailscaleError("Tailscale is not installed.")


def _default_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def _run_checked(
    run: Callable[..., subprocess.CompletedProcess],
    cmd: list[str],
    context: str,
) -> subprocess.CompletedProcess:
    proc = run(cmd)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        suffix = f": {detail}" if detail else f" (exit {proc.returncode})"
        raise TailscaleError(f"{context} failed{suffix}")
    return proc


def publish_tailscale(
    port: int,
    *,
    atlas_port: int | None = None,
    runner: Callable[..., subprocess.CompletedProcess] | None = None,
) -> TailscalePublishResult:
    """Verify Tailscale status and publish loopback HTTP (and optional TCP) ports."""
    exe = _resolve_tailscale_exe() if runner is None else (str(TAILSCALE_EXE) if TAILSCALE_EXE.exists() else "tailscale")
    run = runner or _default_runner

    status_proc = _run_checked(run, [exe, "status", "--json"], "tailscale status")
    try:
        status = json.loads(status_proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise TailscaleError(f"Invalid JSON from tailscale status: {exc}") from exc

    if not isinstance(status, dict):
        raise TailscaleError("Unexpected payload from tailscale status.")

    backend_state = str(status.get("BackendState") or "")
    if backend_state != "Running":
        raise TailscaleNotRunningError(
            f"Tailscale is not running (BackendState={backend_state or 'unknown'})."
        )

    self_node = status.get("Self")
    dns_raw = self_node.get("DNSName") if isinstance(self_node, dict) else None
    dns_name = str(dns_raw or "").strip().rstrip(".")
    if not dns_name:
        raise TailscaleError("Tailscale Self.DNSName is missing.")

    _run_checked(
        run,
        [exe, "serve", "--bg", "--yes", f"http://127.0.0.1:{port}"],
        f"tailscale serve http://127.0.0.1:{port}",
    )

    atlas_url: str | None = None
    if atlas_port is not None:
        _run_checked(
            run,
            [exe, "serve", "--bg", "--yes", "--tcp", str(atlas_port), f"tcp://127.0.0.1:{atlas_port}"],
            f"tailscale serve tcp://127.0.0.1:{atlas_port}",
        )
        atlas_url = f"http://{dns_name}:{atlas_port}/"

    return TailscalePublishResult(
        port=port,
        atlas_port=atlas_port,
        dns_name=dns_name,
        backend_state=backend_state,
        comfy_url=f"https://{dns_name}/",
        atlas_url=atlas_url,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Publish ComfyUI (and optional Atlas) over Tailscale.")
    parser.add_argument("--port", type=int, required=True, help="Local ComfyUI HTTP port.")
    parser.add_argument("--atlas-port", type=int, default=None, help="Optional local Atlas Viewer TCP port.")
    args = parser.parse_args(argv)

    try:
        result = publish_tailscale(args.port, atlas_port=args.atlas_port)
    except TailscaleNotRunningError as exc:
        print(json.dumps({"error": str(exc), "not_running": True}), file=sys.stderr)
        return 2
    except TailscaleError as exc:
        print(json.dumps({"error": str(exc), "not_running": False}), file=sys.stderr)
        return 1

    print(json.dumps(asdict(result), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
