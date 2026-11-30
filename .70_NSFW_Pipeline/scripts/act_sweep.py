"""
Act sweep + iterative categorical review loop for PMP6_PR23_merge35 stack.
Usage:
  python act_sweep.py                   # run all acts, 3 seeds each
  python act_sweep.py --acts dap anal   # specific acts only
  python act_sweep.py --seeds 100 101   # override seeds
  python act_sweep.py --iterate         # run -> persist review -> shortlist loop
"""

import argparse
import getpass
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from db_paths import MATRIX_SEEDS_OUT

_PIPELINE = Path(__file__).resolve().parents[1]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.generation_run import (
    GenerationRun,
    GenerationRuns,
    HttpComfyClient,
    build_graph,
)
from comfyui_harness.prompt_recipe import PromptRecipe
from comfyui_harness.seed_policy import screening
from comfyui_harness.sweep_batch import (
    SweepBatchRecord,
    SweepBatchRun,
    write_sweep_batch,
)

COMFY_URL = "http://127.0.0.1:8188"
OUT_DIR = MATRIX_SEEDS_OUT / "act_sweep"
_BATCH_ROOT = _PIPELINE / "manual_analysis" / "sweeps" / "act_sweep"
_ACT_SWEEP_RUBRIC = "act-sweep-letter/v1"
_ACT_SWEEP_ACTIONS = {
    "S+": "lock this act and omit it from later rounds",
    "B+": "keep this act and omit it from later rounds",
    "B": "propose a manual primary-weight softening of 0.05; the loop does not apply it",
    "F": "propose a manual prompt rewrite; the loop does not edit ACT_PROMPTS",
}
CKPT = ".01_Best\\PMP6_PR23_merge35.safetensors"
SIZE = (832, 1216)  # (W, H)
STEPS = 10
CFG = 5.5
SAMPLER = "euler_ancestral"
SCHEDULER = "normal"
BASE_SEEDS = [6000, 6001, 6002]

# ── LoRA stack ───────────────────────────────────────────────────────────────
# weight tuples: (strength_model, strength_clip)
LORAS_ALWAYS = [
    ("TigOlBitties_PONY.safetensors", 0.65, 0.65),
    ("tattoogirls-PN.safetensors", 0.60, 0.60),
    ("skin_texture_photorealistic_v4.5.safetensors", 0.35, 0.35),
]

# Per-act LoRA additions (appended after LORAS_ALWAYS)
ACT_LORAS = {
    # DAP: Multiple_Penetration is the key LoRA; analsex dropped (redundant); analgape 0.3 max
    "dap": [
        ("Multiple_Penetration_Pony_v1.safetensors", 0.55, 0.55),
        ("subtle-analgape-xl3.safetensors", 0.30, 0.30),
        ("deep_penetration_slider_pony.safetensors", 0.35, 0.35),
        ("doggystyle_face_down_pony.safetensors", 0.55, 0.55),
    ],
    "dap_side": [
        ("Multiple_Penetration_Pony_v1.safetensors", 0.55, 0.55),
        ("subtle-analgape-xl3.safetensors", 0.30, 0.30),
        ("deep_penetration_slider_pony.safetensors", 0.35, 0.35),
        ("doggystyle_face_down_pony.safetensors", 0.55, 0.55),
    ],
    # Anal: boost face-down LoRA to lock doggy-not-cowgirl
    "anal": [
        ("subtle-analgape-xl3.safetensors", 0.40, 0.40),
        ("deep_penetration_slider_pony.safetensors", 0.40, 0.40),
        ("doggystyle_face_down_pony.safetensors", 0.60, 0.60),
    ],
    # Doggy: same boost to face-down LoRA
    "doggy": [
        ("doggystyle_face_down_pony.safetensors", 0.70, 0.70),
        ("deep_penetration_slider_pony.safetensors", 0.30, 0.30),
    ],
    "missionary": [("deep_penetration_slider_pony.safetensors", 0.35, 0.35)],
    "cowgirl": [("deep_penetration_slider_pony.safetensors", 0.30, 0.30)],
    "blowjob": [],
    # Titjob: no penetration LoRAs — they fight the pose
    "titjob": [],
    "creampie": [("deep_penetration_slider_pony.safetensors", 0.25, 0.25)],
    # Facial: locked — no changes
    "facial": [],
}

