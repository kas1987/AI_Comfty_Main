"""Run Index CLI — miga_run_id join layer (grades link out; Seed Library stays clean).

Examples:
  python scripts/run_index.py init
  python scripts/run_index.py sync
  python scripts/run_index.py show 1234
  python scripts/run_index.py list --seed 918273
  python scripts/run_index.py list --matrix checkpoint_bare_prior
  python scripts/run_index.py link-grade 1234 grades_md manual_analysis/matrices/checkpoint_bare_prior/GRADES.md
  python scripts/run_index.py missing --checkpoint "Pony\\cyberrealisticPony_v170.safetensors" --seeds 918273 55
  python scripts/run_index.py stats
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
for p in (_PIPELINE, _SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from comfyui_harness.run_index import (  # noqa: E402
    GRADE_SOURCES,
    RUN_INDEX_DB,
    connect,
    init_db,
    link_grade,
    list_runs,
    seeds_not_run_on_checkpoint,
    show_run,
    stats as index_stats,
    sync_from_miga,
)


def args_path(args: argparse.Namespace) -> Path:
    return Path(args.db) if getattr(args, "db", None) else RUN_INDEX_DB


def cmd_init(args: argparse.Namespace) -> int:
    path = init_db(args_path(args))
    print(f"initialized {path}")
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    db = args_path(args)
    init_db(db)
    conn = connect(db)
    try:
        result = sync_from_miga(conn, miga_path=Path(args.miga) if args.miga else None)
    finally:
        conn.close()
    print(json.dumps({"db": str(db), **result}, indent=2))
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    db = args_path(args)
    init_db(db)
    conn = connect(db)
    try:
        info = show_run(conn, int(args.miga_run_id))
    finally:
        conn.close()
    if not info:
        print(f"miga_run_id {args.miga_run_id} not in index", file=sys.stderr)
        return 1
    print(json.dumps(info, indent=2))
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    db = args_path(args)
    init_db(db)
    has_grade = None
    if args.graded:
        has_grade = True
    elif args.ungraded:
        has_grade = False
    conn = connect(db)
    try:
        rows = list_runs(
            conn,
            seed=args.seed,
            checkpoint=args.checkpoint,
            matrix_id=args.matrix,
            has_grade=has_grade,
            limit=args.limit,
        )
    finally:
        conn.close()
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    print(f"{'miga_id':>8}  {'seed':>10}  {'grades':>6}  matrix  checkpoint")
    for r in rows:
        ck = (r.get("checkpoint") or "-")[:40]
        mid = (r.get("matrix_id") or "-")[:28]
        print(
            f"{r['miga_run_id']:>8}  {r['seed']:>10}  {r['grade_count']:>6}  {mid:<28}  {ck}"
        )
    print(f"{len(rows)} rows")
    return 0


def cmd_link_grade(args: argparse.Namespace) -> int:
    if args.source not in GRADE_SOURCES:
        print(f"Unknown source; allowed {sorted(GRADE_SOURCES)}", file=sys.stderr)
        return 2
    db = args_path(args)
    init_db(db)
    conn = connect(db)
    try:
        link_grade(
            conn,
            miga_run_id=int(args.miga_run_id),
            source=args.source,
            ref=args.ref,
            letter_grade=args.letter or None,
            numeric_score=args.score,
            note=args.note or "",
        )
        conn.commit()
    except KeyError as e:
        print(str(e), file=sys.stderr)
        return 1
    finally:
        conn.close()
    print(f"linked miga_run_id={args.miga_run_id} {args.source}:{args.ref}")
    return 0


def cmd_missing(args: argparse.Namespace) -> int:
    db = args_path(args)
    init_db(db)
    conn = connect(db)
    try:
        missing = seeds_not_run_on_checkpoint(conn, list(args.seeds), args.checkpoint)
    finally:
        conn.close()
    if args.json:
        print(json.dumps({"checkpoint": args.checkpoint, "missing": missing}, indent=2))
    else:
        print(f"missing on {args.checkpoint}: {missing or '(none)'}")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    db = args_path(args)
    init_db(db)
    conn = connect(db)
    try:
        info = index_stats(conn)
    finally:
        conn.close()
    print(json.dumps({"db": str(db), **info}, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", help=f"Override DB path (default {RUN_INDEX_DB})")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("sync", help="Upsert runs from miga; link run_scores")
    p.add_argument("--miga")
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser("show")
    p.add_argument("miga_run_id", type=int)
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("list")
    p.add_argument("--seed", type=int)
    p.add_argument("--checkpoint")
    p.add_argument("--matrix")
    p.add_argument("--graded", action="store_true")
    p.add_argument("--ungraded", action="store_true")
    p.add_argument("--limit", type=int, default=40)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("link-grade", help="Curated grade pointer")
    p.add_argument("miga_run_id", type=int)
    p.add_argument("source", choices=sorted(GRADE_SOURCES))
    p.add_argument("ref", help="Score id, GRADES.md path, pack id, …")
    p.add_argument("--letter")
    p.add_argument("--score", type=float)
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_link_grade)

    p = sub.add_parser("missing", help="Seeds not yet run on a checkpoint")
    p.add_argument("--checkpoint", required=True)
    p.add_argument("--seeds", nargs="+", type=int, required=True)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_missing)

    p = sub.add_parser("stats")
    p.set_defaults(func=cmd_stats)

    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
