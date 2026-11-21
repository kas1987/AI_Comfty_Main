#!/usr/bin/env python3
"""Queue Screening Triad boards one matrix at a time when Comfy depth < N.

Order (skip G24): C1 → C2 → C3 → G40 → … → G61.

Usage:
  python scripts/triad_ladder_drain.py
  python scripts/triad_ladder_drain.py --resume-below 10 --poll 20
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
_MATRICES = _PIPELINE / "manual_analysis" / "matrices"
COMFY_URL = "http://127.0.0.1:8188"

# Ledger ids → MATRIX.json folders. G24 skipped by design.
LADDER: list[tuple[str, str]] = [
    ("C1", "kira_cast_triad_v2"),
    ("C2", "kay_cast_triad_v2"),
    ("C3", "maja_livedin_triad"),
    ("G40", "soft_size_ladder_triad"),
    ("G41", "camera_nude_triad"),
    ("G42", "pose_static_nude_triad"),
    ("G43", "expression_nude_triad"),
    ("G44", "freckles_makeup_nude_triad"),
    ("G45", "wet_skin_triad"),
    ("G46", "eth_dense_extra_triad"),
    ("G47", "type_body_nude_triad"),
    ("G48", "lighting_nude_triad"),
    ("G49", "micro_nude_triad"),
    ("G50", "covering_nude_triad"),
    ("G51", "setting_indoor_nude_triad"),
    ("G52", "hang_lean_soft_triad"),
    ("G53", "lookback_soft_triad"),
    ("G54", "age_band_nude_triad"),
    ("G55", "bottom_band_nude_triad"),
    ("G56", "type_q2_balanced_triad"),
    ("G57", "skin_tone_xor_triad"),
    ("G58", "eth_med_me_triad"),
    ("G59", "hair_length_nude_triad"),
    ("G60", "chains_jewelry_nude_triad"),
    ("G61", "bottom_rear_nude_triad"),
]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def queue_depth(url: str = COMFY_URL) -> tuple[int, int]:
    with urllib.request.urlopen(f"{url}/queue", timeout=10) as r:
        q = json.loads(r.read().decode())
    return len(q.get("queue_running") or []), len(q.get("queue_pending") or [])


def load_state(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {
        "started_at": utc_now(),
        "resume_below": 10,
        "next_index": 0,
        "launched": [],
        "errors": [],
    }


def save_state(path: Path, state: dict) -> None:
    state["updated_at"] = utc_now()
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def launch_matrix(mid: str) -> int:
    matrix = _MATRICES / mid / "MATRIX.json"
    if not matrix.exists():
        raise FileNotFoundError(matrix)
    cmd = [
        sys.executable,
        str(_SCRIPTS / "run_focus_matrix.py"),
        "--matrix",
        str(matrix),
        "--queue",
        "--skip-existing",
    ]
    print(f">>> {' '.join(cmd)}", flush=True)
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("PYTHONUTF8", "1")
    proc = subprocess.run(cmd, cwd=str(_PIPELINE), env=env)
    return int(proc.returncode)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--resume-below", type=int, default=10)
    ap.add_argument("--poll", type=float, default=20.0, help="Seconds between depth polls")
    ap.add_argument(
        "--state",
        type=Path,
        default=_PIPELINE / "manual_analysis" / "TRIAD_LADDER_DRAIN.json",
    )
    ap.add_argument(
        "--from-id",
        default=None,
        help="Start at this ledger id (e.g. G40), skipping prior entries",
    )
    args = ap.parse_args()
    state = load_state(args.state)
    state["resume_below"] = args.resume_below

    start = 0
    if args.from_id:
        ids = [gid for gid, _ in LADDER]
        if args.from_id not in ids:
            print(f"unknown --from-id {args.from_id}", file=sys.stderr)
            return 2
        start = ids.index(args.from_id)
        state["next_index"] = max(int(state.get("next_index") or 0), start)
    elif state.get("next_index") is None:
        state["next_index"] = 0

    save_state(args.state, state)
    print(
        f"triad ladder drain: resume_below={args.resume_below} "
        f"next_index={state['next_index']} state={args.state}",
        flush=True,
    )

    while int(state["next_index"]) < len(LADDER):
        idx = int(state["next_index"])
        gid, mid = LADDER[idx]
        try:
            running, pending = queue_depth()
        except Exception as exc:
            print(f"Comfy queue probe failed: {exc}", flush=True)
            time.sleep(args.poll)
            continue
        depth = running + pending
        if depth >= args.resume_below:
            print(
                f"  queue running={running} pending={pending} "
                f"(wait until < {args.resume_below} before {gid})",
                flush=True,
            )
            time.sleep(args.poll)
            continue

        print(
            f"=== launch {gid} {mid} (queue was running={running} pending={pending}) ===",
            flush=True,
        )
        try:
            rc = launch_matrix(mid)
        except Exception as exc:
            state["errors"].append(
                {"id": gid, "matrix": mid, "error": str(exc), "at": utc_now()}
            )
            save_state(args.state, state)
            print(f"ERROR launching {gid}: {exc}", flush=True)
            time.sleep(args.poll)
            continue

        entry = {
            "id": gid,
            "matrix": mid,
            "returncode": rc,
            "launched_at": utc_now(),
            "queue_before": {"running": running, "pending": pending},
        }
        if rc != 0:
            state["errors"].append(entry)
            save_state(args.state, state)
            print(f"ERROR {gid} returned {rc}; pausing ladder (state not advanced)", flush=True)
            return 1
        state["launched"].append(entry)
        state["next_index"] = idx + 1
        save_state(args.state, state)
        # Brief pause so /queue reflects the new submits before the next decision.
        time.sleep(min(5.0, args.poll))

    print(f"=== ladder complete through G61 ===", flush=True)
    state["finished_at"] = utc_now()
    save_state(args.state, state)
    return 0 if not state.get("errors") else 1


if __name__ == "__main__":
    raise SystemExit(main())
