"""CLI entry point: python -m comfyui_harness <subcommand>"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _cmd_run(args: argparse.Namespace) -> None:
    from comfyui_harness.db import MigaDB
    from comfyui_harness.loop_controller import LoopConfig, LoopController
    from comfyui_harness.registry import HarnessRegistry

    registry = HarnessRegistry()
    registry.load()

    cfg = LoopConfig(
        ethnicity=args.ethnicity,
        act=args.act,
        checkpoint_family=args.family,
        seeds=[int(s) for s in args.seeds.split(",")],
        max_iterations=args.max_iterations,
        target_grade=args.target_grade,
        scene_tags=args.scene_tags,
    )

    db = MigaDB()
    with db:
        ctrl = LoopController(cfg, registry, db, session_name=args.session)
        result = ctrl.run()

    print(
        json.dumps(
            {
                "stopped_reason": result.stopped_reason,
                "best_score": result.best_score,
                "best_grade": result.best_grade,
                "best_run_id": result.best_run_id,
                "best_png": str(result.best_png),
                "iterations": result.iterations,
            },
            indent=2,
        )
    )


def _cmd_sweep(args: argparse.Namespace) -> None:
    from comfyui_harness.db import MigaDB
    from comfyui_harness.loop_controller import LoopConfig, LoopController
    from comfyui_harness.registry import HarnessRegistry

    registry = HarnessRegistry()
    registry.load()

    ethnicities = args.ethnicities.split(",") if args.ethnicities else list(registry._data.keys())
    acts = args.acts.split(",") if args.acts else []
    if not acts:
        first_eth = next(iter(registry._data))
        acts = list(registry._data[first_eth].keys())

    results = []
    for eth in ethnicities:
        for act in acts:
            try:
                cfg = LoopConfig(
                    ethnicity=eth,
                    act=act,
                    checkpoint_family=args.family,
                    max_iterations=args.max_iterations,
                    target_grade=args.target_grade,
                )
                db = MigaDB()
                with db:
                    ctrl = LoopController(cfg, registry, db, session_name=f"sweep_{eth}_{act}")
                    result = ctrl.run()
                results.append(
                    {
                        "ethnicity": eth,
                        "act": act,
                        "score": result.best_score,
                        "grade": result.best_grade,
                        "stopped": result.stopped_reason,
                    }
                )
                print(
                    f"  {eth}/{act}: {result.best_grade} ({result.best_score:.1f}) — {result.stopped_reason}"
                )
            except Exception as exc:
                print(f"  {eth}/{act}: ERROR — {exc}", file=sys.stderr)
                results.append({"ethnicity": eth, "act": act, "error": str(exc)})

    if args.output:
        Path(args.output).write_text(json.dumps(results, indent=2))
        print(f"\nResults written to {args.output}")


def _cmd_score(args: argparse.Namespace) -> None:
    from comfyui_harness.db import MigaDB
    from comfyui_harness.scorer import score_output

    png = Path(args.png)
    if not png.exists():
        print(f"Error: {png} not found", file=sys.stderr)
        sys.exit(1)

    db = MigaDB()
    with db:
        result = score_output(
            png, run_id=args.run_id, act=args.act, ethnicity=args.ethnicity, db=db
        )

    print(
        json.dumps(
            {
                "numeric_score": result.numeric_score,
                "letter_grade": result.letter_grade,
                "laplacian": result.laplacian,
                "dimensions": result.dimensions,
            },
            indent=2,
        )
    )


def _cmd_status(args: argparse.Namespace) -> None:
    from comfyui_harness.db import MigaDB

    db = MigaDB()
    with db:
        runs = db._c.execute(
            "SELECT status, COUNT(*) FROM generation_runs GROUP BY status"
        ).fetchall()
        scores = db._c.execute(
            "SELECT COUNT(*), AVG(numeric_score), MIN(numeric_score), MAX(numeric_score) FROM run_scores"
        ).fetchone()
        failures = db._c.execute(
            "SELECT failure_type, severity, COUNT(*) FROM checkpoint_compliance GROUP BY failure_type, severity"
        ).fetchall()

    print("=== miga.db Status ===")
    print("\nGeneration Runs:")
    for status, count in runs:
        print(f"  {status}: {count}")

    print("\nScores:")
    if scores and scores[0]:
        print(
            f"  total: {scores[0]}, avg: {scores[1]:.2f}, min: {scores[2]:.1f}, max: {scores[3]:.1f}"
        )
    else:
        print("  no scores yet")

    print("\nCompliance Failures:")
    for ftype, severity, count in failures:
        print(f"  {ftype}/{severity}: {count}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="comfyui_harness", description="ComfyUI closed-loop harness"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # run
    p_run = sub.add_parser("run", help="Single generation loop for one ethnicity/act pair")
    p_run.add_argument("ethnicity")
    p_run.add_argument("act")
    p_run.add_argument("--family", default="Pony_PMP6")
    p_run.add_argument("--seeds", default="4000,4001,4002")
    p_run.add_argument("--max-iterations", type=int, default=5)
    p_run.add_argument("--target-grade", default="A")
    p_run.add_argument("--scene-tags", default="")
    p_run.add_argument("--session", default="cli_run")
    p_run.set_defaults(func=_cmd_run)

    # sweep
    p_sweep = sub.add_parser("sweep", help="Run loop over multiple ethnicity/act combinations")
    p_sweep.add_argument("--ethnicities", default="", help="Comma-separated list; all if omitted")
    p_sweep.add_argument("--acts", default="", help="Comma-separated list; all if omitted")
    p_sweep.add_argument("--family", default="Pony_PMP6")
    p_sweep.add_argument("--max-iterations", type=int, default=3)
    p_sweep.add_argument("--target-grade", default="A")
    p_sweep.add_argument("--output", default="", help="JSON output file path")
    p_sweep.set_defaults(func=_cmd_sweep)

    # score
    p_score = sub.add_parser("score", help="Score a single PNG via Laplacian + LLaVA")
    p_score.add_argument("png")
    p_score.add_argument("--act", default="unknown")
    p_score.add_argument("--ethnicity", default="unknown")
    p_score.add_argument("--run-id", type=int, default=0)
    p_score.set_defaults(func=_cmd_score)

    # status
    p_status = sub.add_parser("status", help="Show miga.db summary statistics")
    p_status.set_defaults(func=_cmd_status)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
