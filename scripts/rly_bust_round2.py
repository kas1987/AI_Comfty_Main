#!/usr/bin/env python3
"""Controlled Round 2 GPU runner for RLY bust & identity alignment.

Round 1 (``docs/rly/bust_baseline/``) stays immutable. This script runs two
separate, reversible sandbox passes against the already-warm ComfyUI-Art
``:8188`` host (Lomo v50 FP8) and writes manifests under
``docs/rly/bust_round2/`` and PNGs under
``D:\\.121_Studio_Media\\.01_StudioShoot\\rly_bust_round2\\``.

Modes:
    plan               Write Round 2 plan JSON (CPU-only, no GPU calls).
    identity-recovery  Re-render Round 1 ``no`` / ``partial`` cards with the
                       author-card ``appearance_clause`` restored (bust/body
                       clause still OFF) + the same house bust sentence.
    side-pole-sweep    Render ``house``, ``c_plain``, ``c_hang``, ``d_plain``,
                       ``d_hang`` on ``lean:side`` across anchor cards to check
                       lower pole and IMF readability.
    status             Show rendered vs planned counts.

Boundary (ADR 0004): This script renders stills and records manifests only.
It does not compute bust metrics, modify author cards, or overwrite profiles.
"""

from __future__ import annotations

import argparse
import re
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
    load_batches,
    load_json,
    write_json,
)

ROUND2_DIR = REPO_ROOT / "docs" / "rly" / "bust_round2"
MEDIA_ROOT = REPO_ROOT.parent / ".121_Studio_Media" / ".01_StudioShoot" / "rly_bust_round2"

RECIPE_V2_ID = "house_lean_front_identity_recovery_v2"
SIDE_RECIPE_ID = "lean_side_pole_imf_sweep_v1"

ANCHOR_SLUGS = ["aspen", "alessia", "amelia", "esme", "fiona", "sienna"]

# Frozen for Round 2 reproducibility; superseded by rly_bust_side_series.py.
SIDE_ACTION = (
    "Side profile leaning forward, anterior torso contour clearly visible against "
    "a clean background behind her, head fully in frame, top of head to navel, "
    "chest uncovered, soft directional window light."
)

SIDE_RECIPES: dict[str, str] = {
    "house": "Her large natural breasts rest heavy, wider than they are tall, fuller along the lower curve.",
    "c_plain": "Her breasts are a full C cup with natural weight.",
    "c_hang": "Her full C-cup breasts rest with a natural hang, fuller along the lower curve, with a visible crease under each breast.",
    "d_plain": "Her breasts are a full D cup with natural weight.",
    "d_hang": "Her full D-cup breasts rest heavy, wider than they are tall, fuller along the lower curve, with a visible crease under each breast.",
}

_WITHHELD_AT_IMPORT = set(cast_paths.archived_under_21_slugs())
WITHHELD = _WITHHELD_AT_IMPORT


def withheld_slugs() -> set[str]:
    """Resolve withheld under-21 slugs at call time, honoring WITHHELD patches."""
    if WITHHELD is not _WITHHELD_AT_IMPORT:
        return set(WITHHELD)
    return set(cast_paths.archived_under_21_slugs())

_BANNED_APPEARANCE_TOKENS = (
    "bust",
    "breast",
    "cleavage",
    "cup",
    "boob",
    "chest",
    "nipple",
    "hourglass",
    "curvy",
    "wide hips",
    "narrow hips",
    "slim build",
    "petite",
    "voluptuous",
    "curvaceous",
    "thick",
    "butt",
    "glute",
    "ass",
    "hip",
    "waist",
    "thigh",
    "flat-chested",
    "slim-waisted",
    "wide-hipped",
    "large-breasted",
    "full-busted",
    "big-boobed",
)
_BANNED_APPEARANCE_RE = re.compile(
    r"\b(?:"
    + "|".join(re.escape(tok) for tok in sorted(_BANNED_APPEARANCE_TOKENS, key=len, reverse=True))
    + r")(?:s|es|ed|y|ing|ier|ness)?\b",
    re.IGNORECASE,
)


def sanitize_appearance_clause(clause: str | None, trigger: str) -> str:
    """Keep face/hair/eye/skin/ethnicity identity cues; strip bust/body terms."""
    if not clause:
        return f"a young woman ({trigger})"
    parts = [p.strip() for p in clause.split(",") if p.strip()]
    kept = [p for p in parts if not _BANNED_APPEARANCE_RE.search(p)]
    if not kept:
        return f"a young woman ({trigger})"
    return ", ".join(kept)


def is_trigger_only_clause(
    clause: str | None,
    *,
    slug: str,
    trigger: str,
) -> bool:
    """ADR 0034: None, empty, or exactly 'trigger {slug}' / 'trigger {trigger}'."""
    if clause is None:
        return True
    text = clause.strip()
    if not text:
        return True
    return text.lower() in {f"trigger {slug}".lower(), f"trigger {trigger}".lower()}


