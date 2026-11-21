"""Seed Library CLI — catalog seeds by purpose category and usage.

Examples:
  python scripts/seed_library.py init
  python scripts/seed_library.py sync
  python scripts/seed_library.py add 918273 --note "bare prior haphazard"
  python scripts/seed_library.py tag 918273 base checkpoint_prior --matrix checkpoint_bare_prior
  python scripts/seed_library.py list --category base
  python scripts/seed_library.py show 918273
  python scripts/seed_library.py stats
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

from comfyui_harness.seed_library import (  # noqa: E402
    CATEGORY_IDS,
    SEED_LIBRARY_DB,
    connect,
    init_db,
    list_seeds,
    show_seed,
    stats as library_stats,
    sync_from_miga,
    tag_seed,
    untag_seed,
    upsert_seed,
)


def cmd_init(args: argparse.Namespace) -> int:
    path = init_db(args_path(args))
    print(f"initialized {path}")
    return 0


def args_path(args: argparse.Namespace) -> Path:
    return Path(args.db) if getattr(args, "db", None) else SEED_LIBRARY_DB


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


def cmd_add(args: argparse.Namespace) -> int:
    db = args_path(args)
    init_db(db)
    conn = connect(db)
    try:
        upsert_seed(conn, int(args.seed), note=args.note or None, preferred_role=args.role or None)
        conn.commit()
    finally:
        conn.close()
    print(f"upserted seed {args.seed}")
    return 0


def cmd_tag(args: argparse.Namespace) -> int:
    db = args_path(args)
    init_db(db)
    bad = [c for c in args.categories if c not in CATEGORY_IDS]
    if bad:
        print(f"Unknown categories: {bad}. Allowed: {sorted(CATEGORY_IDS)}", file=sys.stderr)
        return 2
    conn = connect(db)
    try:
        for cat in args.categories:
            tag_seed(
                conn,
                int(args.seed),
                cat,
                source="curated",
                matrix_id=args.matrix or "",
                note=args.note or "",
            )
        conn.commit()
    finally:
        conn.close()
    print(f"tagged {args.seed} → {', '.join(args.categories)}")
    return 0


def cmd_untag(args: argparse.Namespace) -> int:
    db = args_path(args)
    init_db(db)
    conn = connect(db)
    try:
        n = untag_seed(conn, int(args.seed), args.category, matrix_id=args.matrix or "")
        conn.commit()
    finally:
        conn.close()
    print(f"removed {n} tag(s)")
    return 0 if n else 1


def cmd_list(args: argparse.Namespace) -> int:
    db = args_path(args)
    init_db(db)
    conn = connect(db)
    try:
        rows = list_seeds(conn, category_id=args.category, min_runs=args.min_runs)
    finally:
        conn.close()
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    print(f"{'seed':>12}  {'runs':>5}  categories  last_matrix")
    for r in rows:
        cats = ",".join(r.get("categories") or []) or "-"
        print(
            f"{r['value']:>12}  {r['run_count']:>5}  {cats:<28}  {r.get('last_matrix_id') or '-'}"
        )
    print(f"{len(rows)} seeds")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    db = args_path(args)
    init_db(db)
    conn = connect(db)
    try:
        info = show_seed(conn, int(args.seed))
    finally:
        conn.close()
    if not info:
        print(f"seed {args.seed} not in library", file=sys.stderr)
        return 1
    print(json.dumps(info, indent=2))
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    db = args_path(args)
    init_db(db)
    conn = connect(db)
    try:
        info = library_stats(conn)
    finally:
        conn.close()
    print(json.dumps({"db": str(db), **info}, indent=2))
    return 0


def cmd_categories(_args: argparse.Namespace) -> int:
    from comfyui_harness.seed_library import CATEGORIES

    for cid, label, desc in CATEGORIES:
        print(f"{cid:18} {label:18} {desc}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", help=f"Override DB path (default {SEED_LIBRARY_DB})")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="Create schema + seed categories")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("sync", help="Ingest uses from miga.db")
    p.add_argument("--miga", help="Override miga.db path")
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser("add", help="Upsert a seed row")
    p.add_argument("seed", type=int)
    p.add_argument("--note", default="")
    p.add_argument("--role", default="", help="preferred Seed Role hint (not mastery)")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("tag", help="Curated purpose tags")
    p.add_argument("seed", type=int)
    p.add_argument("categories", nargs="+")
    p.add_argument("--matrix", default="", help="Optional matrix_id provenance")
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_tag)

    p = sub.add_parser("untag", help="Remove a tag")
    p.add_argument("seed", type=int)
    p.add_argument("category")
    p.add_argument("--matrix", default="")
    p.set_defaults(func=cmd_untag)

    p = sub.add_parser("list", help="List seeds")
    p.add_argument("--category", choices=sorted(CATEGORY_IDS))
    p.add_argument("--min-runs", type=int, default=0)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", help="Show one seed")
    p.add_argument("seed", type=int)
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("stats", help="Library totals")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("categories", help="Print allowlist")
    p.set_defaults(func=cmd_categories)

    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
