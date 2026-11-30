"""List Generation Runs and compose seed-matrix batches for the Hub."""
from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from comfyui_harness.db import MIGA_DB
from comfyui_harness.generation_run import (
    GenerationRun,
    GenerationRuns,
    HttpComfyClient,
    build_graph,
)
from comfyui_harness.hub_catalog import get_stack, stack_to_locked_loras
from comfyui_harness.paths import MATRIX_SEEDS_OUT
from comfyui_harness.prompt_exercise import (
    PromptExercise,
    expand_runs,
    new_exercise_id,
    recipe_for_axis_value,
    save_exercise,
    set_status,
)
from comfyui_harness.prompt_recipe import PromptRecipe
from comfyui_harness.run_record import iter_runs
from comfyui_harness.seed_policy import grid as grid_seed
from comfyui_harness.seed_policy import screening

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slug(text: str) -> str:
    s = _SLUG_RE.sub("-", text.lower()).strip("-")
    return (s[:40] or "run")


@dataclass
class MatrixSpec:
    checkpoint: str
    recipe_parts: dict
    loras: list[dict] = field(default_factory=list)
    stack_id: str = ""
    session_name: str = ""
    seed_mode: str = "screening"  # screening | grid
    seed: int = 42042
    grid_count: int = 1
    grid_stride: int = 100
    axis_name: str = ""
    axis_values: list[str] = field(default_factory=list)
    steps: int = 10
    cfg: float = 5.5
    sampler: str = "euler_ancestral"
    scheduler: str = "normal"
    width: int = 832
    height: int = 1216
    as_exercise: bool = False
    hypothesis: str = ""
    atlas_slug: str = ""


def list_runs(
    *,
    miga_db: Path | None = None,
    session: str | None = None,
    status: str | None = None,
    exercise_id: str | None = None,
    seed: int | None = None,
    checkpoint: str | None = None,
    has_output: bool | None = None,
    q: str | None = None,
    limit: int = 80,
) -> list[dict[str, Any]]:
    """Filtered Generation Run rows for the Hub gallery."""
    db = miga_db or MIGA_DB
    out: list[dict[str, Any]] = []
    for record in iter_runs(db, newest_first=True):
        meta = record["metadata"]
        ckpt = meta.get("checkpoint") or ""
        eid = meta.get("exercise_id") or ""
        atlas_context = meta.get("atlas_context") or {}
        aurora_context = atlas_context.get("aurora") or {}
        checkpoint_context = atlas_context.get("checkpoint_taxonomy") or {}
        if session and (record["session_name"] or "") != session:
            continue
        if status and record["status"] != status:
            continue
        if exercise_id and eid != exercise_id:
            continue
        if seed is not None and int(record["seed"] or 0) != int(seed):
            continue
        if checkpoint and checkpoint.lower() not in ckpt.lower():
            continue
        if has_output is True and not record["output_path"]:
            continue
        if has_output is False and record["output_path"]:
            continue
        if q:
            blob = " ".join(
                [
                    str(record["run_name"] or ""),
                    str(record["session_name"] or ""),
                    str(record["positive_prompt"] or ""),
                    ckpt,
                    eid,
                    str(meta.get("axis_value") or ""),
                    str(meta.get("atlas_slug") or ""),
                ]
            ).lower()
            if q.lower() not in blob:
                continue
        out.append(
            {
                "id": record["id"],
                "run_name": record["run_name"],
                "session_name": record["session_name"],
                "status": record["status"],
                "seed": record["seed"],
                "output_path": record["output_path"],
                "positive_prompt": record["positive_prompt"],
                "negative_prompt": record["negative_prompt"],
                "sampler": record["sampler"],
                "steps": record["steps"],
                "cfg": record["cfg_scale"],
                "loras": record["lora_stack"],
                "checkpoint": ckpt,
                "exercise_id": eid,
                "seed_role": meta.get("seed_role"),
                "axis_name": meta.get("axis_name"),
                "axis_value": meta.get("axis_value"),
                "stack_id": meta.get("stack_id"),
                "atlas_slug": meta.get("atlas_slug"),
                "atlas_context": ({
                    "snapshot_sha256": atlas_context.get("snapshot_sha256"),
                    "captured_at_utc": atlas_context.get("captured_at_utc"),
                    "aurora": aurora_context.get("metrics"),
                    "aurora_source": aurora_context.get("source"),
                    "checkpoint_adapter_id": checkpoint_context.get("adapter_id"),
                    "checkpoint_model_exists": (checkpoint_context.get("comfyui_model_file") or {}).get("exists"),
                    "target_confidence": (atlas_context.get("checkpoint_cast") or {}).get("confidence"),
                    "warnings": meta.get("atlas_context_warnings", []),
                } if atlas_context else None),
                "prompt_parts": meta.get("prompt_parts"),
                "started_at": record["started_at"],
                "completed_at": record["completed_at"],
                "comfyui_prompt_id": record["comfyui_prompt_id"],
            }
        )
        if len(out) >= limit:
            break
    return out


