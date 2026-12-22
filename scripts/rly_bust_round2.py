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
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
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
    ART,
    BASE_DIR,
    ROSTER_PATH,
    convert_workflow,
    first_valid_plate,
    load_batches,
    load_json,
    output_paths,
    post_prompt,
    wait_prompt,
    write_json,
)

ROUND2_DIR = REPO_ROOT / "docs" / "rly" / "bust_round2"
MEDIA_ROOT = REPO_ROOT.parent / ".121_Studio_Media" / ".01_StudioShoot" / "rly_bust_round2"
ROUTER_PYTHON = Path(r"E:\.000_Repos\Chromatic_Router\.venv\Scripts\python.exe")

RECIPE_V2_ID = "house_lean_front_identity_recovery_v2"
SIDE_RECIPE_ID = "lean_side_pole_imf_sweep_v1"

ANCHOR_SLUGS = ["aspen", "alessia", "amelia", "esme", "fiona", "sienna"]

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

WITHHELD = set(ARCHIVED_UNDER_21)


def check_comfy_idle() -> dict[str, Any]:
    """Verify ComfyUI-Art :8188 queue is idle and check router status if present."""
    queue = json.loads(urllib.request.urlopen(f"{ART}/queue", timeout=10).read().decode())
    running = len(queue.get("queue_running") or [])
    pending = len(queue.get("queue_pending") or [])
    if running or pending:
        raise RuntimeError(f"ComfyUI-Art :8188 is busy (running={running}, pending={pending})")
    router_holder = "unavailable"
    router_vram_mib = None
    if ROUTER_PYTHON.is_file():
        try:
            proc = subprocess.run(
                [str(ROUTER_PYTHON), "-m", "chromatic_router", "status"],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                data = json.loads(proc.stdout)
                router_holder = data.get("holder", "unknown")
                router_vram_mib = (data.get("device") or {}).get("memory_used_mib")
                if router_holder not in {"idle", "comfy", None}:
                    raise RuntimeError(f"Chromatic_Router holder is busy: {router_holder}")
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
            router_holder = "parse_skipped"
    return {
        "queue_running": running,
        "queue_pending": pending,
        "router_holder": router_holder,
        "device_vram_used_mib": router_vram_mib,
    }


def sanitize_appearance_clause(clause: str | None, trigger: str) -> str:
    """Keep face/hair/eye/skin/ethnicity identity cues; strip bust/body terms."""
    if not clause:
        return f"a young woman ({trigger})"
    parts = [p.strip() for p in clause.split(",") if p.strip()]
    banned_tokens = (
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
        "thick",
        "butt",
        "glute",
        "ass",
        "hip",
        "waist",
        "thigh",
    )
    kept = [p for p in parts if not any(tok in p.lower() for tok in banned_tokens)]
    if not kept:
        return f"a young woman ({trigger})"
    return ", ".join(kept)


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

    recovery_items: list[dict[str, Any]] = []
    for slug in sorted(roster):
        if slug in WITHHELD:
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
                "is_trigger_only": char.get("appearance_clause") in (None, ""),
                "seed": recipe["seed"],
            }
        )

    side_items: list[dict[str, Any]] = []
    for slug in ANCHOR_SLUGS:
        if slug in WITHHELD or slug not in roster:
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
    write_json(ROUND2_DIR / "plan.json", plan)
    return plan


def patch_prompt(
    prompt: dict[str, Any],
    *,
    name: str,
    subject: str,
    action: str,
    filename_prefix: str,
    recipe: dict[str, Any],
) -> dict[str, Any]:
    for node in prompt.values():
        class_type = node.get("class_type")
        inputs = node.setdefault("inputs", {})
        if class_type == "Chromatic_RLYCharacter":
            inputs["character"] = name
            inputs["strength"] = recipe["lora_strength"]
            inputs["plate"] = first_valid_plate(name)
        elif class_type == "Chromatic_PromptSlot":
            slot = inputs.get("slot")
            if slot == "subject":
                inputs["text"] = subject
            elif slot == "action":
                inputs["text"] = action
        elif class_type == "KSampler":
            inputs["seed"] = recipe["seed"]
            inputs["steps"] = recipe["steps"]
            inputs["cfg"] = recipe["cfg"]
            inputs["sampler_name"] = recipe["sampler"]
            inputs["scheduler"] = recipe["scheduler"]
        elif class_type == "EmptySD3LatentImage":
            inputs["width"] = recipe["width"]
            inputs["height"] = recipe["height"]
        elif class_type == "SaveImage":
            inputs["filename_prefix"] = filename_prefix
    return prompt


