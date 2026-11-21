#!/usr/bin/env python3
from __future__ import annotations

import json
import sqlite3
import sys
import urllib.request
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_PIPELINE))
from comfyui_harness.db import MIGA_DB


def main() -> int:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8188/queue", timeout=5) as r:
            q = json.loads(r.read().decode())
        print("running", len(q.get("queue_running") or []))
        print("pending", len(q.get("queue_pending") or []))
    except Exception as e:
        print("comfy queue error", e)

    conn = sqlite3.connect(str(MIGA_DB))
    rows = conn.execute(
        """
        SELECT id, run_name, session_name, status,
               json_extract(metadata, '$.ckpt_id') AS ckpt
        FROM generation_runs
        WHERE json_extract(metadata, '$.matrix_id') = 'eth_bare_skinlock_top5'
        ORDER BY id
        """
    ).fetchall()
    print("miga top5 rows", len(rows))
    by = {}
    for r in rows:
        by.setdefault(r[4] or "?", []).append((r[0], r[3]))
    for k, v in by.items():
        print(k, len(v), "statuses", {s for _, s in v})

    all_keys = [
        "east_euro_blonde",
        "east_euro_brunette",
        "nordic_blonde",
        "mediterranean_brunette",
        "latina_curvy",
        "latina_athletic",
        "brazilian_bronze",
        "american_tan",
        "american_black",
        "jamaican",
        "japanese",
        "korean",
        "indian_medium",
        "middle_eastern",
        "southeast_asian",
    ]
    for ckpt in ("pony_ultra", "pony_v23", "realism_bsy_il"):
        have = {
            r[0]
            for r in conn.execute(
                """
                SELECT json_extract(metadata, '$.char_key')
                FROM generation_runs
                WHERE json_extract(metadata, '$.matrix_id') = 'eth_bare_skinlock_top5'
                  AND json_extract(metadata, '$.ckpt_id') = ?
                  AND status IN ('completed', 'running', 'pending')
                """,
                (ckpt,),
            )
        }
        miss = [k for k in all_keys if k not in have]
        print(f"missing {ckpt}:", miss)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