# ── Shared prompt blocks ─────────────────────────────────────────────────────
QUALITY = "score_9, score_8_up, source_real, rating:explicit, nsfw"
CHARACTER = "1girl, latina, 25, (large natural breasts:1.3), (heavy breasts:1.1), wide hips, (curvy body:1.1), tattoogirls"
CAMERA = "(white seamless studio background:1.3), studio backdrop, studio lighting, photorealistic, raw photo, 50mm lens, amateur aesthetic"

NEG_BASE = (
    "score_1-6, worst quality, low quality, bad anatomy, extra limbs, "
    "bad hands, extra fingers, (anime:1.3), (cartoon:1.3), "
    "(watermark:1.5), (logo:1.4), (text overlay:1.4), (site url:1.4), (url:1.3), "
    "(perky breasts:1.2), (implants:1.2), (lifted breasts:1.1), "
    "(pale skin:0.8), (blurred background:0.9), "
    "(bedroom:1.1), (couch:1.1), (apartment:1.1), (curtains:1.1), "
    "belly button piercing, navel piercing"
)

# ── Act-specific positive fragments ──────────────────────────────────────────
# Weights follow principle: primary act anchor ≤1.4, secondary ≤1.1, rest unweighted
ACT_PROMPTS = {
    # DAP: Pony-native underscore tags + gangbang context + camera angle axis
    "dap": {
        "pos": (
            "double_anal_penetration, double_anal, multiple_penises, "
            "(two cocks in ass:1.6), (double penetration:1.5), "
            "gangbang, (3boys:1.3), "
            "(face down ass up:1.4), (ass presented:1.3), (rear view:1.4), "
            "(both cocks inside ass simultaneously:1.4), "
            "pendulous breasts hanging, breast ptosis"
        ),
        "neg": (
            "single penetration, (one cock:1.4), (one male:1.3), "
            "solo penetration, vaginal, double vaginal, fingering, "
            "cowgirl, standing, (blowjob:1.2)"
        ),
    },
    # DAP side angle variant — separate camera axis for clearer DAP readability
    "dap_side": {
        "pos": (
            "double_anal_penetration, double_anal, multiple_penises, "
            "(two cocks in ass:1.6), (double penetration:1.5), "
            "gangbang, (3boys:1.3), "
            "(side view:1.5), (profile view:1.4), (both cocks visible from side:1.5), "
            "(ass penetrated by two men:1.4), (her face in profile:1.3), "
            "pendulous breasts hanging, breast ptosis"
        ),
        "neg": (
            "single penetration, (one cock:1.4), (one male:1.3), "
            "solo penetration, vaginal, double vaginal, fingering, "
            "cowgirl, standing, (blowjob:1.2), (rear view:1.2), (front view:1.2)"
        ),
    },
    # Anal: prone bone locked — add outdoor/beach neg to stop location drift
    "anal": {
        "pos": (
            "(anal sex:1.3), (cock in ass:1.2), anal penetration, "
            "prone bone position, lying face down, (ass up:1.2), from behind, rear view, "
            "white bed sheets, indoor, pendulous breasts pressed flat, breast ptosis"
        ),
        "neg": (
            "double penetration, vaginal, fingering, "
            "(cowgirl:1.4), (riding:1.4), (on top:1.3), (reverse cowgirl:1.3), sitting, "
            "(outdoor:1.3), (beach:1.3), (water:1.3), (sand:1.3), (nature:1.2), (wet sand:1.3)"
        ),
    },
    # Doggy: stronger hands-on-bed anchor + hard riding/cowgirl neg to stop drift
    "doggy": {
        "pos": (
            "doggy style, (on all fours:1.3), (vaginal penetration:1.3), cock in pussy, "
            "(hands on bed:1.2), knees on bed, from behind, rear view, ass up, "
            "pendulous breasts hanging down, breast ptosis"
        ),
        "neg": (
            "anal, double penetration, fingering, "
            "(cowgirl:1.4), (riding:1.4), (on top:1.3), (reverse cowgirl:1.3), "
            "(sitting:1.2), (standing:1.2)"
        ),
    },
    # Missionary: ptosis irrelevant supine — swap to spread-flat
    "missionary": {
        "pos": (
            "missionary position, (vaginal penetration:1.3), cock in pussy, "
            "lying on back, (legs spread wide:1.2), face to face, front view, "
            "(natural breasts spread to sides:1.1)"
        ),
        "neg": "anal, doggy style, double penetration, fingering, (breast ptosis:1.2)",
    },
    # Cowgirl: camera tripod still appearing on s1000 — add stronger prop neg, add studio floor
    "cowgirl": {
        "pos": (
            "cowgirl position, (riding cock:1.3), (vaginal penetration:1.2), "
            "on top, facing camera, (full body shot:1.1), (bouncing breasts:1.1), "
            "natural breasts, white studio floor"
        ),
        "neg": (
            "anal, doggy style, reverse cowgirl, fingering, "
            "(camera:1.5), (tripod:1.5), (photography equipment:1.4), props, "
            "(breast ptosis:1.1), (bedroom furniture:1.1)"
        ),
    },
    # Blowjob: camera prop reappearing — hard block specifically for this act
    "blowjob": {
        "pos": (
            "(blowjob:1.3), sucking cock, (oral sex:1.2), "
            "looking up at camera, kneeling, lips around cock, saliva, "
            "pendulous breasts hanging down, breast ptosis"
        ),
        "neg": (
            "vaginal, anal, penetration, fingering, "
            "(camera:1.5), (tripod:1.5), (photography equipment:1.4), "
            "(studio equipment:1.3), (lighting equipment:1.3), props"
        ),
    },
    # Titjob: full vocabulary rewrite — POV close-up, explicit breast squeeze
    "titjob": {
        "pos": (
            "(paizuri:1.4), (titjob:1.3), (cock between breasts:1.3), "
            "hands pressing breasts together around cock, cock tip above cleavage, "
            "(pov shot from above:1.2), breast squeeze, close up of breasts, "
            "large breasts wrap around cock, looking up at viewer"
        ),
        "neg": (
            "vaginal, anal, penetration, fingering, "
            "full body, (standing:1.2), (sitting alone:1.2), no cock visible"
        ),
    },
    # Creampie: excellent — add breast size anchor to prevent shrink
    "creampie": {
        "pos": (
            "creampie, (cum dripping from pussy:1.3), cum inside, "
            "afterglow, lying on back, (legs spread wide:1.2), close-up of pussy, "
            "(large natural breasts:1.2) in frame, breast ptosis"
        ),
        "neg": "anal creampie, double penetration, fingering, belly button piercing",
    },
    # Facial: locked S+ — minimal change, just reinforce character
    "facial": {
        "pos": (
            "(facial:1.3), (cum on face:1.3), (cum on breasts:1.2), "
            "kneeling, looking at viewer, (open mouth:1.1), tongue out, ahegao, "
            "satisfied expression, large natural breasts, breast ptosis"
        ),
        "neg": "vaginal, anal, penetration, belly button piercing",
    },
}