def run_identity_recovery(*, limit: int | None = None, only_slug: str | None = None) -> dict[str, Any]:
    guard = check_comfy_idle()
    recipe = load_json(BASE_DIR / "recipe.json")
    plan = build_plan()
    items = plan["identity_recovery"]
    if only_slug:
        items = [x for x in items if x["slug"] == only_slug]
    if limit is not None:
        items = items[:limit]

    out_path = ROUND2_DIR / "identity_recovery.json"
    existing_rows: dict[str, dict[str, Any]] = {}
    if out_path.is_file():
        for row in load_json(out_path).get("stills") or []:
            existing_rows[row["slug"]] = row

    base_prompt = convert_workflow()
    for i, item in enumerate(items, 1):
        slug = item["slug"]
        out_dir = MEDIA_ROOT / "identity_recovery"
        matches = sorted(out_dir.glob(f"{slug}_*.png")) if out_dir.is_dir() else []
        if matches and matches[-1].is_file():
            existing_rows[slug] = {
                **item,
                "still_path": str(matches[-1]),
                "reused": True,
                "review_status": "unreviewed",
            }
            print(f"[{i}/{len(items)}] reuse {slug} -> {matches[-1]}", flush=True)
            continue

        subject = (
            f"A candid natural-light photograph of {item['appearance_clause_used']}, "
            "relaxed expression, direct eye contact, natural skin texture with visible pores, 50mm lens."
        )
        action = f"{recipe['action']} {recipe['style']}"
        prompt = patch_prompt(
            json.loads(json.dumps(base_prompt)),
            name=item["name"],
            subject=subject,
            action=action,
            filename_prefix=f"rly_bust_round2/identity_recovery/{slug}",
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
            "subject_prompt": subject,
            "reused": False,
            "review_status": "unreviewed",
        }
        print(f"[{i}/{len(items)}] rendered {slug} ({dt}s) -> {existing_rows[slug]['still_path']}", flush=True)
        write_json(
            out_path,
            {
                "schema": "rly.bust_round2.identity_recovery.v1",
                "recipe_id": RECIPE_V2_ID,
                "guard": guard,
                "count": len(existing_rows),
                "stills": [existing_rows[k] for k in sorted(existing_rows)],
            },
        )

    payload = {
        "schema": "rly.bust_round2.identity_recovery.v1",
        "recipe_id": RECIPE_V2_ID,
        "guard": guard,
        "count": len(existing_rows),
        "stills": [existing_rows[k] for k in sorted(existing_rows)],
    }
    write_json(out_path, payload)
    return payload


def run_side_pole_sweep(*, limit: int | None = None, only_slug: str | None = None) -> dict[str, Any]:
    guard = check_comfy_idle()
    recipe = load_json(BASE_DIR / "recipe.json")
    plan = build_plan()
    items = plan["side_pole_sweep"]
    if only_slug:
        items = [x for x in items if x["slug"] == only_slug]
    if limit is not None:
        items = items[:limit]

    out_path = ROUND2_DIR / "side_pole_sweep.json"
    existing_rows: dict[str, dict[str, Any]] = {}
    if out_path.is_file():
        for row in load_json(out_path).get("stills") or []:
            key = f"{row['slug']}__{row['style_id']}"
            existing_rows[key] = row

    base_prompt = convert_workflow()
    for i, item in enumerate(items, 1):
        slug = item["slug"]
        style_id = item["style_id"]
        key = f"{slug}__{style_id}"
        out_dir = MEDIA_ROOT / "side_pole_sweep" / slug
        matches = sorted(out_dir.glob(f"{style_id}_*.png")) if out_dir.is_dir() else []
        if matches and matches[-1].is_file():
            existing_rows[key] = {
                **item,
                "still_path": str(matches[-1]),
                "reused": True,
                "review_status": "unreviewed",
            }
            print(f"[{i}/{len(items)}] reuse {key} -> {matches[-1]}", flush=True)
            continue

        subject = (
            f"A candid natural-light photograph of {item['appearance_clause_used']}, "
            "relaxed expression, looking straight ahead in profile, natural skin texture with visible pores, 50mm lens."
        )
        action = f"{SIDE_ACTION} {item['style_sentence']}"
        prompt = patch_prompt(
            json.loads(json.dumps(base_prompt)),
            name=item["name"],
            subject=subject,
            action=action,
            filename_prefix=f"rly_bust_round2/side_pole_sweep/{slug}/{style_id}",
            recipe=recipe,
        )
        t0 = time.time()
        queued = post_prompt(prompt)
        if queued.get("error") or queued.get("node_errors"):
            raise RuntimeError(json.dumps(queued)[:2000])
        entry = wait_prompt(queued["prompt_id"])
        paths = output_paths(entry)
        dt = round(time.time() - t0, 1)
        existing_rows[key] = {
            **item,
            "prompt_id": queued["prompt_id"],
            "still_path": str(paths[0]) if paths else None,
            "elapsed_s": dt,
            "subject_prompt": subject,
            "reused": False,
            "review_status": "unreviewed",
        }
        print(f"[{i}/{len(items)}] rendered {key} ({dt}s) -> {existing_rows[key]['still_path']}", flush=True)
        write_json(
            out_path,
            {
                "schema": "rly.bust_round2.side_pole_sweep.v1",
                "recipe_id": SIDE_RECIPE_ID,
                "guard": guard,
                "count": len(existing_rows),
                "stills": [existing_rows[k] for k in sorted(existing_rows)],
            },
        )

    payload = {
        "schema": "rly.bust_round2.side_pole_sweep.v1",
        "recipe_id": SIDE_RECIPE_ID,
        "guard": guard,
        "count": len(existing_rows),
        "stills": [existing_rows[k] for k in sorted(existing_rows)],
    }
    write_json(out_path, payload)
    return payload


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
