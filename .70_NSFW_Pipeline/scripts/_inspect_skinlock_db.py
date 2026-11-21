#!/usr/bin/env python3
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.db import MIGA_DB


def main() -> int:
    print("MIGA_DB", MIGA_DB, MIGA_DB.is_file())
    conn = sqlite3.connect(str(MIGA_DB))
    conn.row_factory = sqlite3.Row

    print("\n=== tables ===")
    for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ):
        print(r[0])

    print("\n=== generation_runs columns ===")
    for r in conn.execute("PRAGMA table_info(generation_runs)"):
        print(r["name"], r["type"])

    print("\n=== run_scores columns ===")
    for r in conn.execute("PRAGMA table_info(run_scores)"):
        print(r["name"], r["type"])

    n = conn.execute(
        "SELECT COUNT(*) FROM generation_runs WHERE id BETWEEN 145 AND 159"
    ).fetchone()[0]
    print("\nruns 145-159:", n)
    ns = conn.execute(
        "SELECT COUNT(*) FROM run_scores WHERE run_id BETWEEN 145 AND 159"
    ).fetchone()[0]
    print("scores 145-159:", ns)

    row = conn.execute("SELECT * FROM generation_runs WHERE id=153").fetchone()
    d = dict(row)
    meta = json.loads(d.pop("metadata") or "{}")
    print("\n=== run 153 core ===")
    for k in (
        "id",
        "run_name",
        "session_name",
        "status",
        "seed",
        "steps",
        "cfg_scale",
        "sampler",
        "output_path",
        "checkpoint_path",
    ):
        if k in d:
            print(f"  {k}: {d[k]}")
    # some schemas use different names
    for k, v in d.items():
        if k in ("positive_prompt", "negative_prompt"):
            print(f"  {k}: {v[:120]}..." if v and len(v) > 120 else f"  {k}: {v}")
        elif k not in (
            "id",
            "run_name",
            "session_name",
            "status",
            "seed",
            "steps",
            "cfg_scale",
            "sampler",
            "output_path",
            "checkpoint_path",
            "positive_prompt",
            "negative_prompt",
        ):
            print(f"  {k}: {v}")

    print("\n=== run 153 metadata keys ===")
    print(sorted(meta.keys()))
    print("matrix_id", meta.get("matrix_id"))
    print("phase_id", meta.get("phase_id"))
    print("char_key", meta.get("char_key"))
    print("stack_id", meta.get("stack_id"))
    print("seed_role", meta.get("seed_role"))
    parts = meta.get("prompt_parts") or {}
    print("prompt_parts keys", sorted(parts.keys()) if isinstance(parts, dict) else type(parts))
    if isinstance(parts, dict):
        for pk, pv in parts.items():
            s = json.dumps(pv) if not isinstance(pv, str) else pv
            print(f"  parts.{pk}: {s[:100]}")

    score = conn.execute("SELECT * FROM run_scores WHERE run_id=153").fetchone()
    print("\n=== score 153 ===")
    print(dict(score) if score else None)

    # session coverage
    print("\n=== sessions with matrix_id eth_bare_* ===")
    rows = conn.execute(
        """
        SELECT id, run_name, session_name, json_extract(metadata, '$.matrix_id') AS mid,
               json_extract(metadata, '$.char_key') AS ck
        FROM generation_runs
        WHERE json_extract(metadata, '$.matrix_id') LIKE 'eth_bare%'
        ORDER BY id
        """
    ).fetchall()
    print("count", len(rows))
    for r in rows[:5]:
        print(dict(r))
    print("...")
    for r in rows[-3:]:
        print(dict(r))

    # exercises?
    ex = _PIPELINE / "db" / "exercises.db"
    print("\nexercises.db", ex.is_file())
    if ex.is_file():
        ec = sqlite3.connect(str(ex))
        for r in ec.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ):
            print(" ", r[0])
        try:
            hits = ec.execute(
                "SELECT id, name FROM exercises WHERE id LIKE '%skinlock%' OR name LIKE '%skinlock%' OR id LIKE '%eth_bare%'"
            ).fetchall()
            print(" eth exercises", hits)
        except Exception as e:
            print(" exercises query", e)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