# ── Generation Run builder ────────────────────────────────────────────────────
def make_run(
    act: str,
    seed: int,
    session_name: str = "",
    sweep_batch_id: str = "",
) -> GenerationRun:
    """One Generation Run for an act/seed. Prompt text is built once here."""
    act_data = ACT_PROMPTS[act]
    recipe = PromptRecipe(
        quality=QUALITY,
        subject=CHARACTER,
        act=act_data["pos"],
        camera=CAMERA,
        negatives=[NEG_BASE, act_data["neg"]],
    )
    positive, negative = recipe.render()
    seed_obj = screening(seed)
    metadata = {
        "act": act,
        "prompt_parts": recipe.parts_dict(),
        "seed_role": seed_obj.role,
    }
    if sweep_batch_id:
        metadata.update(sweep_id="act_sweep", sweep_batch_id=sweep_batch_id)
    return GenerationRun(
        run_name=f"{act}_s{seed_obj.value}",
        checkpoint_path=CKPT,
        positive_prompt=positive,
        negative_prompt=negative,
        seed=seed_obj.value,
        steps=STEPS,
        cfg=CFG,
        sampler=SAMPLER,
        scheduler=SCHEDULER,
        width=SIZE[0],
        height=SIZE[1],
        output_prefix=f"act_sweep/{act}_s{seed_obj.value}",
        loras=[
            {"name": lo[0], "weight_model": lo[1], "weight_clip": lo[2]}
            for lo in LORAS_ALWAYS + ACT_LORAS[act]
        ],
        session_name=session_name,
        metadata=metadata,
    )


