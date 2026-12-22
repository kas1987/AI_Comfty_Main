#!/usr/bin/env python3
"""Matched pure-side 3-posture bust-gravity series (ADR-0030 test bed).

Renders all three ADR-0030 postures inside ONE strict camera view family
(``view = "side"``, pure lateral profile facing right, unobstructed anterior
contour):

- ``stand_side``     (pitch  0 deg) — upright neutral baseline
- ``lean_side``      (pitch 30 deg) — hinged forward at hips, flat straight back
- ``all_fours_side`` (pitch 90 deg) — horizontal torso, perpendicular gravity load

Uses the exact same host (``gonzaLomoKrea2_v50_fp8``), seed (``104100``),
sampler, steps, CFG, ``832x1216``, tools ``0.0``, sanitized author
``appearance_clause``, and house bust sentence for clean parity with Round 2
and ``rly_bust_angles.py``.

Boundary (ADR 0004): Renders sandbox stills and writes manifests under
``docs/rly/bust_side_series/`` only. Does not compute bust metrics in this
repo, modify author cards, or edit canon profiles / ``review_status``.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
SCRATCH = REPO_ROOT / ".scratch"
for _p in (SCRATCH, SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from rly_active_roster import ARCHIVED_UNDER_21  # noqa: E402
from rly_bust_angles import COHORT_20, PRIORITY_15  # noqa: E402
from rly_bust_baseline import (  # noqa: E402
    BASE_DIR,
    ROSTER_PATH,
    convert_workflow,
    load_json,
    output_paths,
    post_prompt,
    wait_prompt,
    write_json,
)
from rly_bust_round2 import (  # noqa: E402
    ANCHOR_SLUGS,
    check_comfy_idle,
    patch_prompt,
    sanitize_appearance_clause,
)

OUT_DIR = REPO_ROOT / "docs" / "rly" / "bust_side_series"
MEDIA_ROOT = REPO_ROOT.parent / ".121_Studio_Media" / ".01_StudioShoot" / "rly_bust_side_series"
WITHHELD = set(ARCHIVED_UNDER_21)

POSTURE_SPECS: dict[str, dict[str, Any]] = {
    "stand_side": {
        "posture": "stand",
        "pitch_deg": 0.0,
        "subject_pose": "pure right-facing side profile, relaxed neutral expression looking straight ahead, natural skin texture with visible pores, 50mm lens.",
        "action": (
            "Full pure lateral side profile facing right, standing straight and upright with neutral posture "
            "and no back arch, both arms resting straight behind her back so the entire anterior chest contour, "
            "upper slope, nipple line, lower curve, and inframammary crease are completely unobstructed against "
            "a clean flat neutral background, chest uncovered, camera strictly perpendicular to her side at chest height, "
            "head fully in frame, top of head to hip, even daylight."
        ),
    },
    "lean_side": {
        "posture": "lean",
        "pitch_deg": 30.0,
        "subject_pose": "pure right-facing side profile, relaxed expression looking down toward the floor, natural skin texture with visible pores, 50mm lens.",
        "action": (
            "Wide full lateral side profile facing right, standing and bending forward sharply at the waist so her straight "
            "torso angles diagonally forward and downward at about 40 degrees, chest facing downward toward the floor, "
            "hips pushed back, both arms extended straight downward below her shoulders reaching toward her knees well "
            "behind or clear of the hanging chest profile, entire anterior chest contour, upper slope, nipple, lower curve, "
            "and inframammary crease hanging freely and completely unobstructed against a clean flat neutral background, "
            "chest uncovered, head to knees in frame, even daylight."
        ),
    },
    "all_fours_side": {
        "posture": "all-fours",
        "pitch_deg": 90.0,
        "subject_pose": "pure right-facing side profile, relaxed expression looking forward toward her hands, natural skin texture with visible pores, 50mm lens.",
        "action": (
            "Wide pure lateral side profile facing right, on her hands and knees on the bed in a deep chest-to-bed stretch, "
            "torso horizontal parallel to the mattress, both arms stretched far forward in front of her head resting flat "
            "on the mattress so her shoulders and armpits open forward and there is NO arm anywhere beside or covering her "
            "breasts, breasts hanging straight down vertically in mid-air completely unobstructed in crisp side silhouette "
            "showing upper slope, nipple, lower curve, and crease against a clean flat neutral background, chest uncovered, "
            "camera strictly perpendicular to her side, head to thighs in frame, even daylight."
        ),
    },
}


def build_plan(cohort: str = "priority19") -> dict[str, Any]:
    recipe = load_json(BASE_DIR / "recipe.json")
    roster = {c["slug"]: c for c in load_json(ROSTER_PATH)["characters"]}
    slugs = (
        sorted(s for s in roster if s not in WITHHELD)
        if cohort == "all78"
        else [s for s in COHORT_20 if s not in WITHHELD and s in roster]
    )
    items: list[dict[str, Any]] = []
    for posture_id, spec in POSTURE_SPECS.items():
        for slug in slugs:
            char = roster[slug]
            clean_app = sanitize_appearance_clause(char.get("appearance_clause"), char["trigger"])
            items.append(
                {
                    "slug": slug,
                    "name": char["name"],
                    "trigger": char["trigger"],
                    "posture_id": posture_id,
                    "posture": spec["posture"],
                    "view": "side",
                    "pitch_deg": spec["pitch_deg"],
                    "is_priority_15": slug in PRIORITY_15,
                    "is_anchor": slug in ANCHOR_SLUGS,
                    "appearance_clause_used": clean_app,
                    "subject_pose": spec["subject_pose"],
                    "action": spec["action"],
                    "style": recipe["style"],
                    "seed": recipe["seed"],
                }
            )
    plan = {
        "schema": "rly.bust_side_series.plan.v1",
        "cohort": cohort,
        "view": "side",
        "slug_count": len(slugs),
        "postures": list(POSTURE_SPECS.keys()),
        "total_stills": len(items),
        "host": recipe["host"],
        "seed": recipe["seed"],
        "items": items,
    }
    write_json(OUT_DIR / "plan.json", plan)
    return plan


def run_posture(
    posture_id: str,
    *,
    cohort: str = "priority19",
    only_slug: str | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    guard = check_comfy_idle()
    recipe = load_json(BASE_DIR / "recipe.json")
    plan = build_plan(cohort=cohort)
    items = [x for x in plan["items"] if x["posture_id"] == posture_id]
    if only_slug:
        items = [x for x in items if x["slug"] == only_slug]
    if limit is not None:
        items = items[:limit]

    out_path = OUT_DIR / f"{posture_id}.json"
    existing_rows: dict[str, dict[str, Any]] = {}
    if out_path.is_file():
        for row in load_json(out_path).get("stills") or []:
            existing_rows[row["slug"]] = row

    base_prompt = convert_workflow()
    for i, item in enumerate(items, 1):
        slug = item["slug"]
        out_dir = MEDIA_ROOT / posture_id
        matches = sorted(out_dir.glob(f"{slug}_*.png")) if out_dir.is_dir() else []
        if matches and matches[-1].is_file():
            existing_rows[slug] = {
                **item,
                "still_path": str(matches[-1]),
                "reused": True,
                "review_status": "unreviewed",
            }
            print(f"[{i}/{len(items)}] reuse {posture_id}/{slug} -> {matches[-1]}", flush=True)
            continue

        subject = f"A candid natural-light photograph of {item['appearance_clause_used']}, {item['subject_pose']}"
        action = f"{item['action']} {item['style']}"
        prompt = patch_prompt(
            json.loads(json.dumps(base_prompt)),
            name=item["name"],
            subject=subject,
            action=action,
            filename_prefix=f"rly_bust_side_series/{posture_id}/{slug}",
            recipe=recipe,
        )
        t0 = time.time()
        queued = post_prompt(prompt)
        if queued.get("error") or queued.get("node_errors"):
            raise RuntimeError(json.dumps(queued)[:2000])
        entry = wait_prompt(queued["prompt_id"])
        paths = output_paths(entry)
        dt = round(time.time() - t0, 1)
        existing_rows[slug] = {
            **item,
            "prompt_id": queued["prompt_id"],
            "still_path": str(paths[0]) if paths else None,
            "elapsed_s": dt,
            "reused": False,
            "review_status": "unreviewed",
        }
        print(f"[{i}/{len(items)}] rendered {posture_id}/{slug} ({dt}s) -> {existing_rows[slug]['still_path']}", flush=True)
        write_json(
            out_path,
            {
                "schema": "rly.bust_side_series.run.v1",
                "posture_id": posture_id,
                "view": "side",
                "cohort": cohort,
                "guard": guard,
                "count": len(existing_rows),
                "stills": [existing_rows[k] for k in sorted(existing_rows)],
            },
        )

    payload = {
        "schema": "rly.bust_side_series.run.v1",
        "posture_id": posture_id,
        "view": "side",
        "cohort": cohort,
        "guard": guard,
        "count": len(existing_rows),
        "stills": [existing_rows[k] for k in sorted(existing_rows)],
    }
    write_json(out_path, payload)
    return payload


def show_status(cohort: str = "priority19") -> None:
    plan = build_plan(cohort=cohort)
    for pid in POSTURE_SPECS:
        p = OUT_DIR / f"{pid}.json"
        done = len(load_json(p).get("stills") or []) if p.is_file() else 0
        print(f"{pid:16}: {done}/{plan['slug_count']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("plan", "render", "status"))
    parser.add_argument("--posture", choices=("stand_side", "lean_side", "all_fours_side", "all"), default="all")
    parser.add_argument("--cohort", choices=("priority19", "all78"), default="priority19")
    parser.add_argument("--slug", default=None)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args(argv)
    if args.command == "plan":
        p = build_plan(cohort=args.cohort)
        print(f"plan written: cohort={p['cohort']} slugs={p['slug_count']} total={p['total_stills']}")
        return 0
    if args.command == "status":
        show_status(cohort=args.cohort)
        return 0
    postures = list(POSTURE_SPECS.keys()) if args.posture == "all" else [args.posture]
    for pid in postures:
        res = run_posture(pid, cohort=args.cohort, only_slug=args.slug, limit=args.limit)
        print(f"done {pid}: {res['count']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
