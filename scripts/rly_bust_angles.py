#!/usr/bin/env python3
"""Correlated multi-angle bust & gravity runner (All Fours + Standing 3/4).

Complements Round 1 (``lean:front`` trigger-only) and Round 2 (``lean:front``
identity recovery + ``lean:side`` anchor sweep) with two additional correlated
views on the EXACT same host (Lomo v50 FP8), seed (``104100``), sampler, steps,
CFG, sanitized author ``appearance_clause``, and house bust sentence:

- ``all_fours_side3q``: horizontal torso (~0 deg; gravity 90 deg perpendicular
  to chest wall) in a side three-quarter view — gravity & IMF authority pose.
- ``standing_3q``: relaxed upright neutral 3/4 view (~45 deg turn) — unloaded
  gravity baseline & true ribcage/waist/hip proportion read.

Together with ``lean:front`` (~45 deg forward), each character forms a 3-point
gravity compliance series (upright -> lean forward -> all fours) plus a clean
volume-vs-frame proportion check.

Boundary (ADR 0004): Renders sandbox stills and writes manifests under
``docs/rly/bust_angles/`` only. Does not compute bust metrics, modify author
cards, or edit canon profiles / ``review_status``.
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

ANGLES_DIR = REPO_ROOT / "docs" / "rly" / "bust_angles"
MEDIA_ROOT = REPO_ROOT.parent / ".121_Studio_Media" / ".01_StudioShoot" / "rly_bust_angles"
WITHHELD = set(ARCHIVED_UNDER_21)

# 15 priority cross-team disagreement cards (population scale_larger vs still-pass stay_og)
PRIORITY_15 = [
    "amelia",
    "aspen",
    "bea",
    "bristol",
    "carla",
    "christine",
    "finlay",
    "freya",
    "irena",
    "jada",
    "marin",
    "nairne",
    "qingyi",
    "taryn",
    "yelena",
]

COHORT_20 = sorted(set(PRIORITY_15) | set(ANCHOR_SLUGS))

ANGLE_SPECS: dict[str, dict[str, str]] = {
    "all_fours_side3q": {
        "subject_pose": "head turned slightly toward the camera, relaxed expression, natural skin texture with visible pores, 50mm lens.",
        "action": (
            "On her hands and knees on the bed in a side three-quarter view, "
            "back straight and torso horizontal parallel to the mattress, knees hip-width apart, "
            "arms supporting her weight in front of her, chest uncovered hanging naturally downward "
            "with gravity, full side-anterior chest silhouette and crease clearly visible against "
            "a clean neutral background, soft directional window light, top of head to hips in frame."
        ),
    },
    "standing_3q": {
        "subject_pose": "relaxed neutral expression, looking slightly past the camera, natural skin texture with visible pores, 50mm lens.",
        "action": (
            "Standing upright relaxed in a natural three-quarter angle turned 45 degrees off camera, "
            "shoulders level and relaxed, arms resting loosely at her sides slightly behind her torso "
            "so the chest and waist are completely unobstructed, chest uncovered, neutral posture with "
            "no back arch, framed from the top of the head to mid-hip, clean neutral background, "
            "soft even window light."
        ),
    },
}


def build_plan(cohort: str = "priority20") -> dict[str, Any]:
    recipe = load_json(BASE_DIR / "recipe.json")
    roster = {c["slug"]: c for c in load_json(ROSTER_PATH)["characters"]}
    if cohort == "all78":
        slugs = sorted(s for s in roster if s not in WITHHELD)
    else:
        slugs = [s for s in COHORT_20 if s not in WITHHELD and s in roster]

    items: list[dict[str, Any]] = []
    for angle_id, spec in ANGLE_SPECS.items():
        for slug in slugs:
            char = roster[slug]
            clean_app = sanitize_appearance_clause(char.get("appearance_clause"), char["trigger"])
            items.append(
                {
                    "slug": slug,
                    "name": char["name"],
                    "trigger": char["trigger"],
                    "angle_id": angle_id,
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
        "schema": "rly.bust_angles.plan.v1",
        "cohort": cohort,
        "slug_count": len(slugs),
        "angles": list(ANGLE_SPECS.keys()),
        "total_stills": len(items),
        "host": recipe["host"],
        "seed": recipe["seed"],
        "items": items,
    }
    write_json(ANGLES_DIR / "plan.json", plan)
    return plan


def run_angle(
    angle_id: str,
    *,
    cohort: str = "priority20",
    only_slug: str | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    guard = check_comfy_idle()
    recipe = load_json(BASE_DIR / "recipe.json")
    plan = build_plan(cohort=cohort)
    items = [x for x in plan["items"] if x["angle_id"] == angle_id]
    if only_slug:
        items = [x for x in items if x["slug"] == only_slug]
    if limit is not None:
        items = items[:limit]

    out_path = ANGLES_DIR / f"{angle_id}.json"
    existing_rows: dict[str, dict[str, Any]] = {}
    if out_path.is_file():
        for row in load_json(out_path).get("stills") or []:
            existing_rows[row["slug"]] = row

    base_prompt = convert_workflow()
    for i, item in enumerate(items, 1):
        slug = item["slug"]
        out_dir = MEDIA_ROOT / angle_id
        matches = sorted(out_dir.glob(f"{slug}_*.png")) if out_dir.is_dir() else []
        if matches and matches[-1].is_file():
            existing_rows[slug] = {
                **item,
                "still_path": str(matches[-1]),
                "reused": True,
                "review_status": "unreviewed",
            }
            print(f"[{i}/{len(items)}] reuse {angle_id}/{slug} -> {matches[-1]}", flush=True)
            continue

        subject = f"A candid natural-light photograph of {item['appearance_clause_used']}, {item['subject_pose']}"
        action = f"{item['action']} {item['style']}"
        prompt = patch_prompt(
            json.loads(json.dumps(base_prompt)),
            name=item["name"],
            subject=subject,
            action=action,
            filename_prefix=f"rly_bust_angles/{angle_id}/{slug}",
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
        print(f"[{i}/{len(items)}] rendered {angle_id}/{slug} ({dt}s) -> {existing_rows[slug]['still_path']}", flush=True)
        write_json(
            out_path,
            {
                "schema": "rly.bust_angles.run.v1",
                "angle_id": angle_id,
                "cohort": cohort,
                "guard": guard,
                "count": len(existing_rows),
                "stills": [existing_rows[k] for k in sorted(existing_rows)],
            },
        )

    payload = {
        "schema": "rly.bust_angles.run.v1",
        "angle_id": angle_id,
        "cohort": cohort,
        "guard": guard,
        "count": len(existing_rows),
        "stills": [existing_rows[k] for k in sorted(existing_rows)],
    }
    write_json(out_path, payload)
    return payload


def show_status(cohort: str = "priority20") -> None:
    plan = build_plan(cohort=cohort)
    for angle_id in ANGLE_SPECS:
        p = ANGLES_DIR / f"{angle_id}.json"
        done = len(load_json(p).get("stills") or []) if p.is_file() else 0
        print(f"{angle_id:18}: {done}/{plan['slug_count']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("plan", "render", "status"))
    parser.add_argument("--angle", choices=("all_fours_side3q", "standing_3q", "both"), default="both")
    parser.add_argument("--cohort", choices=("priority20", "all78"), default="priority20")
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
    angles = list(ANGLE_SPECS.keys()) if args.angle == "both" else [args.angle]
    for a in angles:
        res = run_angle(a, cohort=args.cohort, only_slug=args.slug, limit=args.limit)
        print(f"done {a}: {res['count']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
