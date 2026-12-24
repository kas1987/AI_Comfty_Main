#!/usr/bin/env python3
"""Matched pure-side 3-posture bust-gravity series (.101 ADR-0030 test bed).

Renders all three .101 ADR-0030 postures inside ONE strict camera view family
(``view = "side"``, pure lateral profile facing right, unobstructed anterior
contour):

- ``stand_side``     (pitch  0 deg, 832x1216) — upright neutral baseline
- ``lean_side``      (pitch 30 deg, 1216x832) — hinged forward at hips, flat straight back
- ``all_fours_side`` (pitch 90 deg, 1216x832) — horizontal torso, perpendicular gravity load

Uses the exact same host (``gonzaLomoKrea2_v50_fp8``), seed (``104100``),
sampler, steps, CFG, per-posture aspect (``832x1216`` for ``stand_side``,
``1216x832`` for ``lean_side`` and ``all_fours_side``), no slider/hang LoRA
nodes in graph; enhancer ``0.0``, sanitized author ``appearance_clause``, and
house bust sentence for clean parity with Round 2 and ``rly_bust_angles.py``.
(Note: ``.101 ADR-0030`` lives in ``D:\\.101_Persona_Metadata_Atlas\\docs\\adr\\``,
distinct from this repo's ``docs/adr/0030-rly-prompt-alignments.md``.)

Boundary (ADR 0004): Renders sandbox stills and writes manifests under
``docs/rly/bust_side_series/`` only. Does not compute bust metrics in this
repo, modify author cards, or edit canon profiles / ``review_status``.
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
from rly_bust_angles import COHORT_20, PRIORITY_15  # noqa: E402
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

OUT_DIR = REPO_ROOT / "docs" / "rly" / "bust_side_series"
MEDIA_ROOT = REPO_ROOT.parent / ".121_Studio_Media" / ".01_StudioShoot" / "rly_bust_side_series"
_WITHHELD_AT_IMPORT = set(cast_paths.archived_under_21_slugs())
WITHHELD = _WITHHELD_AT_IMPORT


def withheld_slugs() -> set[str]:
    """Resolve withheld under-21 slugs at call time, honoring WITHHELD patches."""
    if WITHHELD is not _WITHHELD_AT_IMPORT:
        return set(WITHHELD)
    return set(cast_paths.archived_under_21_slugs())

POSTURE_SPECS: dict[str, dict[str, Any]] = {
    "stand_side": {
        "posture": "stand",
        "pitch_deg": 0.0,
        "width": 832,
        "height": 1216,
        "subject_pose": "pure right-facing side profile, relaxed neutral expression looking straight ahead, natural skin texture with visible pores, 50mm lens.",
        "action": (
            "Full pure lateral side profile facing right, standing straight and upright with neutral posture "
            "and spine straight and neutral, both arms resting straight behind her back so the entire anterior "
            "chest contour, upper slope, nipple line, lower curve, and inframammary crease remain completely "
            "unobstructed against a clean flat neutral background, chest uncovered, camera strictly perpendicular "
            "to her side at chest height, head fully in frame, top of head to hip, even daylight."
        ),
    },
    "lean_side": {
        "posture": "lean",
        "pitch_deg": 30.0,
        "width": 1216,
        "height": 832,
        "subject_pose": "pure right-facing side profile, relaxed expression looking down toward the floor, natural skin texture with visible pores, 50mm lens.",
        "action": (
            "Wide full lateral side profile facing right, standing and hinging forward cleanly at the hips so her "
            "straight torso angles forward at 30 degrees from vertical, hips shifted back, hands braced lightly on "
            "her upper thighs behind the chest line so her shoulders stay open and her entire anterior chest contour, "
            "upper slope, nipple, lower curve, and inframammary crease hang freely and completely unobstructed against "
            "a clean flat neutral background, chest uncovered, head to knees in frame, even daylight."
        ),
    },
    "all_fours_side": {
        "posture": "all-fours",
        "pitch_deg": 90.0,
        "width": 1216,
        "height": 832,
        "subject_pose": "pure right-facing side profile, relaxed expression looking forward toward her hands, natural skin texture with visible pores, 50mm lens.",
        "action": (
            "Wide pure lateral side profile facing right, on her hands and knees on the bed with a straight horizontal "
            "back parallel to the mattress, hands planted well forward on the mattress ahead of her shoulders so her "
            "upper arms angle forward ahead of her chest line, leaving her breasts hanging straight down vertically in "
            "mid-air completely unobstructed in crisp side silhouette showing upper slope, nipple, lower curve, and "
            "crease against a clean flat neutral background, chest uncovered, camera strictly perpendicular to her side, "
            "head to thighs in frame, even daylight."
        ),
    },
}


def build_plan(cohort: str = "priority19") -> dict[str, Any]:
    recipe = load_json(BASE_DIR / "recipe.json")
    roster = {c["slug"]: c for c in load_json(ROSTER_PATH)["characters"]}
    withheld = withheld_slugs()
    slugs = (
        sorted(s for s in roster if s not in withheld)
        if cohort == "all78"
        else [s for s in COHORT_20 if s not in withheld and s in roster]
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
                    "target_pitch_deg": spec["pitch_deg"],
                    "pitch_measured": None,
                    "pitch_source": "declared_prompt_target_unmeasured",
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
    return plan


def _lora_strength_tag(strength: float) -> str:
    text = format(float(strength), "f").rstrip("0").rstrip(".")
    return text.replace("-", "m").replace(".", "p")


def _reuse_stem_for(slug: str, lora_strength: float, default: float = 1.0) -> str:
    if float(lora_strength) == float(default):
        return slug
    return f"{slug}_lora{_lora_strength_tag(lora_strength)}"


def _validate_overrides(
    *,
    lora_strength: float | None,
    width: int | None,
    height: int | None,
) -> None:
    import math
    if lora_strength is not None:
        if isinstance(lora_strength, bool) or not isinstance(lora_strength, (int, float)):
            raise ValueError(f"lora_strength must be a finite number: {lora_strength!r}")
        if not math.isfinite(float(lora_strength)) or not (0.0 <= float(lora_strength) <= 2.0):
            raise ValueError(f"lora_strength must be finite and in [0.0, 2.0]: {lora_strength!r}")
    for label, val in (("width", width), ("height", height)):
        if val is not None:
            if isinstance(val, bool) or not isinstance(val, int) or val <= 0 or val % 8 != 0:
                raise ValueError(f"{label} must be a positive multiple of 8: {val!r}")


def _existing_guard(out_path: Path) -> Any:
    if not out_path.is_file():
        return None
    data = load_json(out_path)
    return data.get("guard") if isinstance(data, dict) else None


def _existing_cohort(out_path: Path, fallback: str) -> str:
    if not out_path.is_file():
        return fallback
    data = load_json(out_path)
    val = data.get("cohort") if isinstance(data, dict) else None
    return val if isinstance(val, str) and val.strip() else fallback


def run_posture(
    posture_id: str,
    *,
    cohort: str = "priority19",
    only_slug: str | None = None,
    limit: int | None = None,
    lora_strength: float | None = None,
    width: int | None = None,
    height: int | None = None,
) -> dict[str, Any]:
    _validate_overrides(lora_strength=lora_strength, width=width, height=height)
    if limit is not None and limit < 0:
        raise ValueError(f"limit must be >= 0: {limit!r}")
    recipe = load_json(BASE_DIR / "recipe.json")
    plan = build_plan(cohort=cohort)
    is_subset = only_slug is not None or limit is not None
    items = [x for x in plan["items"] if x["posture_id"] == posture_id]
    if only_slug:
        items = [x for x in items if x["slug"] == only_slug]
    if limit is not None:
        items = items[:limit]
    if not items:
        return {
            "schema": "rly.bust_side_series.run.v1",
            "posture_id": posture_id,
            "view": "side",
            "cohort": cohort,
            "guard": None,
            "count": 0,
            "stills": [],
        }

    spec = POSTURE_SPECS[posture_id]
    eff_width = width if width is not None else int(spec["width"])
    eff_height = height if height is not None else int(spec["height"])
    eff_lora = lora_strength if lora_strength is not None else recipe["lora_strength"]
    item_recipe = {
        **recipe,
        "width": eff_width,
        "height": eff_height,
        "lora_strength": eff_lora,
    }

    out_path = OUT_DIR / f"{posture_id}.json"
    guard_state: dict[str, Any] = {"value": _existing_guard(out_path)}
    effective_cohort = _existing_cohort(out_path, cohort) if is_subset else cohort

    def _preflight() -> Any:
        guard = render_kernel.check_comfy_idle()
        guard_state["value"] = guard
        return guard

    def _envelope(rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "schema": "rly.bust_side_series.run.v1",
            "posture_id": posture_id,
            "view": "side",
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
        out_dir = MEDIA_ROOT / posture_id
        subject = f"A candid natural-light photograph of {item['appearance_clause_used']}, {item['subject_pose']}"
        action = f"{item['action']} {item['style']}"
        reuse_stem = _reuse_stem_for(slug, float(eff_lora), float(recipe["lora_strength"]))
        result = render_kernel.render_still(
            name=item["name"],
            subject=subject,
            action=action,
            filename_prefix=f"rly_bust_side_series/{posture_id}/{reuse_stem}",
            recipe=item_recipe,
            reuse_dir=out_dir,
            reuse_stem=reuse_stem,
            client_id="rly-bust-side-series",
            expected_size=(eff_width, eff_height),
            preflight=_preflight,
        )
        row_dims = {
            "width": eff_width,
            "height": eff_height,
            "lora_strength": eff_lora,
        }
        if result.reused:
            print(f"[{index}/{len(items)}] reuse {posture_id}/{slug} -> {result.path}", flush=True)
            return {
                **item,
                **row_dims,
                "still_path": str(result.path),
                "reused": True,
            }, result

        print(
            f"[{index}/{len(items)}] rendered {posture_id}/{slug} ({result.elapsed_s}s) -> {result.path}",
            flush=True,
        )
        return {
            **item,
            **row_dims,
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
        write_json(OUT_DIR / "plan.json", plan)
    return _envelope(rows)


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
    parser.add_argument("--lora-strength", type=float, default=None)
    parser.add_argument("--width", type=int, default=None)
    parser.add_argument("--height", type=int, default=None)
    args = parser.parse_args(argv)
    if args.command == "plan":
        p = build_plan(cohort=args.cohort)
        write_json(OUT_DIR / "plan.json", p)
        print(f"plan written: cohort={p['cohort']} slugs={p['slug_count']} total={p['total_stills']}")
        return 0
    if args.command == "status":
        show_status(cohort=args.cohort)
        return 0
    postures = list(POSTURE_SPECS.keys()) if args.posture == "all" else [args.posture]
    for pid in postures:
        res = run_posture(
            pid,
            cohort=args.cohort,
            only_slug=args.slug,
            limit=args.limit,
            lora_strength=args.lora_strength,
            width=args.width,
            height=args.height,
        )
        print(f"done {pid}: {res['count']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