def build_workflow(act: str, seed: int) -> dict:
    """API-format graph for an act/seed. Kept for dry-run parity and callers."""
    return build_graph(make_run(act, seed))


def wait_for_comfy(timeout=120):
    print("Waiting for ComfyUI...", end="", flush=True)
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"{COMFY_URL}/system_stats", timeout=3)
            print(" ready.")
            return True
        except Exception:
            print(".", end="", flush=True)
            time.sleep(3)
    print(" TIMEOUT — is ComfyUI running?")
    return False


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_review_response(raw: str) -> tuple[str | None, str]:
    """Parse `LABEL | optional observation`; blank means the act was skipped."""
    value = raw.strip()
    if not value:
        return None, ""
    label, separator, note = value.partition("|")
    label = label.strip().upper()
    if label not in _ACT_SWEEP_ACTIONS:
        raise ValueError("enter S+, B+, B, F, or press Enter to skip")
    return label, note.strip() if separator else ""


def _act_batch_record(
    *,
    batch_id: str,
    acts: list[str],
    seeds: list[int],
    results: list[dict],
    session_name: str,
    round_num: int | None = None,
    reviews: dict[str, tuple[str, str]] | None = None,
    reviewer: str | None = None,
) -> SweepBatchRecord:
    review_rows = reviews or {}
    completed = sum(
        row.get("status") == "completed" and bool(row.get("output_path"))
        for row in results
    )
    runs = tuple(
        SweepBatchRun(
            run_id=int(row["run_id"]),
            label=str(row["act"]),
            run_name=str(row["run_name"]),
            seed=int(row["seed"]),
            status=str(row.get("status") or "unknown"),
            prompt_id=row.get("prompt_id"),
            output_path=row.get("output_path"),
            workflow_path=row.get("workflow_path"),
            review_label=review_rows.get(str(row["act"]), (None, ""))[0],
            observation=review_rows.get(str(row["act"]), (None, ""))[1],
            proposed_action=_ACT_SWEEP_ACTIONS.get(
                review_rows.get(str(row["act"]), (None, ""))[0], ""
            ),
        )
        for row in results
    )
    reviewed = sum(run.review_label is not None for run in runs)
    scope_parts = [
        f"{len(acts)} acts × {len(seeds)} seeds = {len(acts) * len(seeds)} planned runs",
        f"{len(results)} Miga rows; {completed} completed with output",
        f"checkpoint `{CKPT}`",
        f"{SIZE[0]}×{SIZE[1]}, {STEPS} steps, CFG {CFG}, {SAMPLER}/{SCHEDULER}",
        "prompt and LoRA details are authoritative in the linked Miga rows",
    ]
    if session_name:
        scope_parts.append(f"session `{session_name}`")
    if round_num is not None:
        scope_parts.append(f"iteration round {round_num}")
    if reviews:
        readout = "; ".join(
            f"{run.label}={run.review_label}"
            + (f" ({run.observation})" if run.observation else "")
            for run in runs
            if run.review_label
        ) or "No categorical reviews recorded."
        disposition = (
            f"categorical feedback recorded for {reviewed}/{len(runs)} available rows; "
            "proposed loop actions are listed per run; finding synthesis pending"
        )
        next_slice = (
            "Apply any proposed prompt or weight edits manually, record the edit, then run a new batch; "
            "the S+/B+/B/F labels are not numeric Score Evidence."
        )
        evaluator = f"interactive reviewer `{reviewer or 'unknown'}` at {_utc_stamp()}"
    else:
        readout = "Generation only; categorical review is pending."
        disposition = "review_pending; no finding promoted from generation alone"
        next_slice = "Review the listed outputs by Miga run ID and record categorical label plus a short observation before synthesis."
        evaluator = "none recorded; visual review pending"
    if reviewed < len(runs):
        next_slice += " Rows without labels remain unreviewed."
    return SweepBatchRecord(
        sweep_id="act_sweep",
        batch_id=batch_id,
        question="How do the selected act prompts render on the fixed PMP6_PR23_merge35 stack?",
        scope="; ".join(scope_parts),
        runs=runs,
        evaluator=evaluator,
        rubric=(
            f"{_ACT_SWEEP_RUBRIC}: S+ lock, B+ keep, B adjust, F rewrite; "
            "categorical operational feedback only, no numeric mapping"
        ),
        readout=readout,
        claim_and_limits=(
            "Generation and categorical act feedback are not a reusable keeper claim; "
            "the review is limited to these exact run IDs, prompt locks, and seeds."
        ),
        confidence=(
            "insufficient for a general act-quality claim; this loop uses one screening seed per round "
            "and has no cross-seed evaluator agreement"
        ),
        disposition=disposition,
        consolidated_into="none; wait for a synthesized comparison before updating a cookbook or findings log",
        next_slice=next_slice,
    )


