"""Keep one LoRA catalog available when ComfyUI is headless or stopped.

A ComfyUI plugin that already answers /api/lm/loras/list stays the library.
Standalone listens on 127.0.0.1:8192 only when no plugin answers. The slug
catalog on 127.0.0.1:8191 is what the router, LM Studio, and other local
models read. It follows whichever library is up.
"""

from __future__ import annotations

import json
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(r"D:\.000_CUI")
ART = ROOT / "ComfyUI-Art"
MANAGER = ART / "custom_nodes" / "ComfyUI-Lora-Manager"
SKIN = ART / "custom_nodes" / "lora-manager-ui-dev"
PYTHON = ART / ".venv" / "Scripts" / "python.exe"
LOG = ART / "user" / "lora_manager_headless.log"
PROBE = "/api/lm/loras/list?page=1&page_size=1"
COMFY = (
    "http://127.0.0.1:8188",
    "http://127.0.0.1:8187",
)
STANDALONE = "http://127.0.0.1:8192"
CATALOG = "http://127.0.0.1:8191/health"
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200


def answers(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=3) as response:
            body = response.read()
    except (urllib.error.URLError, TimeoutError, OSError):
        return False
    if url.endswith(PROBE):
        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            return False
        return response.status == 200 and isinstance(payload, dict) and "items" in payload
    return response.status == 200


def spawn(argv: list[str], cwd: Path) -> int:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    log = LOG.open("a", encoding="utf-8")
    proc = subprocess.Popen(
        argv,
        cwd=str(cwd),
        stdout=log,
        stderr=log,
        creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
    )
    return proc.pid


def main() -> int:
    report: dict = {"plugin": "", "standalone_started": False, "catalog_started": False}
    for base in COMFY:
        if answers(base + PROBE):
            report["plugin"] = base
            break
    if not report["plugin"] and not answers(STANDALONE + PROBE):
        report["standalone_started"] = True
        report["standalone_pid"] = spawn(
            [
                str(PYTHON),
                str(MANAGER / "standalone.py"),
                "--host",
                "127.0.0.1",
                "--port",
                "8192",
                "--settings-path",
                str(MANAGER),
            ],
            MANAGER,
        )
    if not answers(CATALOG):
        report["catalog_started"] = True
        report["catalog_pid"] = spawn(
            [str(PYTHON), str(SKIN / "catalog_server.py")],
            SKIN,
        )
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
