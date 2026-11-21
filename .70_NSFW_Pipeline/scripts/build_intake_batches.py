#!/usr/bin/env python3
"""Partition all Atlas CHARACTER_PROFILE slugs into intake batches of N (default 100).

Order: FreeOnes-ranked (ascending rank) first, then remaining slugs A–Z.
Regional / sparse profiles land later and usually have fewer agreeing sources —
consensus still requires 2+ intakes to overturn PROFILE.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas")
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comfyui_harness.atlas_profile_paths import canonical_profile_files, profile_metadata_path, metadata_root, profiles_root
OUT_DIR = ATLAS / "_intake_cohorts" / "batches"


def fo_rank(atlas: Path, slug: str) -> int | None:
    master = metadata_root(slug, atlas) / "derived" / f"{slug}_MASTER.json"
    if not master.is_file():
        return None
    try:
        fo = (json.loads(master.read_text(encoding="utf-8")).get("freeones") or {})
    except json.JSONDecodeError:
        return None
    raw = fo.get("rank")
    if raw is None:
        return None
    s = str(raw).replace(",", "").strip()
    return int(s) if re.fullmatch(r"\d+", s) else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--atlas", type=Path, default=ATLAS)
    ap.add_argument("--size", type=int, default=100)
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = ap.parse_args()

    ranked: list[tuple[int, str]] = []
    rest: list[str] = []
    for profile_path in canonical_profile_files(args.atlas):
        slug = profile_path.parent.parent.parent.name
        r = fo_rank(args.atlas, slug)
        if r is not None:
            ranked.append((r, slug))
        else:
            rest.append(slug)
    ranked.sort(key=lambda t: (t[0], t[1]))
    ordered = [s for _, s in ranked] + rest

    args.out_dir.mkdir(parents=True, exist_ok=True)
    # clear old batch_*.json
    for old in args.out_dir.glob("batch_*.json"):
        old.unlink()

    batches = []
    for i in range(0, len(ordered), args.size):
        chunk = ordered[i : i + args.size]
        batch_id = f"batch_{i // args.size + 1:03d}"
        n_fo = sum(1 for s in chunk if fo_rank(args.atlas, s) is not None)
        payload = {
            "cohort_id": batch_id,
            "title": f"Atlas intake batch {batch_id} ({len(chunk)} slugs)",
            "method": (
                "All CHARACTER_PROFILE slugs, ordered FO-rank ascending then A–Z. "
                "Sparse/regional profiles often lack FO/IAFD — expect fewer 2+ agreements."
            ),
            "built_at": datetime.now(timezone.utc).isoformat(),
            "count": len(chunk),
            "n_with_freeones_rank": n_fo,
            "n_without_freeones_rank": len(chunk) - n_fo,
            "members": [
                {
                    "slug": s,
                    "freeones_rank": fo_rank(args.atlas, s),
                    "density": "rich" if fo_rank(args.atlas, s) is not None else "sparse",
                }
                for s in chunk
            ],
            "fixture_slugs": [],
            "fixtures": [],
        }
        path = args.out_dir / f"{batch_id}.json"
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        batches.append(
            {
                "batch_id": batch_id,
                "path": str(path),
                "count": len(chunk),
                "n_rich": n_fo,
                "n_sparse": len(chunk) - n_fo,
                "status": "pending",
            }
        )

    index = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "batch_size": args.size,
        "n_profiles": len(ordered),
        "n_batches": len(batches),
        "n_with_freeones_rank": len(ranked),
        "n_sparse": len(rest),
        "order": "freeones_rank_asc then alpha",
        "policy": {
            "overturn": "2+ agreeing sources required",
            "null_fill": "2+ agreeing sources required",
            "sparse_note": (
                "Regional / social_first / no-FO profiles often yield 0–1 live sources; "
                "they will mostly skip consensus apply until more links exist."
            ),
        },
        "batches": batches,
        "run": (
            "python scripts/run_intake_batch.py --batch batch_001   # probe+apply one batch\n"
            "python scripts/run_intake_batch.py --batch batch_002 --probe-only\n"
            "python scripts/run_intake_batch.py --next   # first pending batch"
        ),
    }
    (args.out_dir / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    md = [
        "# Atlas intake batches (100 at a time)",
        "",
        f"Profiles: **{len(ordered)}** · Batches: **{len(batches)}** · "
        f"FO-ranked (richer): **{len(ranked)}** · No FO rank (sparser): **{len(rest)}**",
        "",
        "Order: FreeOnes rank → then alphabetical (many regional/social land in later batches).",
        "",
        "**Policy:** overturn / null-fill only when **2+** sources agree. "
        "Sparse profiles are expected to change little until IAFD/FO/Babe links exist.",
        "",
        "| batch | n | rich (FO rank) | sparse |",
        "|---|---|---|---|",
    ]
    for b in batches:
        md.append(
            f"| `{b['batch_id']}` | {b['count']} | {b['n_rich']} | {b['n_sparse']} |"
        )
    md += [
        "",
        "## Run",
        "",
        "```text",
        "cd D:\\.000_AI\\.70_NSFW_Pipeline",
        "python scripts/build_intake_batches.py",
        "python scripts/run_intake_batch.py --next",
        "```",
        "",
    ]
    (args.out_dir / "README.md").write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {len(batches)} batches under {args.out_dir}")
    print(f"rich={len(ranked)} sparse={len(rest)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
