#!/usr/bin/env python3
"""Reproduce a Manual Analysis focus matrix (eth_strip_focus) via Hub compose path.

Usage:
  python run_focus_matrix.py                          # dry-run default phases L0+L1
  python run_focus_matrix.py --phases L0_eth --queue  # stack subjects (no per-image wait)
  python run_focus_matrix.py --queue --wait-ckpt      # all images per ckpt, then drain before next
  python run_focus_matrix.py --matrix …/MATRIX.json --ckpts pony_v23
  python run_focus_matrix.py --list
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from comfyui_harness.generation_run import (  # noqa: E402
    GenerationRun,
    GenerationRuns,
    HttpComfyClient,
)
from comfyui_harness.hub_runs import (  # noqa: E402
    attach_subject_context,
    compose_matrix_runs,
    materialize_and_queue,
    MatrixSpec,
)
from comfyui_harness.manual_analysis import append_runlog, export_exercise_pack  # noqa: E402
from comfyui_harness.paths import MATRIX_SEEDS_OUT  # noqa: E402
from comfyui_harness.comfy_runtime import ensure_running  # noqa: E402
from comfyui_harness.poller import wait_for_queue_clear  # noqa: E402
from comfyui_harness.prompt_recipe import PromptRecipe  # noqa: E402
from comfyui_harness.seed_policy import grid, screening  # noqa: E402

DEFAULT_MATRIX = (
    _PIPELINE / "manual_analysis" / "matrices" / "eth_strip_focus" / "MATRIX.json"
)


def load_matrix(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def phase_by_id(matrix: dict, phase_id: str) -> dict:
    for p in matrix.get("phases") or []:
        if p.get("id") == phase_id:
            return p
    raise KeyError(phase_id)


def apply_checkpoint(matrix: dict, ckpt: dict, *, ckpt_index: int | None = None) -> dict:
    """Overlay a checkpoints[] row onto lock / quality / neg / session prefix.

    ckpt_index (1-based) prefixes the session so folder sort order matches queue
    order: ``…_c01_ultra_bsy_…`` before ``…_c02_crp_v17_…``.
    """
    m = copy.deepcopy(matrix)
    lock = m.setdefault("lock", {})
    lock["checkpoint"] = ckpt["checkpoint"]
    lock["ckpt_id"] = ckpt["id"]
    lock["family"] = ckpt.get("family") or ""
    if ckpt_index is not None:
        lock["ckpt_index"] = int(ckpt_index)
    for k in (
        "steps",
        "cfg",
        "sampler",
        "scheduler",
        "stack_id",
        "seed",
        "width",
        "height",
        "clip_skip",
        "grid_count",
        "grid_stride",
        "seed_mode",
    ):
        if k in ckpt:
            lock[k] = ckpt[k]
    if "quality" in ckpt:
        m["quality"] = ckpt["quality"]
    if "neg_base" in ckpt:
        m["neg_base"] = ckpt["neg_base"]
    if "loras" in ckpt:
        lock["loras"] = list(ckpt["loras"] or [])
    prefix = m.get("run", {}).get("session_prefix") or m["id"]
    ckpt_token = ckpt["id"]
    if ckpt_index is not None:
        ckpt_token = f"c{int(ckpt_index):02d}_{ckpt['id']}"
    m.setdefault("run", {})["session_prefix"] = f"{prefix}_{ckpt_token}"
    return m


def select_checkpoints(matrix: dict, ckpt_ids: list[str] | None) -> list[dict]:
    rows = list(matrix.get("checkpoints") or [])
    if not rows:
        return []
    if ckpt_ids:
        want = set(ckpt_ids)
        picked = [c for c in rows if c["id"] in want]
        missing = want - {c["id"] for c in picked}
        if missing:
            raise SystemExit(f"Unknown --ckpts: {sorted(missing)}")
        return picked
    return [c for c in rows if not c.get("skip_queue_default")]


def phase_subjects(matrix: dict, phase: dict) -> list[dict]:
    """Phase may override subjects[] (e.g. soft-trigger arm vs cup-letter arm)."""
    return list(phase.get("subjects") or matrix["subjects"])


def build_spec(matrix: dict, phase: dict) -> MatrixSpec:
    lock = matrix["lock"]
    subjects = phase_subjects(matrix, phase)
    axis_values = [s["subject"] for s in subjects]
    keys = [s["key"] for s in subjects]
    negs = [matrix["neg_base"]]
    if phase.get("use_opposite_neg"):
        # One combined opposite block (short); per-card opposite is ideal but
        # Prompt Exercise varies only subject — fold uniques into a shared line.
        opp = sorted({o for s in subjects for o in (s.get("neg_opposite") or "").split(", ") if o})
        if opp:
            negs.append(", ".join(opp))
    session = f"{matrix['run']['session_prefix']}_{phase['id']}"
    return MatrixSpec(
        checkpoint=lock["checkpoint"],
        recipe_parts={
            "quality": matrix["quality"],
            "subject": "PLACEHOLDER",
            "act": phase["act"],
            "camera": phase.get("camera") or matrix["camera"],
            "negatives": negs,
            "extras": {
                "matrix_id": matrix["id"],
                "phase_id": phase["id"],
                "ckpt_id": lock.get("ckpt_id") or "",
                "family": lock.get("family") or "",
                "char_keys": keys,
                "breast_token": phase.get("breast_token") or "",
                "grade": phase.get("grade") or "",
            },
        },
        loras=list(lock.get("loras") or []),
        stack_id=(lock.get("stack_id") or "").strip(),
        session_name=session,
        seed_mode=lock.get("seed_mode") or "screening",
        seed=int(phase.get("seed") or lock.get("seed") or 42100),
        grid_count=int(lock.get("grid_count") or 1),
        grid_stride=int(lock.get("grid_stride") or 100),
        axis_name=phase.get("axis") or "subject",
        axis_values=axis_values,
        steps=int(lock.get("steps") or 30),
        cfg=float(lock.get("cfg") or 6.0),
        sampler=lock.get("sampler") or "dpmpp_2m",
        scheduler=lock.get("scheduler") or "karras",
        width=int(lock.get("width") or 832),
        height=int(lock.get("height") or 1216),
        as_exercise=bool(phase.get("as_exercise", True)),
        hypothesis=f"{matrix['id']}:{phase['id']} — {matrix.get('hypothesis', '')[:120]}",
    )


def _slug_key(key: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "-" for c in key)[:40]


def _neg_base_for_phase(matrix: dict, phase: dict) -> str:
    if phase.get("neg_base"):
        base = str(phase["neg_base"])
    else:
        base = str(matrix.get("neg_base") or "")
        if phase.get("allow_clothes"):
            parts = [p.strip() for p in base.split(",") if p.strip().lower() != "clothes"]
            base = ", ".join(parts)
    extra = str(phase.get("neg_extra") or phase.get("neg_base_extra") or "").strip()
    if extra:
        return f"{base}, {extra}" if base else extra
    return base


def _seed_pairs(lock: dict, phase: dict) -> list[tuple[int, str]]:
    """Explicit seeds[] list, else screening one-seed, or grid(base, i, stride)."""
    raw = phase["seeds"] if "seeds" in phase else lock.get("seeds")
    if raw:
        out: list[tuple[int, str]] = []
        for s in raw:
            out.append((screening(int(s)).value, "screening"))
        if not out:
            raise ValueError("seeds[] must be nonempty")
        return out
    base = int(phase.get("seed") or lock.get("seed") or 42100)
    mode = (phase.get("seed_mode") or lock.get("seed_mode") or "screening").strip()
    if mode == "grid":
        count = max(1, int(phase.get("grid_count") or lock.get("grid_count") or 1))
        stride = int(phase.get("grid_stride") or lock.get("grid_stride") or 100)
        return [(grid(base, i, stride).value, "grid") for i in range(count)]
    return [(screening(base).value, "screening")]


def _part_order_for_phase(matrix: dict, phase: dict) -> tuple[str, ...]:
    """Optional MATRIX/phase part_order; default quality→subject→act→camera."""
    raw = phase.get("part_order") or matrix.get("part_order")
    if not raw:
        return ("quality", "subject", "act", "camera")
    order = tuple(str(x) for x in raw)
    allowed = {"quality", "subject", "act", "camera"}
    if not order or any(x not in allowed for x in order):
        raise ValueError(f"invalid part_order: {raw!r}")
    return order


def _dedupe_chunks_flag(matrix: dict, phase: dict) -> bool:
    if "dedupe_chunks" in phase:
        return bool(phase["dedupe_chunks"])
    if "dedupe_chunks" in matrix:
        return bool(matrix["dedupe_chunks"])
    return bool((matrix.get("lock") or {}).get("dedupe_chunks"))


def _quality_for_run(matrix: dict, phase: dict, lock: dict) -> str:
    if phase.get("quality"):
        return str(phase["quality"])
    if lock.get("quality"):
        return str(lock["quality"])
    return str(matrix.get("quality") or "")


def build_per_subject_runs(matrix: dict, phase: dict) -> tuple[list[GenerationRun], str]:
    """One run per subject (× seed grid) with that card's own opposite NEG."""
    lock = matrix["lock"]
    subjects = phase_subjects(matrix, phase)
    session = f"{matrix['run']['session_prefix']}_{phase['id']}"
    seed_pairs = _seed_pairs(lock, phase)
    prefix_root = f"matrix/{session}"
    neg_base = _neg_base_for_phase(matrix, phase)
    part_order = _part_order_for_phase(matrix, phase)
    quality = _quality_for_run(matrix, phase, lock)
    runs: list[GenerationRun] = []
    for si, (seed_val, seed_role) in enumerate(seed_pairs):
        for i, s in enumerate(subjects):
            negs = [neg_base]
            if phase.get("use_opposite_neg") and s.get("neg_opposite"):
                negs.append(s["neg_opposite"])
            recipe = PromptRecipe(
                quality=quality,
                subject=s["subject"],
                act=phase["act"],
                camera=phase.get("camera") or matrix.get("camera") or "",
                negatives=negs,
                part_order=part_order,
                dedupe_chunks=_dedupe_chunks_flag(matrix, phase),
                extras={
                    "matrix_id": matrix["id"],
                    "phase_id": phase["id"],
                    "ckpt_id": lock.get("ckpt_id") or "",
                    "family": lock.get("family") or "",
                    "char_key": s["key"],
                    "grade": phase.get("grade") or "",
                },
            )
            positive, negative = recipe.render()
            repeats = recipe.repeat_report()
            if repeats:
                # Still warn when dedupe is on — report is pre-dedupe across parts.
                print(
                    f"WARN repeated chunks {s['key']}/{lock.get('ckpt_id')}: "
                    + ", ".join(f"{c}×{n}" for c, n in repeats)
                    + (" (deduped in render)" if recipe.dedupe_chunks else "")
                )
            ckpt_id = str(lock.get("ckpt_id") or "ckpt")
            ckpt_ord = lock.get("ckpt_index")
            ckpt_tag = f"c{int(ckpt_ord):02d}-{ckpt_id}" if ckpt_ord else ckpt_id
            label = f"{ckpt_tag}__{si:02d}_{i:02d}_{_slug_key(s['key'])}_s{seed_val}"
            meta = {
                "seed_role": seed_role,
                "stack_id": lock.get("stack_id"),
                "axis_name": "subject",
                "axis_value": s["subject"],
                "axis_index": i,
                "char_key": s["key"],
                "ckpt_id": lock.get("ckpt_id") or "",
                "ckpt_index": lock.get("ckpt_index"),
                "family": lock.get("family") or "",
                "matrix_id": matrix["id"],
                "phase_id": phase["id"],
                "prompt_parts": recipe.parts_dict(),
                "matrix_session": session,
            }
            # Seed Library purpose (separate from seed_role). Prefer MATRIX lock / root.
            cats = (
                phase.get("seed_categories")
                or lock.get("seed_categories")
                or matrix.get("seed_categories")
            )
            one = (
                phase.get("seed_category")
                or lock.get("seed_category")
                or matrix.get("seed_category")
            )
            if isinstance(cats, list) and cats:
                meta["seed_categories"] = [str(c) for c in cats]
            elif isinstance(one, str) and one.strip():
                meta["seed_category"] = one.strip()
            elif matrix.get("id") == "checkpoint_bare_prior":
                meta["seed_categories"] = ["base", "checkpoint_prior"]
            clip_raw = phase.get("clip_skip", lock.get("clip_skip"))
            clip_skip = int(clip_raw) if clip_raw is not None and str(clip_raw).strip() != "" else None
            run = GenerationRun(
                run_name=label,
                checkpoint_path=lock["checkpoint"],
                positive_prompt=positive,
                negative_prompt=negative,
                seed=seed_val,
                steps=int(lock.get("steps") or 30),
                cfg=float(lock.get("cfg") or 6.0),
                sampler=lock.get("sampler") or "dpmpp_2m",
                scheduler=lock.get("scheduler") or "karras",
                width=int(lock.get("width") or 832),
                height=int(lock.get("height") or 1216),
                output_prefix=f"{prefix_root}/{label}",
                loras=list(phase.get("loras") or lock.get("loras") or []),
                session_name=session,
                metadata=meta,
                clip_skip=clip_skip,
            )
            slug = str(s.get("atlas_slug") or "").strip()
            if slug:
                attach_subject_context([run], slug)
            runs.append(run)
    return runs, session