def run_sweep(
    acts: list[str],
    seeds: list[int],
    dry_run=False,
    session_name: str = "",
    *,
    record_miga: bool = False,
):
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    batch_id = "act_sweep_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    batch_session = session_name or batch_id

    if not dry_run and not wait_for_comfy():
        sys.exit(1)

    results = []
    total = len(acts) * len(seeds)
    n = 0

    def _one(runs: GenerationRuns | None, act: str, seed: int) -> dict | None:
        run = make_run(
            act,
            seed,
            session_name=batch_session,
            sweep_batch_id=batch_id,
        )
        print(f"\n[{n}/{total}] Queuing: {run.run_name}")
        wf = build_graph(run)
        wf_path = OUT_DIR / f"{run.run_name}.workflow.json"
        wf_path.write_text(json.dumps(wf, indent=2))
        if runs is None:
            print(f"  [DRY] Workflow saved -> {wf_path}")
            return None
        handle = runs.submit(run)
        row = runs.record(handle.run_id)
        if handle.prompt_id is None:
            print("  SKIPPED — queue failed")
        else:
            print(f"  Queued prompt_id={handle.prompt_id}", end="", flush=True)
            result = runs.wait(handle)
            print(" OK" if result.ok else f" FAIL ({result.error or 'timeout'})")
            row = runs.record(handle.run_id)
        return {
            "run_id": handle.run_id,
            "run_name": run.run_name,
            "batch_id": batch_id,
            "act": act,
            "seed": seed,
            "ok": row.get("status") == "completed" and bool(row.get("output_path")),
            "status": row.get("status"),
            "prompt_id": handle.prompt_id,
            "output_path": row.get("output_path"),
            "workflow_path": str(wf_path.resolve()),
        }

    if dry_run:
        for act in acts:
            for seed in seeds:
                n += 1
                _one(None, act, seed)
    else:
        with GenerationRuns(HttpComfyClient(), record_miga=record_miga) as runs:
            for act in acts:
                for seed in seeds:
                    n += 1
                    row = _one(runs, act, seed)
                    if row is not None:
                        results.append(row)
        if results:
            batch_path = _BATCH_ROOT / f"BATCH_{batch_id}.md"
            write_sweep_batch(
                batch_path,
                _act_batch_record(
                    batch_id=batch_id,
                    acts=acts,
                    seeds=seeds,
                    results=results,
                    session_name=batch_session,
                ),
            )
            for row in results:
                row["batch_record_path"] = str(batch_path)
            print(f"[batch record] {batch_path}")
        try:
            import pipeline as _pl

            _pl.run(session=batch_session)
        except Exception as _e:
            print(f"[pipeline] skipped: {_e}")

    return results


