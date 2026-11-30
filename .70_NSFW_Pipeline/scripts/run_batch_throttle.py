#!/usr/bin/env python3
"""Expand a focus MATRIX and feed Comfy in throttled batches.

Supports recipe_blocks (eth/pose variants) with advancing seeds.

Usage:
  python run_batch_throttle.py --matrix …/MATRIX.json --skip-existing --keep-going
  python run_batch_throttle.py --matrix …/MATRIX.json --dry-run
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time
import urllib.request
from dataclasses import replace
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from comfyui_harness.comfy_runtime import ensure_running  # noqa: E402
from comfyui_harness.generation_run import GenerationRun, GenerationRuns, HttpComfyClient  # noqa: E402
from comfyui_harness.hub_runs import write_workflows  # noqa: E402
from comfyui_harness.paths import MATRIX_SEEDS_OUT  # noqa: E402
from run_focus_matrix import (  # noqa: E402
    apply_checkpoint,
    build_per_subject_runs,
    compose_matrix_runs,
    build_spec,
    load_matrix,
    phase_by_id,
    select_checkpoints,
)


COMFY_URL = "http://127.0.0.1:8188"


def queue_depth(url: str = COMFY_URL) -> tuple[int, int]:
    with urllib.request.urlopen(f"{url}/queue", timeout=10) as r:
        q = json.loads(r.read().decode())
    running = len(q.get("queue_running") or [])
    pending = len(q.get("queue_pending") or [])
    return running, pending


def recipe_blocks(matrix: dict) -> list[dict]:
    blocks = list(matrix.get("recipe_blocks") or [])
    if blocks:
        return blocks
    # Legacy flat matrix → one synthetic block
    return [
        {
            "id": matrix.get("id") or "default",
            "label": matrix.get("id") or "default",
            "session_tag": "",
            "cycle_after": True,
            "subjects": list(matrix.get("subjects") or []),
            "phases": list(matrix.get("phases") or []),
        }
    ]


def apply_recipe_block(matrix: dict, block: dict) -> dict:
    """Overlay block subjects/phases and session prefix onto a matrix copy."""
    m = copy.deepcopy(matrix)
    m["subjects"] = list(block.get("subjects") or [])
    m["phases"] = list(block.get("phases") or [])
    tag = (block.get("session_tag") or block.get("id") or "").strip()
    base = (m.get("run") or {}).get("session_prefix") or m.get("id") or "matrix"
    # Preserve exact legacy prefix for east_euro so skip-existing matches prior queues
    if tag == "ee" or block.get("id") == "east_euro":
        prefix = "ee_pose_bg_seeds"
    elif tag:
        prefix = f"{base}_{tag}"
    else:
        prefix = base
    m.setdefault("run", {})["session_prefix"] = prefix
    m.setdefault("run", {})["default_phases"] = [p["id"] for p in m["phases"]]
    m["_recipe_block_id"] = block.get("id") or ""
    return m


def expand_matrix_runs(
    matrix: dict,
    *,
    phases: list[str],
    ckpt_ids: list[str] | None,
    seed_start: int,
    seed_stride: int,
) -> list[GenerationRun]:
    """Ckpt-major x phase x (subject x local grid), then re-seed globally unique."""
    ckpt_rows = select_checkpoints(matrix, ckpt_ids)
    matrices: list[tuple[str, dict]] = (
        [(c["id"], apply_checkpoint(matrix, c)) for c in ckpt_rows]
        if ckpt_rows
        else [("", matrix)]
    )
    raw: list[GenerationRun] = []
    for _ckpt_id, m in matrices:
        for pid in phases:
            phase = phase_by_id(m, pid)
            if phase.get("per_subject_neg"):
                runs, _session = build_per_subject_runs(m, phase)
            else:
                spec = build_spec(m, phase)
                runs, _ex = compose_matrix_runs(spec)
            raw.extend(runs)

    block_id = matrix.get("_recipe_block_id") or ""
    out: list[GenerationRun] = []
    for idx, run in enumerate(raw):
        seed = int(seed_start) + idx * int(seed_stride)
        base_name = run.run_name
        if "_s" in base_name:
            base_name = base_name.rsplit("_s", 1)[0]
        new_name = f"{base_name}_s{seed}"
        prefix = run.output_prefix
        if prefix.endswith(run.run_name):
            prefix = prefix[: -len(run.run_name)] + new_name
        else:
            prefix = f"{prefix}_s{seed}"
        meta = dict(run.metadata or {})
        meta["seed_role"] = "grid"
        meta["seed_index"] = idx
        meta["seed_block_start"] = int(seed_start)
        meta["recipe_block"] = block_id
        out.append(
            replace(
                run,
                run_name=new_name,
                seed=seed,
                output_prefix=prefix,
                metadata=meta,
            )
        )
    return out


def wait_until_below(resume_below: int, poll_seconds: float) -> tuple[int, int]:
    while True:
        running, pending = queue_depth()
        depth = running + pending
        if depth < resume_below:
            return running, pending
        print(
            f"  queue running={running} pending={pending} (wait until < {resume_below})",
            flush=True,
        )
        time.sleep(poll_seconds)


def wait_until_idle(poll_seconds: float) -> None:
    """Wait until Comfy has nothing running or pending."""
    while True:
        running, pending = queue_depth()
        if running == 0 and pending == 0:
            print("  queue idle (0 running, 0 pending)", flush=True)
            return
        print(
            f"  queue running={running} pending={pending} (wait until idle)",
            flush=True,
        )
        time.sleep(poll_seconds)


def reconcile_completed_runs(gr: GenerationRuns, runs: list[dict]) -> list[dict]:
    """Persist terminal outcomes for submitted runs after Comfy drains."""
    results = []
    for item in runs:
        run_id = item.get("run_id")
        if run_id is None:
            continue
        try:
            result = gr.resume(int(run_id), wait=False)
            results.append({"run_id": run_id, "ok": result.ok, "error": result.error})
        except Exception as exc:
            results.append({"run_id": run_id, "ok": False, "error": str(exc)})
    return results


def gpu_rest(rest_seconds: float, *, why: str) -> None:
    """Idle pause so the GPU can cool between batches/rounds."""
    if rest_seconds <= 0:
        return
    mins = rest_seconds / 60.0
    print(
        f"GPU rest {mins:.0f} min before {why} "
        f"(sleep {int(rest_seconds)}s)...",
        flush=True,
    )
    time.sleep(rest_seconds)


def write_round_workflows(runs: list[GenerationRun]) -> None:
    by_session: dict[str, list[GenerationRun]] = {}
    for run in runs:
        by_session.setdefault(run.session_name, []).append(run)
    for session, group in by_session.items():
        out_dir = MATRIX_SEEDS_OUT / "matrix" / session
        written = write_workflows(group, out_dir)
        print(f"wrote {len(written)} workflows -> {out_dir}", flush=True)


def queue_runs(
    runs: list[GenerationRun],
    *,
    gr: GenerationRuns,
    batch_size: int,
    resume_below: int,
    poll_seconds: float,
    skip_existing: bool,
    summary: dict,
    progress_path: Path,
    rest_seconds: float = 0,
) -> None:
    remaining = list(runs)
    if skip_existing:
        kept: list[GenerationRun] = []
        for run in remaining:
            try:
                existing = gr.find(run.session_name, run.run_name)
            except ValueError:
                # Duplicate rows from prior multi-throttle floods — treat as done.
                summary["skipped"].append(
                    {"run_name": run.run_name, "run_id": None, "seed": run.seed, "ambiguous": True}
                )
                continue
            if existing is not None:
                summary["skipped"].append(
                    {"run_name": run.run_name, "run_id": existing.run_id, "seed": run.seed}
                )
            else:
                kept.append(run)
        print(
            f"skip-existing: {len(summary['skipped'])} skipped cumulative, "
            f"{len(kept)} to queue this block",
            flush=True,
        )
        remaining = kept

    batch_num = 0
    while remaining:
        # Drain fully, then cool down, then load — never refill at depth~15.
        if batch_num == 0:
            running, pending = queue_depth()
            if running or pending:
                print(
                    f"  startup queue running={running} pending={pending}; "
                    f"drain to idle before first submit",
                    flush=True,
                )
                wait_until_idle(poll_seconds)
                gpu_rest(rest_seconds, why="first batch after drain")
        else:
            wait_until_below(resume_below, poll_seconds)
            wait_until_idle(poll_seconds)
            reconciled = reconcile_completed_runs(gr, summary["queued"])
            summary["reconciliation"] = reconciled
            progress_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
            gpu_rest(rest_seconds, why=f"batch {batch_num + 1}")
        running, pending = queue_depth()
        batch = remaining[:batch_size]
        remaining = remaining[batch_size:]
        batch_num += 1
        print(
            f"=== batch {batch_num}: submit {len(batch)} "
            f"(queue was running={running} pending={pending}; {len(remaining)} left) ===",
            flush=True,
        )
        for run in batch:
            try:
                handle = gr.submit(run)
                summary["queued"].append(
                    {
                        "run_name": run.run_name,
                        "run_id": handle.run_id,
                        "prompt_id": handle.prompt_id,
                        "seed": run.seed,
                        "session_name": run.session_name,
                        "ckpt_id": (run.metadata or {}).get("ckpt_id"),
                        "phase_id": (run.metadata or {}).get("phase_id"),
                        "recipe_block": (run.metadata or {}).get("recipe_block"),
                        "round": summary.get("round"),
                    }
                )
            except Exception as e:
                summary["errors"].append({"run_name": run.run_name, "error": str(e)})
                print(f"  FAIL {run.run_name}: {e}", flush=True)
        progress_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(
            f"  submitted cumulative={len(summary['queued'])} errors={len(summary['errors'])}",
            flush=True,
        )


def build_block_schedule(blocks: list[dict], *, resume_block: str | None) -> list[dict]:
    """First pass: all blocks from resume_block onward once. Then cycle cycle_after blocks."""
    ids = [b.get("id") for b in blocks]
    start = 0
    if resume_block and resume_block in ids:
        start = ids.index(resume_block)
    first_pass = blocks[start:]
    cycle = [b for b in blocks if b.get("cycle_after")]
    return first_pass, cycle


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--matrix", type=Path, required=True)
    ap.add_argument("--phases", nargs="*", default=None)
    ap.add_argument("--ckpts", nargs="*", default=None)
    ap.add_argument("--batch-size", type=int, default=None)
    ap.add_argument("--resume-below", type=int, default=None)
    ap.add_argument("--seed-start", type=int, default=None)
    ap.add_argument("--seed-stride", type=int, default=None)
    ap.add_argument("--poll-seconds", type=float, default=12.0)
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--keep-going", action="store_true")
    ap.add_argument("--max-rounds", type=int, default=None)
    ap.add_argument("--until-hours", type=float, default=None)
    ap.add_argument("--resume-block", default=None, help="Start first pass at this recipe_block id")
    ap.add_argument(
        "--rest-seconds",
        type=float,
        default=None,
        help="GPU cool-down after queue drains, before next batch/round (default 600)",
    )
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--miga", action="store_true", help="Persist generation_runs to miga.db")
    args = ap.parse_args()

    matrix = load_matrix(args.matrix)
    throttle = (matrix.get("run") or {}).get("throttle") or {}
    batch_size = int(args.batch_size or throttle.get("batch_size") or 50)
    resume_below = int(args.resume_below or throttle.get("resume_below") or 15)
    seed_start = int(
        args.seed_start or throttle.get("seed_start") or matrix["lock"].get("seed") or 10000
    )
    seed_stride = int(
        args.seed_stride
        or throttle.get("seed_stride")
        or matrix["lock"].get("grid_stride")
        or 1000
    )
    rest_seconds = float(
        args.rest_seconds
        if args.rest_seconds is not None
        else throttle.get("rest_seconds", 600)
    )
    keep_going = bool(args.keep_going or throttle.get("keep_going"))
    max_rounds = args.max_rounds
    if max_rounds is None and throttle.get("max_rounds") is not None:
        max_rounds = int(throttle["max_rounds"])
    until_hours = args.until_hours
    if until_hours is None and throttle.get("until_hours") is not None:
        until_hours = float(throttle["until_hours"])
    resume_block = args.resume_block or throttle.get("resume_block")

    blocks = recipe_blocks(matrix)
    first_pass, cycle = build_block_schedule(blocks, resume_block=resume_block)
    if not first_pass and not cycle:
        print("No recipe blocks", file=sys.stderr)
        return 2

    # Probe size from first scheduled block
    probe_m = apply_recipe_block(matrix, first_pass[0] if first_pass else cycle[0])
    probe_phases = [p["id"] for p in probe_m["phases"]]
    probe = expand_matrix_runs(
        probe_m,
        phases=probe_phases,
        ckpt_ids=args.ckpts,
        seed_start=seed_start,
        seed_stride=seed_stride,
    )
    block_size = len(probe)
    if block_size == 0:
        return 2

    print(
        json.dumps(
            {
                "matrix_id": matrix.get("id"),
                "block_size": block_size,
                "seed_start": seed_start,
                "seed_stride": seed_stride,
                "batch_size": batch_size,
                "resume_below": resume_below,
                "rest_seconds": rest_seconds,
                "keep_going": keep_going,
                "max_rounds": max_rounds,
                "until_hours": until_hours,
                "resume_block": resume_block,
                "first_pass": [b.get("id") for b in first_pass],
                "cycle": [b.get("id") for b in cycle],
                "dry_run": args.dry_run,
            },
            indent=2,
        ),
        flush=True,
    )

    progress_path = args.matrix.parent / "THROTTLE_PROGRESS.json"
    summary: dict = {
        "matrix_id": matrix.get("id"),
        "block_size": block_size,
        "rounds": [],
        "queued": [],
        "skipped": [],
        "errors": [],
    }

    if args.dry_run:
        write_round_workflows(probe)
        summary["rounds"].append(
            {
                "round": 0,
                "recipe_block": probe_m.get("_recipe_block_id"),
                "seed_first": probe[0].seed,
                "seed_last": probe[-1].seed,
                "run_count": block_size,
            }
        )
        progress_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        return 0

    ensured = ensure_running(timeout_seconds=180, spawn=True)
    if not ensured.get("ready"):
        print(json.dumps({"error": "comfy not ready", "comfy": ensured}, indent=2), file=sys.stderr)
        return 1

    t0 = time.time()
    round_i = 0
    next_seed = seed_start

    # Infinite iterator: first_pass once, then cycle forever (or stop)
    def block_iter():
        for b in first_pass:
            yield b
        if not keep_going:
            return
        if not cycle:
            # fall back to repeating last first_pass block
            last = first_pass[-1] if first_pass else None
            while last is not None:
                yield last
            return
        while True:
            for b in cycle:
                yield b

    with GenerationRuns(HttpComfyClient(), record_miga=args.miga) as gr:
        for block in block_iter():
            if max_rounds is not None and round_i >= max_rounds:
                print(f"stop: max-rounds={max_rounds}", flush=True)
                break
            if until_hours is not None and (time.time() - t0) / 3600.0 >= until_hours:
                print(f"stop: until-hours={until_hours}", flush=True)
                break

            if round_i > 0:
                wait_until_idle(args.poll_seconds)
                gpu_rest(rest_seconds, why=f"round {round_i} block={block.get('id')}")

            m = apply_recipe_block(matrix, block)
            phases = args.phases or [p["id"] for p in m["phases"]]
            if not phases:
                print(f"skip empty phases for block {block.get('id')}", flush=True)
                continue

            runs = expand_matrix_runs(
                m,
                phases=phases,
                ckpt_ids=args.ckpts,
                seed_start=next_seed,
                seed_stride=seed_stride,
            )
            seed_first = runs[0].seed
            seed_last = runs[-1].seed
            print(
                f"### round {round_i} block={block.get('id')}: "
                f"seeds {seed_first}..{seed_last} ({len(runs)} runs) ###",
                flush=True,
            )
            write_round_workflows(runs)
            summary["round"] = round_i
            summary["rounds"].append(
                {
                    "round": round_i,
                    "recipe_block": block.get("id"),
                    "seed_first": seed_first,
                    "seed_last": seed_last,
                    "run_count": len(runs),
                }
            )
            queue_runs(
                runs,
                gr=gr,
                batch_size=batch_size,
                resume_below=resume_below,
                poll_seconds=args.poll_seconds,
                skip_existing=args.skip_existing,
                summary=summary,
                progress_path=progress_path,
                rest_seconds=rest_seconds,
            )

            next_seed = seed_last + seed_stride
            round_i += 1

            if not keep_going and round_i >= len(first_pass):
                break

        # A successful process exit means all submitted work has reached a
        # terminal Comfy state and those outcomes have been written to Miga.
        if summary["queued"]:
            wait_until_idle(args.poll_seconds)
            summary["reconciliation"] = reconcile_completed_runs(gr, summary["queued"])

    (args.matrix.parent / "LAST_RUN.json").write_text(
        json.dumps(
            {
                "mode": "throttle",
                "queued_count": len(summary["queued"]),
                "skipped_count": len(summary["skipped"]),
                "error_count": len(summary["errors"]),
                "rounds_started": len(summary["rounds"]),
                **summary,
            },
            indent=2,
            default=str,
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "done": True,
                "queued_count": len(summary["queued"]),
                "skipped_count": len(summary["skipped"]),
                "error_count": len(summary["errors"]),
                "rounds_started": len(summary["rounds"]),
            },
            indent=2,
        ),
        flush=True,
    )
    return 1 if summary["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