def run_phase(
    matrix: dict,
    phase_id: str,
    *,
    queue: bool,
    wait: bool,
    export_pack: bool,
    skip_existing: bool = False,
    record_miga: bool = False,
) -> dict:
    phase = phase_by_id(matrix, phase_id)
    exercise_id = None
    if phase.get("per_subject_neg"):
        runs, session = build_per_subject_runs(matrix, phase)
    else:
        spec = build_spec(matrix, phase)
        runs, exercise_id = compose_matrix_runs(spec)
        session = spec.session_name
    if queue:
        ensured = ensure_running(timeout_seconds=180, spawn=True)
        if not ensured.get("ready"):
            return {"phase": phase_id, "error": "comfy not ready", "comfy": ensured}
        out_dir = (
            MATRIX_SEEDS_OUT / "exercises" / exercise_id
            if exercise_id
            else MATRIX_SEEDS_OUT / "matrix" / session
        )
    else:
        out_dir = MATRIX_SEEDS_OUT / "matrix" / session
    result = materialize_and_queue(
        runs,
        out_dir=out_dir,
        queue=queue,
        wait=wait,
        exercise_id=exercise_id,
        skip_existing=skip_existing,
        record_miga=record_miga,
    )
    result["phase"] = phase_id
    result["session_name"] = session
    result["exercise_id"] = exercise_id
    result["ckpt_id"] = (matrix.get("lock") or {}).get("ckpt_id") or ""
    result["char_keys"] = [s["key"] for s in phase_subjects(matrix, phase)]
    append_runlog(
        matrix["id"],
        tier=f"{phase_id}:{result['ckpt_id']}" if result["ckpt_id"] else phase_id,
        note=f"{'queue' if queue else 'dry'} n={result.get('run_count')} ex={exercise_id or session}",
    )
    if export_pack and exercise_id:
        pack = export_exercise_pack(
            exercise_id,
            pack_id=f"{matrix['id']}_{phase_id}",
            char_keys=[s["key"] for s in phase_subjects(matrix, phase)],
        )
        result["pack"] = pack
    return result


