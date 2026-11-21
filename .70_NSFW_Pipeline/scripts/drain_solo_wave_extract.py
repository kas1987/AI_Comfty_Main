#!/usr/bin/env python3
"""Lane-eval fitness scan of 30_wave_solo_char. Not a character LoRA dataset.

```text
python scripts/drain_solo_wave_extract.py --slug kira_queen --batch 24 --fitness
```

Character LoRAs skip this script. Pick keepers into 55_User_Reviewed and export:

```text
python scripts/export_char_lora_dataset.py --slug kira_queen
```

Uses the sandbox eval DB (never hub / export-tags). Cool-down between batches.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
_HUB = _PIPELINE.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.gallery_observations import (
    list_gallery_images,
    observed_basenames,
)
from comfyui_harness.gallery_organize import STAGE_WAVE_SOLO, stage_status

EVAL_DB = Path(r"D:\.101_Persona_Metadata_Atlas") / ".80_DBs" / "persona_gallery_observations_lane_eval.db"
MIN_REST_S = 30
MAX_REST_S = 120
TARGET_TEMP_C = 62


def gpu_temp() -> int | None:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=10,
        ).strip()
        return int(out.splitlines()[0].strip())
    except Exception:
        return None


def cooldown(batch_i: int) -> None:
    t0 = time.time()
    while True:
        temp = gpu_temp()
        elapsed = time.time() - t0
        temp_s = f"{temp}C" if temp is not None else "?"
        print(f"  cool-down batch={batch_i} elapsed={elapsed:.0f}s temp={temp_s}", flush=True)
        if elapsed >= MIN_REST_S:
            if temp is None or temp <= TARGET_TEMP_C or elapsed >= MAX_REST_S:
                break
        time.sleep(8)


def unseen_count(slug: str, db: Path) -> int:
    return len(
        list_gallery_images(
            slug,
            lane="solo_char",
            skip_observed_db=db,
        )
    )


def latest_run_id(slug: str, db: Path) -> str | None:
    import sqlite3

    con = sqlite3.connect(str(db))
    row = con.execute(
        """
        SELECT run_id FROM observation_run
        WHERE slug=? AND lane='solo_char'
        ORDER BY created_at DESC LIMIT 1
        """,
        (slug,),
    ).fetchone()
    con.close()
    return str(row[0]) if row else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--slug", default="kira_queen")
    ap.add_argument("--batch", type=int, default=24)
    ap.add_argument("--db", type=Path, default=EVAL_DB)
    ap.add_argument("--model", default="vlm-nsfw")
    ap.add_argument("--max-batches", type=int, default=0, help="0 = until drained")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "--fitness",
        action="store_true",
        help="Archived W1–W6 fitness scan. Character LoRAs do not use this.",
    )
    args = ap.parse_args()
    if not args.fitness:
        print(
            "Refusing W1–W6 drain. Waves are archived. "
            "Character LoRAs export keepers from 55_User_Reviewed via "
            "export_char_lora_dataset.py. "
            "Pass --fitness only to rerun the archived scan.",
            file=sys.stderr,
        )
        return 2

    batch_i = 0
    summary: list[dict] = []
    while True:
        st = stage_status(args.slug)
        left = unseen_count(args.slug, args.db)
        print(
            f"\n=== solo wave drain batch={batch_i + 1} "
            f"unseen={left} stage30={st['stages'].get(STAGE_WAVE_SOLO, 0)} "
            f"31={st['stages'].get('31_wave_multi_act', 0)} "
            f"32={st['stages'].get('32_second_pass', 0)} "
            f"55={st['stages'].get('55_User_Reviewed', 0)} ===",
            flush=True,
        )
        if left <= 0:
            print("Solo wave drain complete (no unseen in 30).", flush=True)
            break
        if args.max_batches and batch_i >= args.max_batches:
            print(f"Stopped at max-batches={args.max_batches}", flush=True)
            break

        batch_i += 1
        extract_cmd = [
            sys.executable,
            str(_PIPELINE / "scripts" / "atlas_gallery_extract.py"),
            "--db",
            str(args.db),
            "extract",
            "--slug",
            args.slug,
            "--lane",
            "solo_char",
            "--limit",
            str(args.batch),
            "--diversify",
            "--skip-observed",
            "--model",
            args.model,
            "--family",
            "pony",
        ]
        print("+", " ".join(extract_cmd[-12:]), flush=True)
        if args.dry_run:
            print("dry-run: would extract", min(args.batch, left), flush=True)
            break
        subprocess.check_call(extract_cmd, cwd=str(_PIPELINE))

        run_id = latest_run_id(args.slug, args.db)
        route_cmd = [
            sys.executable,
            str(_PIPELINE / "scripts" / "atlas_gallery_organize.py"),
            "route-flags",
            "--slug",
            args.slug,
            "--lane",
            "solo_char",
            "--db",
            str(args.db),
            "--apply",
        ]
        if run_id:
            route_cmd.extend(["--run-id", run_id])
        print("+", " ".join(route_cmd[2:]), flush=True)
        subprocess.check_call(route_cmd, cwd=str(_PIPELINE))

        st2 = stage_status(args.slug)
        entry = {
            "batch": batch_i,
            "run_id": run_id,
            "unseen_after": unseen_count(args.slug, args.db),
            "stages": {
                k: st2["stages"].get(k, 0)
                for k in (
                    STAGE_WAVE_SOLO,
                    "31_wave_multi_act",
                    "32_second_pass",
                    "55_User_Reviewed",
                )
            },
        }
        summary.append(entry)
        print(json.dumps(entry), flush=True)
        cooldown(batch_i)

    out = (
        _HUB
        / "Models"
        / "vision_language"
        / "runs"
        / f"drain_solo_wave_{args.slug}_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "slug": args.slug,
                "db": str(args.db),
                "batches": summary,
                "seen_basenames": len(
                    observed_basenames(args.slug, db_path=args.db, lane="solo_char")
                ),
                "final_stages": stage_status(args.slug)["stages"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Wrote {out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