def sessions_summary(miga_db: Path | None = None, limit: int = 20) -> list[dict[str, Any]]:
    db = miga_db or MIGA_DB
    if not db.is_file():
        return []
    conn = sqlite3.connect(str(db))
    try:
        rows = conn.execute(
            """SELECT session_name, COUNT(*) AS n, MAX(id) AS last_id
               FROM generation_runs
               WHERE session_name IS NOT NULL AND session_name != ''
               GROUP BY session_name
               ORDER BY last_id DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
    except sqlite3.Error:
        conn.close()
        return []
    conn.close()
    return [{"session_name": r[0], "count": r[1], "last_id": r[2]} for r in rows]


def _resolve_loras(spec: MatrixSpec) -> list[dict]:
    if spec.loras:
        return list(spec.loras)
    if spec.stack_id:
        stack = get_stack(spec.stack_id)
        if stack is None:
            raise ValueError(f"unknown stack: {spec.stack_id}")
        return stack_to_locked_loras(stack)
    return []


def _seed_list(spec: MatrixSpec) -> list[tuple[int, str]]:
    if spec.seed_mode == "grid":
        n = max(1, int(spec.grid_count))
        return [(grid_seed(spec.seed, i, spec.grid_stride).value, "grid") for i in range(n)]
    return [(screening(spec.seed).value, "screening")]


def attach_subject_context(runs: list[GenerationRun], atlas_slug: str) -> list[GenerationRun]:
    """Pin one live Atlas/Aurora/Checkpoint snapshot to every explicitly linked run."""
    slug = (atlas_slug or "").strip()
    if not slug:
        return runs

    import sys

    scripts = Path(__file__).resolve().parents[1] / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from atlas_character_bridge import build_run_context

    # One context per slug/checkpoint pair keeps a grid internally consistent.
    contexts: dict[str, dict[str, Any]] = {}
    for run in runs:
        key = run.checkpoint_path.replace("/", "\\").casefold()
        if key not in contexts:
            contexts[key] = build_run_context(slug, run.checkpoint_path)
        context = contexts[key]
        run.metadata["atlas_context"] = context
        run.metadata["atlas_slug"] = slug
        run.metadata["atlas_context_snapshot"] = context["snapshot_sha256"]

        adapter = context["checkpoint_taxonomy"].get("adapter") or {}
        parts = dict(run.metadata.get("prompt_parts") or {})
        if not parts.get("subject"):
            subject = context["prompt_lock"].get("subject", "")
            size = adapter.get("size")
            glue = adapter.get("size_glue")
            parts["subject"] = ", ".join(bit for bit in (subject, size, glue) if bit)
        if not parts.get("quality") and adapter.get("quality"):
            parts["quality"] = adapter["quality"]
        if parts.get("subject") or parts.get("quality"):
            recipe = PromptRecipe(
                quality=parts.get("quality") or "",
                subject=parts.get("subject") or "",
                act=parts.get("act") or "",
                camera=parts.get("camera") or "",
                negatives=list(parts.get("negatives") or []),
                extras=dict(parts.get("extras") or {}),
                part_order=tuple(parts.get("part_order") or ("quality", "subject", "act", "camera")),
                dedupe_chunks=bool(parts.get("dedupe_chunks")),
            )
            run.positive_prompt, run.negative_prompt = recipe.render()
            run.metadata["prompt_parts"] = recipe.parts_dict()
        if not adapter:
            run.metadata.setdefault("atlas_context_warnings", []).append(
                "Selected checkpoint has no adapter in AURORA_CHECKPOINT_BRIDGE.json; context is informational only."
            )
        if not (context["checkpoint_taxonomy"].get("comfyui_model_file") or {}).get("exists"):
            run.metadata.setdefault("atlas_context_warnings", []).append(
                "Checkpoint file was not found under the shared Models/checkpoints root; ComfyUI may resolve it from another configured model path."
            )
    return runs


def compose_matrix_runs(spec: MatrixSpec) -> tuple[list[GenerationRun], str | None]:
    """Build GenerationRuns for seed list x optional one axis. Optionally create PromptExercise."""
    if not spec.checkpoint.strip():
        raise ValueError("checkpoint required")
    loras = _resolve_loras(spec)
    parts = dict(spec.recipe_parts or {})
    axis_values = list(spec.axis_values or [])
    axis_name = (spec.axis_name or "").strip()
    if axis_name and not axis_values:
        raise ValueError("axis_values required when axis_name set")
    if not axis_name:
        axis_values = [parts.get("act") or "locked"]
        axis_name = ""

    exercise_id: str | None = None
    session = spec.session_name or f"matrix-{_slug(spec.hypothesis or 'run')}"
    if spec.as_exercise:
        if not axis_name:
            raise ValueError("as_exercise requires axis_name + axis_values")
        hyp = spec.hypothesis or f"matrix {axis_name}"
        ex = PromptExercise(
            id=new_exercise_id(hyp),
            hypothesis=hyp,
            locked_checkpoint=spec.checkpoint,
            locked_loras=loras,
            locked_recipe_parts=parts,
            axis_name=axis_name,
            axis_values=list(spec.axis_values),
            seed=int(spec.seed),
            session_name=session,
            notes=f"stack:{spec.stack_id}" if spec.stack_id else "",
            atlas_slug=spec.atlas_slug,
        )
        save_exercise(ex)
        exercise_id = ex.id
        # Multi-seed exercises: expand axis at screening seed, then replicate per seed below
        # For as_exercise with grid, we expand axis once per seed.
        base_runs = expand_runs(
            ex,
            steps=spec.steps,
            cfg=spec.cfg,
            sampler=spec.sampler,
            scheduler=spec.scheduler,
            width=spec.width,
            height=spec.height,
        )
        seeds = _seed_list(spec)
        if len(seeds) == 1 and seeds[0][1] == "screening":
            for r in base_runs:
                r.metadata["stack_id"] = spec.stack_id
            return attach_subject_context(base_runs, spec.atlas_slug), exercise_id
        runs: list[GenerationRun] = []
        for seed_val, seed_role in seeds:
            for br in base_runs:
                runs.append(
                    GenerationRun(
                        run_name=f"{br.run_name}_s{seed_val}",
                        checkpoint_path=br.checkpoint_path,
                        positive_prompt=br.positive_prompt,
                        negative_prompt=br.negative_prompt,
                        seed=seed_val,
                        steps=br.steps,
                        cfg=br.cfg,
                        sampler=br.sampler,
                        scheduler=br.scheduler,
                        width=br.width,
                        height=br.height,
                        output_prefix=f"{br.output_prefix}_s{seed_val}",
                        loras=list(br.loras),
                        session_name=session,
                        metadata={
                            **br.metadata,
                            "seed_role": seed_role,
                            "stack_id": spec.stack_id,
                        },
                    )
                )
        return attach_subject_context(runs, spec.atlas_slug), exercise_id

    # Non-exercise matrix
    seeds = _seed_list(spec)
    runs = []
    prefix_root = f"matrix/{_slug(session)}"
    for si, (seed_val, seed_role) in enumerate(seeds):
        for ai, value in enumerate(axis_values):
            if axis_name:
                recipe = recipe_for_axis_value(
                    PromptExercise(
                        id="tmp",
                        hypothesis="",
                        locked_checkpoint=spec.checkpoint,
                        locked_loras=loras,
                        locked_recipe_parts=parts,
                        axis_name=axis_name,
                        axis_values=axis_values,
                        seed=spec.seed,
                    ),
                    value,
                )
            else:
                recipe = PromptRecipe(
                    quality=parts.get("quality") or "",
                    subject=parts.get("subject") or "",
                    act=parts.get("act") or "",
                    camera=parts.get("camera") or "",
                    negatives=list(parts.get("negatives") or []),
                    extras=dict(parts.get("extras") or {}),
                )
            positive, negative = recipe.render()
            label = f"{si:02d}_{ai:02d}_{_slug(str(value))[:20]}_s{seed_val}"
            runs.append(
                GenerationRun(
                    run_name=label,
                    checkpoint_path=spec.checkpoint,
                    positive_prompt=positive,
                    negative_prompt=negative,
                    seed=seed_val,
                    steps=spec.steps,
                    cfg=spec.cfg,
                    sampler=spec.sampler,
                    scheduler=spec.scheduler,
                    width=spec.width,
                    height=spec.height,
                    output_prefix=f"{prefix_root}/{label}",
                    loras=list(loras),
                    session_name=session,
                    metadata={
                        "seed_role": seed_role,
                        "stack_id": spec.stack_id,
                        "axis_name": axis_name or None,
                        "axis_value": value if axis_name else None,
                        "axis_index": ai if axis_name else None,
                        "prompt_parts": recipe.parts_dict(),
                        "matrix_session": session,
                    },
                )
            )
    return attach_subject_context(runs, spec.atlas_slug), None


def write_workflows(runs: list[GenerationRun], out_dir: Path) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for run in runs:
        path = out_dir / f"{run.run_name}.workflow.json"
        path.write_text(json.dumps(build_graph(run), indent=2), encoding="utf-8")
        written.append(path.name)
    return written


def materialize_and_queue(
    runs: list[GenerationRun],
    *,
    out_dir: Path,
    queue: bool,
    wait: bool = False,
    exercise_id: str | None = None,
    skip_existing: bool = False,
    record_miga: bool = False,
) -> dict[str, Any]:
    """Shared dry-run / queue path for exercises and matrix composer.

    With queue=True and wait=False, all runs are submitted to Comfy in one pass
    (stack the sweep). wait=True polls each job before the next submit.
    """
    written = write_workflows(runs, out_dir)
    if not queue:
        if exercise_id:
            set_status(exercise_id, "draft")
        return {
            "workflows": written,
            "queued": [],
            "skipped": [],
            "out_dir": str(out_dir),
            "exercise_id": exercise_id,
            "run_count": len(runs),
        }
    if exercise_id:
        set_status(exercise_id, "running")
    queued: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    with GenerationRuns(HttpComfyClient(), record_miga=record_miga) as gr:
        for run in runs:
            if skip_existing:
                existing = gr.find(run.session_name, run.run_name)
                if existing is not None:
                    skipped.append(
                        {
                            "run_name": run.run_name,
                            "run_id": existing.run_id,
                            "reason": "existing",
                        }
                    )
                    continue
            handle = gr.submit(run)
            item: dict[str, Any] = {
                "run_name": run.run_name,
                "run_id": handle.run_id,
                "prompt_id": handle.prompt_id,
                "seed": run.seed,
                "output_prefix": run.output_prefix,
            }
            if wait:
                result = gr.wait(handle)
                item["ok"] = result.ok
                item["output_path"] = result.output_path
                item["error"] = result.error
            queued.append(item)
    return {
        "workflows": written,
        "queued": queued,
        "skipped": skipped,
        "out_dir": str(out_dir),
        "exercise_id": exercise_id,
        "run_count": len(runs),
        "queued_count": len(queued),
        "skipped_count": len(skipped),
    }


def spec_from_body(body: dict) -> MatrixSpec:
    parts = body.get("recipe") or {}
    if not parts:
        parts = PromptRecipe(
            quality=body.get("quality") or "",
            subject=body.get("subject") or "",
            act=body.get("act") or "",
            camera=body.get("camera") or "",
            negatives=list(body.get("negatives") or []),
        ).parts_dict()
    axis_values = body.get("axis_values") or body.get("values") or []
    return MatrixSpec(
        checkpoint=(body.get("checkpoint") or "").strip(),
        recipe_parts=parts,
        loras=list(body.get("loras") or []),
        stack_id=(body.get("stack_id") or "").strip(),
        session_name=(body.get("session_name") or "").strip(),
        seed_mode=(body.get("seed_mode") or "screening").strip(),
        seed=int(body.get("seed") or 42042),
        grid_count=int(body.get("grid_count") or 1),
        grid_stride=int(body.get("grid_stride") or 100),
        axis_name=(body.get("axis_name") or body.get("axis") or "").strip(),
        axis_values=list(axis_values),
        steps=int(body.get("steps") or 10),
        cfg=float(body.get("cfg") or 5.5),
        sampler=body.get("sampler") or "euler_ancestral",
        scheduler=body.get("scheduler") or "normal",
        width=int(body.get("width") or 832),
        height=int(body.get("height") or 1216),
        as_exercise=bool(body.get("as_exercise")),
        hypothesis=(body.get("hypothesis") or "").strip(),
        atlas_slug=(body.get("atlas_slug") or "").strip(),
    )