def _reconcile_queued_runs(queued: list[dict], run_store) -> dict:
    """Persist terminal Comfy results for a drained checkpoint's queued runs."""
    summary = {"completed": 0, "failed": 0, "pending": 0, "errors": []}
    for item in queued:
        run_id = item.get("run_id")
        if run_id is None:
            continue
        if item.get("prompt_id") is None:
            try:
                existing = run_store.record(int(run_id))
            except (AttributeError, KeyError, ValueError):
                existing = None
            if existing and existing.get("status") in {"completed", "failed"}:
                ok = existing["status"] == "completed"
                item.update(ok=ok, output_path=existing.get("output_path"), error=None if ok else "failed before a prompt ID was recorded")
                if ok:
                    summary["completed"] += 1
                else:
                    summary["failed"] += 1
                    summary["errors"].append(f"run {run_id}: failed before a prompt ID was recorded")
                continue
        try:
            result = run_store.resume(int(run_id), wait=False)
        except Exception as exc:
            message = f"run {run_id} reconciliation error: {exc}"
            item.update(ok=False, output_path=None, error=message)
            summary["errors"].append(message)
            continue

        item.update(
            ok=result.ok,
            output_path=result.output_path or (result.output_paths[0] if result.output_paths else None),
            error=result.error,
        )
        if result.ok:
            summary["completed"] += 1
        elif result.error == "pending":
            summary["pending"] += 1
        else:
            summary["failed"] += 1
            summary["errors"].append(f"run {run_id}: {result.error or 'unknown failure'}")
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    ap.add_argument("--list", action="store_true", help="List phases / checkpoints and exit")
    ap.add_argument(
        "--phases",
        nargs="*",
        default=None,
        help="Phase ids (default: MATRIX run.default_phases)",
    )
    ap.add_argument(
        "--ckpts",
        nargs="*",
        default=None,
        help="Checkpoint ids from MATRIX checkpoints[] (default: all not skip_queue_default)",
    )
    ap.add_argument(
        "--queue",
        action="store_true",
        help="Submit runs to Comfy. Default stacks every subject for a ckpt×phase in one pass.",
    )
    ap.add_argument(
        "--wait",
        action="store_true",
        help="Serial per image (slow). Prefer --wait-ckpt for multi-subject boards.",
    )
    ap.add_argument(
        "--wait-ckpt",
        action="store_true",
        help=(
            "Per checkpoint: queue ALL phases/subjects for that ckpt (stack), "
            "then wait for Comfy queue to drain before the next ckpt. "
            "Keeps one model loaded for its full board slice."
        ),
    )
    ap.add_argument(
        "--miga",
        action="store_true",
        help="Persist generation_runs to miga.db and refresh run_index (default: off)",
    )
    ap.add_argument(
        "--skip-existing",
        action="store_true",
        help="With --miga: skip run_name already present in miga for that session",
    )
    ap.add_argument(
        "--export-pack",
        action="store_true",
        help="After phase, export Manual Analysis Pack from exercise id",
    )
    args = ap.parse_args()
    matrix = load_matrix(args.matrix)
    if args.list:
        ckpts = [
            c
            for c in (matrix.get("checkpoints") or [])
            if not c.get("skip_queue_default")
        ]
        print(
            json.dumps(
                {
                    "id": matrix["id"],
                    "phases": [p["id"] for p in matrix["phases"]],
                    "checkpoint_queue_order": [
                        {
                            "order": i + 1,
                            "id": c["id"],
                            "family": c.get("family"),
                            "checkpoint": c.get("checkpoint"),
                            "folder_token": f"c{i+1:02d}_{c['id']}",
                        }
                        for i, c in enumerate(ckpts)
                    ],
                    "checkpoints": [
                        {
                            "id": c["id"],
                            "family": c.get("family"),
                            "skip_default": bool(c.get("skip_queue_default")),
                            "reuse": c.get("reuse_matrix"),
                        }
                        for c in (matrix.get("checkpoints") or [])
                    ],
                },
                indent=2,
            )
        )
        return 0
    phases = args.phases or list(matrix.get("run", {}).get("default_phases") or [])
    if not phases:
        print("No phases selected", file=sys.stderr)
        return 2
    ckpt_rows = select_checkpoints(matrix, args.ckpts)
    matrices: list[tuple[str, dict]] = []
    if ckpt_rows:
        matrices = [
            (c["id"], apply_checkpoint(matrix, c, ckpt_index=i + 1))
            for i, c in enumerate(ckpt_rows)
        ]
        print("=== checkpoint queue order ===", flush=True)
        for i, c in enumerate(ckpt_rows, start=1):
            print(
                f"  c{i:02d}  {c['id']}  ->  {c.get('checkpoint')}",
                flush=True,
            )
        print(flush=True)
    else:
        matrices = [("", matrix)]
    summaries = []
    for ckpt_id, m in matrices:
        for pid in phases:
            ord_tag = ""
            idx = (m.get("lock") or {}).get("ckpt_index")
            if idx:
                ord_tag = f"c{int(idx):02d} "
            label = f"{ord_tag}{pid}" + (f" @ {ckpt_id}" if ckpt_id else "")
            print(f"=== {label} ===", flush=True)
            # Per-image --wait only when not using --wait-ckpt (ckpt mode stacks then drains).
            per_image_wait = bool(args.wait) and not bool(args.wait_ckpt)
            summaries.append(
                run_phase(
                    m,
                    pid,
                    queue=args.queue,
                    wait=per_image_wait,
                    export_pack=args.export_pack,
                    skip_existing=args.skip_existing,
                    record_miga=args.miga,
                )
            )
            print(
                json.dumps(
                    {
                        k: summaries[-1].get(k)
                        for k in (
                            "phase",
                            "ckpt_id",
                            "exercise_id",
                            "session_name",
                            "run_count",
                            "queued_count",
                            "skipped_count",
                            "out_dir",
                            "error",
                            "pack",
                        )
                    },
                    indent=2,
                ),
                flush=True,
            )
        if args.queue and args.wait_ckpt and ckpt_id:
            print(f"=== wait-ckpt drain @ {ckpt_id} ===", flush=True)
            cleared = wait_for_queue_clear(max_wait=3600)
            drain = {"ckpt_id": ckpt_id, "queue_cleared": cleared}
            if cleared:
                batch = [
                    item
                    for summary in summaries
                    if summary.get("ckpt_id") == ckpt_id
                    for item in summary.get("queued", [])
                ]
                with GenerationRuns(HttpComfyClient(), record_miga=args.miga) as run_store:
                    reconciled = _reconcile_queued_runs(batch, run_store)
                drain["reconciliation"] = reconciled
                if reconciled["pending"] or reconciled["failed"] or reconciled["errors"]:
                    if summaries:
                        summaries[-1]["error"] = (
                            f"checkpoint reconciliation incomplete: {reconciled}"
                        )
            else:
                message = f"ComfyUI queue did not drain for checkpoint {ckpt_id}"
                drain["error"] = message
                if summaries:
                    summaries[-1]["error"] = message
                print(json.dumps(drain, indent=2), flush=True)
                break
            print(json.dumps(drain, indent=2), flush=True)
    (args.matrix.parent / "LAST_RUN.json").write_text(
        json.dumps(summaries, indent=2, default=str) + "\n", encoding="utf-8"
    )
    if args.queue and args.miga:
        try:
            from comfyui_harness.hub_indexes import sync_all

            hub = sync_all()
            print(json.dumps({"hub_indexes": hub}, indent=2), flush=True)
        except Exception as exc:
            print(json.dumps({"hub_indexes_error": str(exc)}), flush=True)
    return 0 if all(not s.get("error") for s in summaries) else 1


if __name__ == "__main__":
    raise SystemExit(main())