def load_round1_index() -> dict[str, dict[str, Any]]:
    idx: dict[str, dict[str, Any]] = {}
    for batch in load_batches():
        for still in batch.get("stills") or []:
            idx[still["slug"]] = still
    return idx


def build_plan() -> dict[str, Any]:
    recipe = load_json(BASE_DIR / "recipe.json")
    roster = {c["slug"]: c for c in load_json(ROSTER_PATH)["characters"]}
    r1 = load_round1_index()

    withheld = withheld_slugs()
    recovery_items: list[dict[str, Any]] = []
    for slug in sorted(roster):
        if slug in withheld:
            continue
        r1_row = r1.get(slug) or {}
        r1_read = r1_row.get("baseline_read") or {}
        id_holds = r1_read.get("identity_holds")
        if id_holds not in {"no", "partial"}:
            continue
        char = roster[slug]
        clean_appearance = sanitize_appearance_clause(char.get("appearance_clause"), char["trigger"])
        recovery_items.append(
            {
                "slug": slug,
                "name": char["name"],
                "trigger": char["trigger"],
                "round1_identity": id_holds,
                "round1_notes": r1_read.get("notes"),
                "appearance_clause_used": clean_appearance,
                "is_trigger_only": is_trigger_only_clause(
                    char.get("appearance_clause"),
                    slug=slug,
                    trigger=char["trigger"],
                ),
                "seed": recipe["seed"],
            }
        )

    side_items: list[dict[str, Any]] = []
    for slug in ANCHOR_SLUGS:
        if slug in withheld or slug not in roster:
            continue
        char = roster[slug]
        clean_appearance = sanitize_appearance_clause(char.get("appearance_clause"), char["trigger"])
        for style_id, style_sentence in SIDE_RECIPES.items():
            side_items.append(
                {
                    "slug": slug,
                    "name": char["name"],
                    "trigger": char["trigger"],
                    "style_id": style_id,
                    "style_sentence": style_sentence,
                    "appearance_clause_used": clean_appearance,
                    "seed": recipe["seed"],
                }
            )

    plan = {
        "schema": "rly.bust_round2.plan.v1",
        "recipe_v2_id": RECIPE_V2_ID,
        "side_recipe_id": SIDE_RECIPE_ID,
        "host": recipe["host"],
        "seed": recipe["seed"],
        "steps": recipe["steps"],
        "cfg": recipe["cfg"],
        "sampler": recipe["sampler"],
        "scheduler": recipe["scheduler"],
        "identity_recovery_count": len(recovery_items),
        "identity_recovery": recovery_items,
        "side_pole_sweep_count": len(side_items),
        "side_pole_sweep": side_items,
    }
    return plan


def _existing_guard(out_path: Path) -> Any:
    if not out_path.is_file():
        return None
    data = load_json(out_path)
    return data.get("guard") if isinstance(data, dict) else None


