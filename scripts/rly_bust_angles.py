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
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_bust_render_kernel as render_kernel  # noqa: E402
import rly_cast_paths as cast_paths  # noqa: E402
from rly_bust_baseline import (  # noqa: E402
    BASE_DIR,
    ROSTER_PATH,
    load_json,
    write_json,
)
from rly_bust_round2 import (  # noqa: E402
    ANCHOR_SLUGS,
    sanitize_appearance_clause,
)

ANGLES_DIR = REPO_ROOT / "docs" / "rly" / "bust_angles"
MEDIA_ROOT = REPO_ROOT.parent / ".121_Studio_Media" / ".01_StudioShoot" / "rly_bust_angles"
_WITHHELD_AT_IMPORT = set(cast_paths.archived_under_21_slugs())
WITHHELD = _WITHHELD_AT_IMPORT


def withheld_slugs() -> set[str]:
    """Resolve withheld under-21 slugs at call time, honoring WITHHELD patches."""
    if WITHHELD is not _WITHHELD_AT_IMPORT:
        return set(WITHHELD)
    return set(cast_paths.archived_under_21_slugs())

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

ANGLE_SPECS: dict[str, dict[str, Any]] = {
    "all_fours_side3q": {
        "width": 1216,
        "height": 832,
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
        "width": 832,
        "height": 1216,
        "subject_pose": "relaxed neutral expression, looking slightly past the camera, natural skin texture with visible pores, 50mm lens.",
        "action": (
            "Standing upright relaxed in a natural three-quarter angle turned 45 degrees off camera, "
            "shoulders level and relaxed, arms resting loosely at her sides slightly behind her torso "
            "so the chest and waist are completely unobstructed, chest uncovered, neutral posture with "
            "spine straight and neutral, framed from the top of the head to mid-hip, clean neutral background, "
            "soft even window light."
        ),
    },
}


def build_plan(cohort: str = "priority20") -> dict[str, Any]:
    recipe = load_json(BASE_DIR / "recipe.json")
    roster = {c["slug"]: c for c in load_json(ROSTER_PATH)["characters"]}
    withheld = withheld_slugs()
    if cohort == "all78":
        slugs = sorted(s for s in roster if s not in withheld)
    else:
        slugs = [s for s in COHORT_20 if s not in withheld and s in roster]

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
                    "width": spec["width"],
                    "height": spec["height"],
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
    return plan


def _existing_guard(out_path: Path) -> Any:
    if not out_path.is_file():
        return None
    data = load_json(out_path)
    return data.get("guard") if isinstance(data, dict) else None


def run_angle(
    angle_id: str,
    *,
    cohort: str = "priority20",
    only_slug: str | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    if limit is not None and limit < 0:
        raise ValueError(f"limit must be >= 0: {limit!r}")
    recipe = load_json(BASE_DIR / "recipe.json")
    plan = build_plan(cohort=cohort)
    is_subset = only_slug is not None or limit is not None
    items = [x for x in plan["items"] if x["angle_id"] == angle_id]
    if only_slug:
        items = [x for x in items if x["slug"] == only_slug]
    if limit is not None:
        items = items[:limit]
    if not items:
        return {
            "schema": "rly.bust_angles.run.v1",
            "angle_id": angle_id,
            "cohort": cohort,
            "guard": None,
            "count": 0,
            "stills": [],
        }

    spec = ANGLE_SPECS[angle_id]
    eff_width = int(spec["width"])
    eff_height = int(spec["height"])
    item_recipe = {**recipe, "width": eff_width, "height": eff_height}

    out_path = ANGLES_DIR / f"{angle_id}.json"
    guard_state: dict[str, Any] = {"value": _existing_guard(out_path)}
    effective_cohort = cohort
    if is_subset and out_path.is_file():
        prior_cohort = load_json(out_path).get("cohort")
        if isinstance(prior_cohort, str) and prior_cohort.strip():
            effective_cohort = prior_cohort

    def _preflight() -> Any:
        guard = render_kernel.check_comfy_idle()
        guard_state["value"] = guard
        return guard

    def _envelope(rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "schema": "rly.bust_angles.run.v1",
            "angle_id": angle_id,
            "cohort": effective_cohort,
            "guard": guard_state["value"],
            "count": len(rows),
            "stills": rows,
        }

    index = 0

    def _render_item(
        item: dict[str, Any], _existing: dict[str, Any] | None
    ) -> tuple[dict[str, Any], render_kernel.StillResult]:
        nonlocal index
        index += 1
        slug = item["slug"]
        out_dir = MEDIA_ROOT / angle_id
        subject = f"A candid natural-light photograph of {item['appearance_clause_used']}, {item['subject_pose']}"
        action = f"{item['action']} {item['style']}"
        result = render_kernel.render_still(
            name=item["name"],
            subject=subject,
            action=action,
            filename_prefix=f"rly_bust_angles/{angle_id}/{slug}",
            recipe=item_recipe,
            reuse_dir=out_dir,
            reuse_stem=slug,
            client_id="rly-bust-angles",
            expected_size=(eff_width, eff_height),
            preflight=_preflight,
        )
        if result.reused:
            print(f"[{index}/{len(items)}] reuse {angle_id}/{slug} -> {result.path}", flush=True)
            return {
                **item,
                "still_path": str(result.path),
                "reused": True,
            }, result

        print(
            f"[{index}/{len(items)}] rendered {angle_id}/{slug} ({result.elapsed_s}s) -> {result.path}",
            flush=True,
        )
        return {
            **item,
            "prompt_id": result.prompt_id,
            "still_path": str(result.path),
            "elapsed_s": result.elapsed_s,
            "reused": False,
            "review_status": "unreviewed",
        }, result

    rows = render_kernel.run_manifest_lane(
        items,
        out_path,
        row_key=lambda row: row["slug"],
        render_item=_render_item,
        envelope_builder=_envelope,
    )
    if not is_subset:
        write_json(ANGLES_DIR / "plan.json", plan)
    return _envelope(rows)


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
        write_json(ANGLES_DIR / "plan.json", p)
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
