#!/usr/bin/env python3
"""Create Prompt Exercises, expand runs, propose edges (CLI).

Board UI moved to matrix_seed_hub.py (port 8791). `serve` redirects there.

Usage:
  python exercise_board.py create --hypothesis "..." --axis act --values "a" "b" \\
      --checkpoint ckpt.safetensors --recipe-json recipe.json
  python exercise_board.py expand EXERCISE_ID [--dry-run] [--queue]
  python exercise_board.py propose EXERCISE_ID --from axis:act --to trait:ptosis \\
      --direction improves --n 2
  python exercise_board.py edge EDGE_ID --accept|--reject|--needs-more-n
  python matrix_seed_hub.py serve [--exercise ID] [--port 8791]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from comfyui_harness.evidence_edge import (  # noqa: E402
    accept_edge,
    needs_more_n,
    propose_edge,
    reject_edge,
)
from comfyui_harness.generation_run import GenerationRuns, HttpComfyClient, build_graph  # noqa: E402
from comfyui_harness.paths import MATRIX_SEEDS_OUT  # noqa: E402
from comfyui_harness.prompt_exercise import (  # noqa: E402
    PromptExercise,
    expand_runs,
    get_exercise,
    list_exercises,
    new_exercise_id,
    save_exercise,
    set_status,
)
from comfyui_harness.prompt_recipe import PromptRecipe  # noqa: E402
from db_paths import EXERCISES_DB  # noqa: E402

DEFAULT_PORT = 8790


def cmd_create(args: argparse.Namespace) -> int:
    if args.recipe_json:
        parts = json.loads(Path(args.recipe_json).read_text(encoding="utf-8"))
    else:
        parts = PromptRecipe(
            quality=args.quality or "",
            subject=args.subject or "",
            act=args.act or "",
            camera=args.camera or "",
            negatives=[n for n in (args.negative or []) if n],
        ).parts_dict()
    loras = []
    if args.loras_json:
        loras = json.loads(Path(args.loras_json).read_text(encoding="utf-8"))
    ex = PromptExercise(
        id=new_exercise_id(args.hypothesis),
        hypothesis=args.hypothesis,
        locked_checkpoint=args.checkpoint,
        locked_loras=loras,
        locked_recipe_parts=parts,
        axis_name=args.axis,
        axis_values=list(args.values),
        seed=args.seed,
        notes=args.notes or "",
    )
    save_exercise(ex)
    print(ex.id)
    print(f"session={ex.session_name}")
    print(f"db={EXERCISES_DB}")
    return 0


def cmd_expand(args: argparse.Namespace) -> int:
    ex = get_exercise(args.exercise_id)
    if ex is None:
        print(f"unknown exercise: {args.exercise_id}", file=sys.stderr)
        return 2
    runs = expand_runs(
        ex,
        steps=args.steps,
        cfg=args.cfg,
        sampler=args.sampler,
        scheduler=args.scheduler,
        width=args.width,
        height=args.height,
    )
    out_dir = MATRIX_SEEDS_OUT / "exercises" / ex.id
    out_dir.mkdir(parents=True, exist_ok=True)
    for run in runs:
        wf_path = out_dir / f"{run.run_name}.workflow.json"
        wf_path.write_text(json.dumps(build_graph(run), indent=2), encoding="utf-8")
        print(f"  {run.run_name} axis={run.metadata.get('axis_value')!r} -> {wf_path.name}")
    if args.dry_run or not args.queue:
        set_status(ex.id, "draft")
        print(f"Wrote {len(runs)} workflows under {out_dir} (not queued)")
        return 0
    set_status(ex.id, "running")
    with GenerationRuns(HttpComfyClient()) as gr:
        for run in runs:
            handle = gr.submit(run)
            print(f"  queued {run.run_name} -> {handle.prompt_id}")
            if args.wait:
                result = gr.wait(handle)
                print(f"    {'OK' if result.ok else 'FAIL'} {result.output_path or result.error}")
    print(f"Queued {len(runs)} runs for {ex.id}")
    return 0


def cmd_propose(args: argparse.Namespace) -> int:
    edge = propose_edge(
        exercise_id=args.exercise_id,
        from_node=args.from_node,
        to_node=args.to_node,
        direction=args.direction,
        delta=args.delta,
        n=args.n,
        sources=args.sources or ["human"],
        notes=args.notes or "",
    )
    print(edge.id, edge.status)
    return 0


def cmd_edge(args: argparse.Namespace) -> int:
    if args.accept:
        e = accept_edge(args.edge_id)
    elif args.reject:
        e = reject_edge(args.edge_id, notes=args.notes or "")
    else:
        e = needs_more_n(args.edge_id)
    print(e.id, e.status)
    return 0


def cmd_list(_args: argparse.Namespace) -> int:
    for ex in list_exercises():
        print(f"{ex.status:8} {ex.id}  {ex.hypothesis[:70]}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    """Retired: board UI lives in matrix_seed_hub.py on :8791."""
    hub = _SCRIPTS / "matrix_seed_hub.py"
    print(
        "exercise_board.py serve is retired.\n"
        f"Use: python {hub} serve"
        + (f" --exercise {args.exercise}" if args.exercise else "")
        + " [--port 8791]",
        file=sys.stderr,
    )
    # Optional hand-off so muscle memory still opens the hub.
    from matrix_seed_hub import cmd_serve as hub_serve

    class NS:
        port = 8791 if args.port == DEFAULT_PORT else args.port
        no_open = args.no_open
        pane = "exercises"
        exercise = args.exercise

    return hub_serve(NS())


def main() -> int:
    ap = argparse.ArgumentParser(description="Prompt Exercise board")
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("create")
    c.add_argument("--hypothesis", required=True)
    c.add_argument("--checkpoint", required=True)
    c.add_argument("--axis", default="act")
    c.add_argument("--values", nargs="+", required=True)
    c.add_argument("--seed", type=int, default=42042)
    c.add_argument("--recipe-json")
    c.add_argument("--loras-json")
    c.add_argument("--quality")
    c.add_argument("--subject")
    c.add_argument("--act")
    c.add_argument("--camera")
    c.add_argument("--negative", action="append", default=[])
    c.add_argument("--notes", default="")
    c.set_defaults(func=cmd_create)

    e = sub.add_parser("expand")
    e.add_argument("exercise_id")
    e.add_argument("--dry-run", action="store_true")
    e.add_argument("--queue", action="store_true")
    e.add_argument("--wait", action="store_true")
    e.add_argument("--steps", type=int, default=10)
    e.add_argument("--cfg", type=float, default=5.5)
    e.add_argument("--sampler", default="euler_ancestral")
    e.add_argument("--scheduler", default="normal")
    e.add_argument("--width", type=int, default=832)
    e.add_argument("--height", type=int, default=1216)
    e.set_defaults(func=cmd_expand)

    p = sub.add_parser("propose")
    p.add_argument("exercise_id")
    p.add_argument("--from", dest="from_node", required=True)
    p.add_argument("--to", dest="to_node", required=True)
    p.add_argument("--direction", required=True, choices=["improves", "hurts", "flat", "mixed"])
    p.add_argument("--delta", type=float)
    p.add_argument("--n", type=int, default=0)
    p.add_argument("--sources", nargs="+")
    p.add_argument("--notes", default="")
    p.set_defaults(func=cmd_propose)

    g = sub.add_parser("edge")
    g.add_argument("edge_id")
    g.add_argument("--accept", action="store_true")
    g.add_argument("--reject", action="store_true")
    g.add_argument("--needs-more-n", action="store_true")
    g.add_argument("--notes", default="")
    g.set_defaults(func=cmd_edge)

    sub.add_parser("list").set_defaults(func=cmd_list)

    s = sub.add_parser("serve")
    s.add_argument("--exercise")
    s.add_argument("--port", type=int, default=DEFAULT_PORT)
    s.add_argument("--no-open", action="store_true")
    s.set_defaults(func=cmd_serve)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
