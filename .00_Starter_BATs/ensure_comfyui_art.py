"""Probe ComfyUI-Art and start it with no browser if port 8188 is down.

The listen address, output folder, and custom-node whitelist come from
Start_ComfyUI_Art.bat. This drops --auto-launch and does not open a window.
WSL curl cannot reach 127.0.0.1:8188. Run this file with Windows Python
(the Art venv or the system install).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(r"D:\.000_AI")
ART_ROOT = ROOT / "ComfyUI-Art"
BAT = ROOT / ".00_Starter_BATs" / "Start_ComfyUI_Art.bat"
LOG = ART_ROOT / "user" / "comfyui_art_headless.log"
URL = "http://127.0.0.1:8188"
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200


def split_cmd(line: str) -> list[str]:
    """Split one Windows command line. Quotes are removed; backslashes stay."""
    args: list[str] = []
    cur: list[str] = []
    quoted = False
    for ch in line.strip():
        if ch == '"':
            quoted = not quoted
            continue
        if ch == " " and not quoted:
            if cur:
                args.append("".join(cur))
                cur = []
            continue
        cur.append(ch)
    if cur:
        args.append("".join(cur))
    return args


def art_argv() -> list[str]:
    """Bat argv with --auto-launch removed and the venv python made absolute."""
    if not BAT.is_file():
        raise SystemExit(f"missing {BAT}")
    launch = ""
    for line in BAT.read_text(encoding="utf-8").splitlines():
        if "main.py" in line and "python.exe" in line:
            launch = line
            break
    if not launch:
        raise SystemExit(f"no python main.py line in {BAT}")
    args = split_cmd(launch)
    if args[0].lower().endswith("python.exe") and not Path(args[0]).is_absolute():
        args[0] = str(ART_ROOT / ".venv" / "Scripts" / "python.exe")
    if args[1] == "main.py":
        args[1] = str(ART_ROOT / "main.py")
    args = [a for a in args if a != "--auto-launch"]
    if "--auto-launch" in args or "--listen" not in args or "8188" not in args:
        raise SystemExit(f"refusing unexpected argv: {args}")
    return args


def probe(timeout: float = 3.0) -> dict[str, object]:
    """GET /system_stats and /queue. ready is true only on HTTP 200."""
    stats_url = URL + "/system_stats"
    try:
        with urllib.request.urlopen(stats_url, timeout=timeout) as resp:
            raw = resp.read()
            ready = resp.status == 200
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"ready": False, "url": URL, "detail": str(getattr(exc, "reason", exc))}
    version = None
    queue_running = None
    queue_pending = None
    try:
        version = (
            json.loads(raw.decode("utf-8")).get("system", {}).get("comfyui_version")
        )
    except json.JSONDecodeError:
        version = None
    if ready:
        try:
            with urllib.request.urlopen(URL + "/queue", timeout=timeout) as resp:
                q = json.loads(resp.read().decode("utf-8"))
            queue_running = len(q.get("queue_running") or [])
            queue_pending = len(q.get("queue_pending") or [])
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
            queue_running = None
            queue_pending = None
    return {
        "ready": ready,
        "url": URL,
        "detail": "ok" if ready else "not ready",
        "comfyui_version": version,
        "queue_running": queue_running,
        "queue_pending": queue_pending,
    }


def spawn() -> int:
    """Start Art in its own process group. The log stays open in the child."""
    argv = art_argv()
    LOG.parent.mkdir(parents=True, exist_ok=True)
    Path(r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot").mkdir(
        parents=True, exist_ok=True
    )
    log = LOG.open("a", encoding="utf-8")
    log.write(f"\n--- headless start {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
    log.flush()
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.Popen(
        argv,
        cwd=str(ART_ROOT),
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
    )
    log.close()
    return proc.pid


def main() -> int:
    """Print one JSON object. Exit 0 when ComfyUI-Art answers on port 8188."""
    parser = argparse.ArgumentParser(description="Ensure ComfyUI-Art is up, headless.")
    parser.add_argument(
        "--print-argv", action="store_true", help="Print the launch argv and exit."
    )
    parser.add_argument(
        "--status", action="store_true", help="Probe only. Do not start."
    )
    parser.add_argument("--timeout", type=float, default=180.0)
    args = parser.parse_args()
    if args.print_argv:
        argv = art_argv()
        print(
            json.dumps({"argv": argv, "auto_launch": "--auto-launch" in argv}, indent=2)
        )
        return 0

    status = probe()
    if status["ready"]:
        status.update({"spawned": False, "detail": "already running", "log": str(LOG)})
        print(json.dumps(status, indent=2))
        return 0
    if args.status:
        print(json.dumps(status, indent=2))
        return 1

    pid = spawn()
    deadline = time.monotonic() + args.timeout
    last = status
    while time.monotonic() < deadline:
        time.sleep(2.0)
        last = probe()
        if last["ready"]:
            last.update(
                {"spawned": True, "detail": "started", "pid": pid, "log": str(LOG)}
            )
            print(json.dumps(last, indent=2))
            return 0
    last.update(
        {
            "spawned": True,
            "detail": f"timeout after {args.timeout}s",
            "pid": pid,
            "log": str(LOG),
        }
    )
    print(json.dumps(last, indent=2))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