def run_identity_recovery(*, limit: int | None = None, only_slug: str | None = None) -> dict[str, Any]:
    if limit is not None and limit < 0:
        raise ValueError(f"limit must be >= 0: {limit!r}")
    recipe = load_json(BASE_DIR / "recipe.json")
    plan = build_plan()
    is_subset = only_slug is not None or limit is not None
    items = plan["identity_recovery"]
    if only_slug:
        items = [x for x in items if x["slug"] == only_slug]
    if limit is not None:
        items = items[:limit]
    if not items:
        return {
            "schema": "rly.bust_round2.identity_recovery.v1",
            "recipe_id": RECIPE_V2_ID,
            "guard": None,
            "count": 0,
            "stills": [],
        }

    out_path = ROUND2_DIR / "identity_recovery.json"
    guard_state: dict[str, Any] = {"value": _existing_guard(out_path)}

    def _preflight() -> Any:
        guard = render_kernel.check_comfy_idle()
        guard_state["value"] = guard
        return guard

    def _envelope(rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "schema": "rly.bust_round2.identity_recovery.v1",
            "recipe_id": RECIPE_V2_ID,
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
        out_dir = MEDIA_ROOT / "identity_recovery"
        subject = (
            f"A candid natural-light photograph of {item['appearance_clause_used']}, "
            "relaxed expression, direct eye contact, natural skin texture with visible pores, 50mm lens."
        )
        action = f"{recipe['action']} {recipe['style']}"
        result = render_kernel.render_still(
            name=item["name"],
            subject=subject,
            action=action,
            filename_prefix=f"rly_bust_round2/identity_recovery/{slug}",
            recipe=recipe,
            reuse_dir=out_dir,
            reuse_stem=slug,
            client_id="rly-bust-round2",
            expected_size=(int(recipe["width"]), int(recipe["height"])),
            preflight=_preflight,
        )
        if result.reused:
            print(f"[{index}/{len(items)}] reuse {slug} -> {result.path}", flush=True)
            return {
                **item,
                "still_path": str(result.path),
                "subject_prompt": subject,
                "reused": True,
            }, result

        print(
            f"[{index}/{len(items)}] rendered {slug} ({result.elapsed_s}s) -> {result.path}",
            flush=True,
        )
        return {
            **item,
            "prompt_id": result.prompt_id,
            "still_path": str(result.path),
            "elapsed_s": result.elapsed_s,
            "subject_prompt": subject,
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
        write_json(ROUND2_DIR / "plan.json", plan)
    return _envelope(rows)


def run_side_pole_sweep(*, limit: int | None = None, only_slug: str | None = None) -> dict[str, Any]:
    if limit is not None and limit < 0:
        raise ValueError(f"limit must be >= 0: {limit!r}")
    recipe = load_json(BASE_DIR / "recipe.json")
    plan = build_plan()
    is_subset = only_slug is not None or limit is not None
    items = plan["side_pole_sweep"]
    if only_slug:
        items = [x for x in items if x["slug"] == only_slug]
    if limit is not None:
        items = items[:limit]
    if not items:
        return {
            "schema": "rly.bust_round2.side_pole_sweep.v1",
            "recipe_id": SIDE_RECIPE_ID,
            "guard": None,
            "count": 0,
            "stills": [],
        }

    out_path = ROUND2_DIR / "side_pole_sweep.json"
    guard_state: dict[str, Any] = {"value": _existing_guard(out_path)}

    def _preflight() -> Any:
        guard = render_kernel.check_comfy_idle()
        guard_state["value"] = guard
        return guard

    def _envelope(rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "schema": "rly.bust_round2.side_pole_sweep.v1",
            "recipe_id": SIDE_RECIPE_ID,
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
        style_id = item["style_id"]
        key = f"{slug}__{style_id}"
        out_dir = MEDIA_ROOT / "side_pole_sweep" / slug
        subject = (
            f"A candid natural-light photograph of {item['appearance_clause_used']}, "
            "relaxed expression, looking straight ahead in profile, natural skin texture with visible pores, 50mm lens."
        )
        action = f"{SIDE_ACTION} {item['style_sentence']}"
        result = render_kernel.render_still(
            name=item["name"],
            subject=subject,
            action=action,
            filename_prefix=f"rly_bust_round2/side_pole_sweep/{slug}/{style_id}",
            recipe=recipe,
            reuse_dir=out_dir,
            reuse_stem=style_id,
            client_id="rly-bust-round2",
            expected_size=(int(recipe["width"]), int(recipe["height"])),
            preflight=_preflight,
        )
        if result.reused:
            print(f"[{index}/{len(items)}] reuse {key} -> {result.path}", flush=True)
            return {
                **item,
                "still_path": str(result.path),
                "subject_prompt": subject,
                "reused": True,
            }, result

        print(
            f"[{index}/{len(items)}] rendered {key} ({result.elapsed_s}s) -> {result.path}",
            flush=True,
        )
        return {
            **item,
            "prompt_id": result.prompt_id,
            "still_path": str(result.path),
            "elapsed_s": result.elapsed_s,
            "subject_prompt": subject,
            "reused": False,
            "review_status": "unreviewed",
        }, result

    rows = render_kernel.run_manifest_lane(
        items,
        out_path,
        row_key=lambda row: f"{row['slug']}__{row['style_id']}",
        render_item=_render_item,
        envelope_builder=_envelope,
    )
    if not is_subset:
        write_json(ROUND2_DIR / "plan.json", plan)
    return _envelope(rows)


def show_status() -> None:
    plan = build_plan()
    ir_path = ROUND2_DIR / "identity_recovery.json"
    sp_path = ROUND2_DIR / "side_pole_sweep.json"
    ir_done = len(load_json(ir_path).get("stills") or []) if ir_path.is_file() else 0
    sp_done = len(load_json(sp_path).get("stills") or []) if sp_path.is_file() else 0
    print(f"identity_recovery: {ir_done}/{plan['identity_recovery_count']}")
    print(f"side_pole_sweep:   {sp_done}/{plan['side_pole_sweep_count']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("plan", "identity-recovery", "side-pole-sweep", "status"))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--slug", default=None)
    args = parser.parse_args(argv)
    if args.command == "plan":
        p = build_plan()
        write_json(ROUND2_DIR / "plan.json", p)
        print(f"plan written: identity_recovery={p['identity_recovery_count']}, side_pole_sweep={p['side_pole_sweep_count']}")
        return 0
    if args.command == "status":
        show_status()
        return 0
    if args.command == "identity-recovery":
        res = run_identity_recovery(limit=args.limit, only_slug=args.slug)
        print(f"done identity_recovery: {res['count']}")
        return 0
    res = run_side_pole_sweep(limit=args.limit, only_slug=args.slug)
    print(f"done side_pole_sweep: {res['count']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
