"""
watcher.py — Polling daemon that fires pipeline.run() when ComfyUI goes idle.
Disabled by default. Enable during heavy generation sessions.

Usage:
    python watcher.py            # run daemon (respects pipeline_config.yaml)
    python watcher.py --enable   # set watcher_enabled: true in config and start
    python watcher.py --disable  # set watcher_enabled: false in config
    python watcher.py --status   # print current config state
"""

from __future__ import annotations

import sqlite3
import sys
import time
from pathlib import Path

try:
    import yaml
except ImportError:
    raise SystemExit("Missing PyYAML. Run: pip install pyyaml")

CONFIG_PATH = Path(__file__).resolve().parent / "pipeline_config.yaml"


def _load_cfg() -> dict:
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)


def _save_cfg(cfg: dict) -> None:
    with open(CONFIG_PATH, "w") as f:
        yaml.dump(cfg, f, default_flow_style=False)


def set_enabled(enabled: bool) -> None:
    cfg = _load_cfg()
    cfg["watcher_enabled"] = enabled
    _save_cfg(cfg)
    print(f"[watcher] {'ENABLED' if enabled else 'DISABLED'}")


def status() -> None:
    cfg = _load_cfg()
    state = "enabled" if cfg.get("watcher_enabled") else "disabled"
    print(f"[watcher] state={state}  poll={cfg.get('watcher_poll_seconds', 30)}s")


def _has_unscored(out_dir: Path, hub_db: Path) -> bool:
    try:
        conn = sqlite3.connect(str(hub_db))
        scored = {
            Path(r[0]).name
            for r in conn.execute("SELECT file_path FROM assets").fetchall()
        }
        conn.close()
        return any(
            True
            for p in out_dir.rglob("*.png")
            if "archive" not in p.parts and p.name not in scored
        )
    except Exception:
        return False


def run_daemon() -> None:
    import pipeline as pl

    cfg = _load_cfg()
    if not cfg.get("watcher_enabled", False):
        print(
            "[watcher] disabled — set watcher_enabled: true in pipeline_config.yaml to activate"
        )
        sys.exit(0)

    out_dir = Path(cfg["out_dir"])
    hub_db = Path(cfg["review_hub_db"])
    poll = int(cfg.get("watcher_poll_seconds", 30))
    comfyui_url = cfg["comfyui_url"]
    last_fired: float = 0.0

    print(f"[watcher] starting — poll every {poll}s")
    while True:
        try:
            if pl.idle_check(comfyui_url) and _has_unscored(out_dir, hub_db):
                now = time.time()
                if now - last_fired > poll * 2:
                    print(
                        "[watcher] queue idle + unscored images found — firing pipeline"
                    )
                    pl.run()
                    last_fired = now
        except Exception as e:
            print(f"[watcher] error: {e}")
        time.sleep(poll)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--enable", action="store_true")
    parser.add_argument("--disable", action="store_true")
    parser.add_argument("--status", action="store_true")
    args = parser.parse_args()

    if args.enable:
        set_enabled(True)
        run_daemon()
    elif args.disable:
        set_enabled(False)
    elif args.status:
        status()
    else:
        run_daemon()
