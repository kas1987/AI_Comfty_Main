"""Publish loopback ComfyUI (and optional Atlas Viewer) ports to the local tailnet."""
from __future__ import annotations

import argparse
import asyncio
from collections.abc import Callable
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

TAILSCALE_EXE = Path(r"C:\Program Files\Tailscale\tailscale.exe")


class TailscaleError(RuntimeError):
    """Raised when Tailscale probing or publishing fails."""


class TailscaleNotRunningError(TailscaleError):
    """Raised when Tailscale is installed but not connected to a tailnet."""


@dataclass(frozen=True)
class RemoteProbeResult:
    """End-to-end ComfyUI reachability from a tailnet client (laptop or phone)."""

    comfy_url: str
    ok: bool
    http_ok: bool
    websocket_ok: bool | None
    comfyui_version: str | None
    issues: tuple[str, ...]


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


def load_tailscale_status(
    runner: Callable[..., subprocess.CompletedProcess] | None = None,
) -> dict:
    """Return parsed ``tailscale status --json`` for this machine."""
    exe = _resolve_tailscale_exe() if runner is None else (str(TAILSCALE_EXE) if TAILSCALE_EXE.exists() else "tailscale")
    run = runner or _default_runner
    status_proc = _run_checked(run, [exe, "status", "--json"], "tailscale status")
    try:
        status = json.loads(status_proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise TailscaleError(f"Invalid JSON from tailscale status: {exc}") from exc
    if not isinstance(status, dict):
        raise TailscaleError("Unexpected payload from tailscale status.")
    return status


def _peer_key(name: str) -> str:
    return name.strip().lower().removesuffix(".tail88a74b.ts.net")


def resolve_peer_comfy_url(status: dict, peer: str) -> str:
    """Build the HTTPS Comfy URL for a tailnet peer (e.g. ``kspc`` on the desktop host)."""
    want = _peer_key(peer)
    self_node = status.get("Self")
    if isinstance(self_node, dict):
        host = str(self_node.get("HostName") or "").strip()
        dns = str(self_node.get("DNSName") or "").strip().rstrip(".")
        if _peer_key(host) == want or _peer_key(dns) == want:
            if not dns:
                raise TailscaleError(f"Tailscale peer {peer!r} is this machine but DNSName is missing.")
            return f"https://{dns}/"

    peer_map = status.get("Peer")
    if isinstance(peer_map, dict):
        for node in peer_map.values():
            if not isinstance(node, dict):
                continue
            host = str(node.get("HostName") or node.get("DNSName") or "").strip()
            dns = str(node.get("DNSName") or "").strip().rstrip(".")
            if _peer_key(host) == want or (dns and _peer_key(dns) == want):
                if not dns:
                    raise TailscaleError(f"Tailscale peer {peer!r} has no DNSName.")
                return f"https://{dns}/"

    raise TailscaleError(f"Tailscale peer {peer!r} not found in status (is it online?).")


def _normalize_comfy_url(url: str) -> str:
    base = url.strip()
    if not base:
        raise ValueError("comfy URL is empty")
    if "://" not in base:
        base = f"https://{base}"
    if not base.endswith("/"):
        base = f"{base}/"
    return base


def _fetch_system_stats(comfy_url: str, *, timeout: float) -> dict:
    target = f"{_normalize_comfy_url(comfy_url)}system_stats"
    req = urllib.request.Request(target, headers={"Accept": "application/json"})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if not isinstance(payload, dict):
        raise urllib.error.URLError("system_stats returned non-object JSON")
    return payload


async def _probe_websocket(comfy_url: str, *, timeout: float) -> None:
    try:
        import aiohttp
    except ImportError as exc:
        raise RuntimeError("aiohttp is not installed; skip WebSocket probe") from exc

    base = _normalize_comfy_url(comfy_url)
    scheme = "wss" if base.startswith("https://") else "ws"
    host_part = base.split("://", 1)[1].rstrip("/")
    ws_url = f"{scheme}://{host_part}/ws?clientId=remote-probe"
    ssl_ctx = ssl.create_default_context() if scheme == "wss" else None
    client_timeout = aiohttp.ClientTimeout(total=timeout)
    async with aiohttp.ClientSession(timeout=client_timeout) as session:
        async with session.ws_connect(ws_url, ssl=ssl_ctx) as ws:
            msg = await asyncio.wait_for(ws.receive(), timeout=timeout)
            if msg.type != aiohttp.WSMsgType.TEXT:
                raise RuntimeError(f"unexpected websocket frame type: {msg.type}")


def probe_loopback_csrf_for_tailnet(origin_host: str, *, port: int = 8188, timeout: float = 10.0) -> bool:
    """Return True when loopback accepts a tailnet Origin (Tailscale Serve CSRF path)."""
    origin = origin_host if origin_host.startswith("http") else f"https://{origin_host}"
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/system_stats",
        headers={"Host": f"127.0.0.1:{port}", "Origin": origin.rstrip("/")},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except urllib.error.HTTPError:
        # 403 is the CSRF reject. Other HTTP errors (404/500/...) are not a pass.
        return False
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def probe_remote_comfy(
    comfy_url: str,
    *,
    timeout: float = 15.0,
    check_websocket: bool = True,
    check_loopback_csrf: bool = False,
) -> RemoteProbeResult:
    """Verify ComfyUI over Tailscale Serve (HTTPS + optional WebSocket).

    ``check_loopback_csrf`` probes ``http://127.0.0.1:8188`` directly and must
    only be enabled when running on the desktop host itself.
    """
    base = _normalize_comfy_url(comfy_url)
    issues: list[str] = []
    version: str | None = None
    http_ok = False
    try:
        stats = _fetch_system_stats(base, timeout=timeout)
        http_ok = True
        system = stats.get("system") if isinstance(stats.get("system"), dict) else {}
        version = str(system.get("comfyui_version") or "") or None
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError) as exc:
        issues.append(f"HTTP /system_stats failed: {exc}")
        issues.append(
            "Use the desktop HTTPS Serve URL (https://<desktop>.tail*.ts.net/), "
            "not http://<tailnet-ip>:8188 — Art listens on 127.0.0.1 only."
        )

    ws_ok: bool | None = None
    if check_websocket and http_ok:
        try:
            asyncio.run(_probe_websocket(base, timeout=timeout))
            ws_ok = True
        except RuntimeError as exc:
            if "skip WebSocket" in str(exc):
                ws_ok = None
            else:
                ws_ok = False
                issues.append(f"WebSocket /ws failed: {exc}")
        except Exception as exc:
            ws_ok = False
            issues.append(f"WebSocket /ws failed: {exc}")

    if http_ok and check_loopback_csrf:
        host = urllib.parse.urlparse(base).hostname or ""
        if host.endswith(".ts.net") and not probe_loopback_csrf_for_tailnet(host, timeout=timeout):
            http_ok = False
            issues.append(
                "Loopback CSRF check failed: restart ComfyUI-Art so the tailnet CSRF allowlist is applied."
            )

    ok = http_ok and (ws_ok is not False)
    return RemoteProbeResult(
        comfy_url=base,
        ok=ok,
        http_ok=http_ok,
        websocket_ok=ws_ok,
        comfyui_version=version,
        issues=tuple(issues),
    )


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
    run = runner or _default_runner
    status = load_tailscale_status(run)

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

    exe = _resolve_tailscale_exe() if runner is None else (str(TAILSCALE_EXE) if TAILSCALE_EXE.exists() else "tailscale")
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
    parser = argparse.ArgumentParser(description="Publish or verify ComfyUI over Tailscale.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--port", type=int, help="Local ComfyUI HTTP port to publish on this desktop.")
    mode.add_argument(
        "--check-url",
        metavar="URL",
        help="Probe ComfyUI over tailnet HTTPS (run on laptop).",
    )
    mode.add_argument(
        "--resolve-peer",
        metavar="NAME",
        help="Print the HTTPS Comfy URL for a tailnet peer hostname (e.g. kspc).",
    )
    parser.add_argument("--atlas-port", type=int, default=None, help="Optional local Atlas Viewer TCP port.")
    parser.add_argument("--timeout", type=float, default=15.0, help="Probe timeout seconds.")
    parser.add_argument(
        "--no-websocket",
        action="store_true",
        help="Skip WebSocket probe in --check-url mode.",
    )
    parser.add_argument(
        "--check-loopback-csrf",
        action="store_true",
        help="Also probe desktop loopback 127.0.0.1:8188 with the tailnet Origin header (desktop-only).",
    )
    args = parser.parse_args(argv)

    if args.resolve_peer:
        try:
            status = load_tailscale_status()
            url = resolve_peer_comfy_url(status, args.resolve_peer)
        except TailscaleNotRunningError as exc:
            print(json.dumps({"error": str(exc), "not_running": True}), file=sys.stderr)
            return 2
        except TailscaleError as exc:
            print(json.dumps({"error": str(exc), "not_running": False}), file=sys.stderr)
            return 1
        print(url)
        return 0

    if args.check_url:
        result = probe_remote_comfy(
            args.check_url,
            timeout=args.timeout,
            check_websocket=not args.no_websocket,
            check_loopback_csrf=args.check_loopback_csrf,
        )
        print(json.dumps(asdict(result), indent=2))
        return 0 if result.ok else 1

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