# ── Iterative loop (review + update) ─────────────────────────────────────────
def iterate(acts, seeds, max_rounds=3, session_name: str = ""):
    """Run one screening seed per act, persist categorical review, and shortlist."""
    round_num = 0
    while round_num < max_rounds:
        round_num += 1
        print(f"\n{'=' * 60}\nROUND {round_num}\n{'=' * 60}")
        batch_results = run_sweep(acts, seeds[:1], session_name=session_name)
        if not batch_results:
            print("No run rows were returned; stopping without recording review labels.")
            break

        review_rows = {}
        reviewable = [row for row in batch_results if row.get("ok") and row.get("output_path")]
        print("\nReview exact outputs listed in the batch record.")
        print("Enter S+ (lock), B+ (keep), B (propose adjust), F (propose rewrite); blank skips.")
        for row in reviewable:
            while True:
                try:
                    parsed = parse_review_response(input(f"  {row['act']} (Miga {row['run_id']}): "))
                    break
                except ValueError as exc:
                    print(f"  {exc}")
            if parsed is not None:
                review_rows[str(row["act"])] = parsed

        record_path = batch_results[0].get("batch_record_path")
        if record_path:
            record = _act_batch_record(
                batch_id=batch_results[0]["batch_id"],
                acts=acts,
                seeds=seeds[:1],
                results=batch_results,
                session_name=session_name or batch_results[0]["batch_id"],
                round_num=round_num,
                reviews=review_rows,
                reviewer=getpass.getuser(),
            )
            write_sweep_batch(Path(record_path), record)
            print(f"[review record] {record_path}")

        adjustments = {}
        for row in reviewable:
            act = str(row["act"])
            score = review_rows.get(act, (None, ""))[0]
            if score in ("S+", "B+"):
                print(f"  -> {act}: {score} recorded; omitted from later rounds")
                adjustments[act] = "locked"
            elif score == "B":
                print(f"  -> {act}: proposed weight edit recorded; apply manually before next batch")
                adjustments[act] = "adjust"
            elif score == "F":
                print(f"  -> {act}: proposed rewrite recorded; edit ACT_PROMPTS manually before next batch")
                adjustments[act] = "rewrite"

        locked = [a for a, s in adjustments.items() if s == "locked"]
        remaining = [a for a in acts if a not in locked]

        if not remaining:
            print("\nAll acts locked. Done.")
            break
        acts = remaining

    print(f"\nIteration complete after {round_num} round(s).")


# ── CLI ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--acts",
        nargs="+",
        default=list(ACT_PROMPTS.keys()),
        choices=list(ACT_PROMPTS.keys()),
    )
    parser.add_argument("--seeds", nargs="+", type=int, default=BASE_SEEDS)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Save workflows without submitting to ComfyUI",
    )
    parser.add_argument(
        "--iterate", action="store_true", help="Run review + shortlist loop (edits remain manual)"
    )
    parser.add_argument(
        "--session", default="", help="Session name tag stored in miga.db"
    )
    parser.add_argument(
        "--miga",
        action="store_true",
        help="Persist generation_runs to miga.db (default: off)",
    )
    args = parser.parse_args()

    if args.iterate:
        iterate(args.acts, args.seeds, session_name=args.session)
    else:
        results = run_sweep(
            args.acts,
            args.seeds,
            dry_run=args.dry_run,
            session_name=args.session,
            record_miga=args.miga,
        )
        passed = sum(1 for r in results if r["ok"])
        print(f"\nDone: {passed}/{len(results)} completed. Outputs -> {OUT_DIR}")
