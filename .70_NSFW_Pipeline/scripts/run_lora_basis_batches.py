"""Queue lora_basis_board in GPU-friendly batches with rest + PNG proof.

Fixes the stuck-loop pattern: submit → wait until queue idle AND PNGs exist
(or fail fast if Comfy rejects prompts). Does not use --skip-existing.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "manual_analysis" / "matrices" / "lora_basis_board" / "MATRIX.json"
OUT = Path(r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot\matrix")
COMFY = "http://127.0.0.1:8188"

BATCHES: list[tuple[str, list[str]]] = [
    ("B1_baseline", ["ultra_base", "crp_base"]),
    ("B2_skin", ["crp_skin_photo45", "crp_skin_style_v4", "crp_skin_yogi", "crp_skin_zy"]),
    ("B3_body", ["crp_body_tigol", "crp_body_yogi", "crp_body_nipple", "crp_body_pointy"]),
    (
        "B4_realism",
        [
            "crp_real_yogi_v2",
            "crp_real_yogi_v3",
            "crp_real_amateur_v3",
            "crp_real_zy",
            "crp_real_cinema",
        ],
    ),
    ("B5_archetype", ["crp_arch_tattoo", "crp_arch_goth", "crp_arch_punk", "crp_arch_biker"]),
    (
        "B6_ultra",
        [
            "ultra_body_yogi",
            "ultra_real_ur",
            "ultra_arch_beautify",
            "ultra_arch_tattoo",
            "ultra_arch_goth",
            "ultra_arch_nerdy",
            "ultra_arch_punk",
        ],
    ),
]

REST_AFTER_BATCH_S = 120
SEED_GRID = 2  # MATRIX lock.grid_count


def probe() -> bool:
    try:
        with urllib.request.urlopen(f"{COMFY}/system_stats", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def queue_state() -> tuple[int, int, str]:
    q = json.loads(urllib.request.urlopen(f"{COMFY}/queue", timeout=5).read())
    r, p = len(q["queue_running"]), len(q["queue_pending"])
    pref = "?"
    if q["queue_running"]:
        pref = (
            q["queue_running"][0][2]
            .get("7", {})
            .get("inputs", {})
            .get("filename_prefix", "?")
        )
    return r, p, pref


def png_count(ckpt_id: str) -> int:
    d = OUT / f"lora_basis_board_{ckpt_id}_L0_basis"
    return len(list(d.glob("*.png"))) if d.exists() else 0


def expected_pngs(ckpt_ids: list[str]) -> int:
    return len(ckpt_ids) * SEED_GRID


def recent_validation_errors(limit: int = 8) -> list[str]:
    try:
        hist = json.loads(urllib.request.urlopen(f"{COMFY}/history", timeout=5).read())
    except Exception:
        return []
    errs: list[str] = []
    # history is dict prompt_id -> payload
    items = list(hist.items())[-limit:]
    for pid, payload in items:
        status = (payload or {}).get("status") or {}
        msgs = status.get("messages") or []
        for m in msgs:
            if isinstance(m, list) and m and m[0] == "execution_error":
                errs.append(f"{pid}: {m}")
            if isinstance(m, list) and m and "error" in str(m[0]).lower():
                errs.append(f"{pid}: {m[0]}")
    return errs


def queue_batch(ckpt_ids: list[str]) -> None:
    cmd = [
        sys.executable,
        str(ROOT / "scripts" / "run_focus_matrix.py"),
        "--matrix",
        str(MATRIX),
        "--ckpts",
        *ckpt_ids,
        "--queue",
    ]
    print("QUEUE", " ".join(ckpt_ids), flush=True)
    subprocess.check_call(cmd, cwd=str(ROOT))


def wait_batch(name: str, ckpt_ids: list[str], timeout_s: float = 900) -> bool:
    need = expected_pngs(ckpt_ids)
    t0 = time.monotonic()
    saw_queue = False
    while time.monotonic() - t0 < timeout_s:
        r, p, pref = queue_state()
        have = sum(png_count(c) for c in ckpt_ids)
        if r or p:
            saw_queue = True
        print(
            f"  {name}: run={r} pend={p} png={have}/{need} now={pref}",
            flush=True,
        )
        if have >= need and r == 0 and p == 0:
            return True
        if saw_queue and r == 0 and p == 0 and have < need:
            # Queue drained but PNGs missing → validation reject or crash
            time.sleep(2)
            have2 = sum(png_count(c) for c in ckpt_ids)
            if have2 < need:
                print(
                    f"  FAIL {name}: queue empty with png={have2}/{need}",
                    flush=True,
                )
                for c in ckpt_ids:
                    print(f"    {c}: {png_count(c)}", flush=True)
                return False
        time.sleep(10)
    print(f"  TIMEOUT {name}", flush=True)
    return False


def main() -> int:
    if not probe():
        print("Comfy not ready on :8188", flush=True)
        return 2
    # normalize paths in MATRIX (single backslash for Comfy combo)
    m = json.loads(MATRIX.read_text(encoding="utf-8"))
    dirty = False
    for c in m.get("checkpoints") or []:
        ck = c.get("checkpoint") or ""
        if "\\\\" in ck:
            c["checkpoint"] = ck.replace("\\\\", "\\")
            dirty = True
        for L in c.get("loras") or []:
            n = L.get("name") or ""
            if "\\\\" in n:
                L["name"] = n.replace("\\\\", "\\")
                dirty = True
    if dirty:
        MATRIX.write_text(json.dumps(m, indent=2), encoding="utf-8")
        print("Normalized double-backslash paths in MATRIX.json", flush=True)

    start = 0
    if len(sys.argv) > 1 and sys.argv[1].startswith("B"):
        for i, (name, _) in enumerate(BATCHES):
            if name.startswith(sys.argv[1]) or sys.argv[1] in name:
                start = i
                break

    for name, ckpts in BATCHES[start:]:
        # skip batch if already complete
        have = sum(png_count(c) for c in ckpts)
        need = expected_pngs(ckpts)
        if have >= need:
            print(f"SKIP {name} already {have}/{need}", flush=True)
            continue
        queue_batch(ckpts)
        ok = wait_batch(name, ckpts)
        if not ok:
            print("Stopping; fix Comfy/paths then re-run.", flush=True)
            return 1
        print(f"REST {REST_AFTER_BATCH_S}s after {name}", flush=True)
        time.sleep(REST_AFTER_BATCH_S)
    print("ALL BATCHES DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
