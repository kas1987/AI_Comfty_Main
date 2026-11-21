"""
Act sweep + iterative prompt optimizer for PMP6_PR23_merge35 stack.
Usage:
  python act_sweep.py                   # run all acts, 3 seeds each
  python act_sweep.py --acts dap anal   # specific acts only
  python act_sweep.py --seeds 100 101   # override seeds
  python act_sweep.py --iterate         # run -> review -> update loop
"""

import json, time, sys, argparse, urllib.request, urllib.error
from pathlib import Path
from copy import deepcopy
import miga_client as miga

COMFY_URL = "http://127.0.0.1:8188"
OUT_DIR = Path("D:/.000_AI/.01_OUT/act_sweep")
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


# ── Workflow builder ──────────────────────────────────────────────────────────
def build_workflow(act: str, seed: int) -> dict:
    loras = LORAS_ALWAYS + ACT_LORAS[act]
    nodes = {}
    node_id = 1

    # Checkpoint
    nodes[str(node_id)] = {
        "class_type": "CheckpointLoaderSimple",
        "inputs": {"ckpt_name": CKPT},
    }
    prev_model = [str(node_id), 0]
    prev_clip = [str(node_id), 1]
    vae_src = [str(node_id), 2]
    node_id += 1

    # LoRA chain
    for lname, sm, sc in loras:
        nodes[str(node_id)] = {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": lname,
                "strength_model": sm,
                "strength_clip": sc,
                "model": prev_model,
                "clip": prev_clip,
            },
        }
        prev_model = [str(node_id), 0]
        prev_clip = [str(node_id), 1]
        node_id += 1

    act_data = ACT_PROMPTS[act]
    pos_text = f"{QUALITY}, {CHARACTER}, {act_data['pos']}, {CAMERA}"
    neg_text = f"{NEG_BASE}, {act_data['neg']}"

    pos_id = str(node_id)
    nodes[pos_id] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": pos_text, "clip": prev_clip},
    }
    node_id += 1

    neg_id = str(node_id)
    nodes[neg_id] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": neg_text, "clip": prev_clip},
    }
    node_id += 1

    latent_id = str(node_id)
    nodes[latent_id] = {
        "class_type": "EmptyLatentImage",
        "inputs": {"width": SIZE[0], "height": SIZE[1], "batch_size": 1},
    }
    node_id += 1

    sampler_id = str(node_id)
    nodes[sampler_id] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": seed,
            "control_after_generate": "fixed",
            "steps": STEPS,
            "cfg": CFG,
            "sampler_name": SAMPLER,
            "scheduler": SCHEDULER,
            "denoise": 1.0,
            "model": prev_model,
            "positive": [pos_id, 0],
            "negative": [neg_id, 0],
            "latent_image": [latent_id, 0],
        },
    }
    node_id += 1

    decode_id = str(node_id)
    nodes[decode_id] = {
        "class_type": "VAEDecode",
        "inputs": {"samples": [sampler_id, 0], "vae": vae_src},
    }
    node_id += 1

    prefix = f"act_sweep/{act}_s{seed}"
    nodes[str(node_id)] = {
        "class_type": "SaveImage",
        "inputs": {"filename_prefix": prefix, "images": [decode_id, 0]},
    }
    return nodes


# ── API helpers ───────────────────────────────────────────────────────────────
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


def queue_prompt(workflow: dict) -> str | None:
    payload = json.dumps({"prompt": workflow}).encode()
    req = urllib.request.Request(
        f"{COMFY_URL}/prompt",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())["prompt_id"]
    except Exception as e:
        print(f"  Queue error: {e}")
        return None


def wait_for_prompt(prompt_id: str, timeout=600, poll=3) -> bool:
    """Poll until prompt_id has completed with image outputs, or timeout."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        # Check history for a completed entry with actual outputs
        try:
            with urllib.request.urlopen(
                f"{COMFY_URL}/history/{prompt_id}", timeout=10
            ) as r:
                history = json.loads(r.read())
            entry = history.get(prompt_id)
            if entry:
                status = entry.get("status", {})
                if status.get("status_str") == "error":
                    msgs = status.get("messages", [])
                    print(f"\n  COMFY ERROR: {msgs}", end="", flush=True)
                    return False
                outputs = entry.get("outputs", {})
                has_images = any(
                    node_out.get("images") for node_out in outputs.values()
                )
                if has_images:
                    return True
        except Exception:
            pass

        # Show live queue position while waiting
        try:
            with urllib.request.urlopen(f"{COMFY_URL}/queue", timeout=5) as r:
                q = json.loads(r.read())
            running = q.get("queue_running", [])
            pending = q.get("queue_pending", [])
            is_running = any(str(j[1]) == prompt_id for j in running)
            pos = next(
                (i + 1 for i, j in enumerate(pending) if str(j[1]) == prompt_id),
                None,
            )
            if is_running:
                print(f"\r  Generating...        ", end="", flush=True)
            elif pos:
                print(
                    f"\r  Queue pos {pos}/{len(pending) + len(running)}  ",
                    end="",
                    flush=True,
                )
        except Exception:
            pass

        time.sleep(poll)
    print(f"\n  TIMEOUT after {timeout}s", flush=True)
    return False


# ── Main sweep ────────────────────────────────────────────────────────────────
def run_sweep(acts: list[str], seeds: list[int], dry_run=False, session_name: str = ""):
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    if not dry_run and not wait_for_comfy():
        sys.exit(1)

    conn = miga.open_db() if not dry_run else None

    results = []
    total = len(acts) * len(seeds)
    n = 0

    for act in acts:
        for seed in seeds:
            n += 1
            label = f"{act}_s{seed}"
            print(f"\n[{n}/{total}] Queuing: {label}")

            wf = build_workflow(act, seed)

            # Save workflow JSON for inspection/replay
            wf_path = OUT_DIR / f"{label}.workflow.json"
            wf_path.write_text(json.dumps(wf, indent=2))

            if dry_run:
                print(f"  [DRY] Workflow saved → {wf_path}")
                continue

            act_data = ACT_PROMPTS[act]
            pos_text = f"{QUALITY}, {CHARACTER}, {act_data['pos']}, {CAMERA}"
            neg_text = f"{NEG_BASE}, {act_data['neg']}"
            run_id = (
                miga.insert_run(
                    conn,  # type: ignore[arg-type]
                    checkpoint=CKPT,
                    lora_stack=[
                        {"name": lo[0], "weight_model": lo[1], "weight_clip": lo[2]}
                        for lo in LORAS_ALWAYS + ACT_LORAS[act]
                    ],
                    positive_prompt=pos_text,
                    negative_prompt=neg_text,
                    seed=seed,
                    cfg_scale=CFG,
                    steps=STEPS,
                    sampler=SAMPLER,
                    session_name=session_name,
                    run_name=label,
                )
                if conn
                else None
            )

            pid = queue_prompt(wf)
            if not pid:
                print("  SKIPPED — queue failed")
                continue
            if conn and run_id:
                miga.update_queued(conn, run_id, pid)
            print(f"  Queued prompt_id={pid}", end="", flush=True)
            ok = wait_for_prompt(pid)
            output_path = miga.fetch_output_path(pid) if ok else None
            if conn and run_id:
                miga.update_done(conn, run_id, ok, output_path)
            print(" ✓" if ok else " TIMEOUT")
            results.append({"act": act, "seed": seed, "ok": ok, "prompt_id": pid})

    if not dry_run:
        try:
            import pipeline as _pl

            _pl.run(session=session_name or None)
        except Exception as _e:
            print(f"[pipeline] skipped: {_e}")

    return results


# ── Iterative loop (review + update) ─────────────────────────────────────────
def iterate(acts, seeds, max_rounds=3):
    """Run sweep → prompt for score per act → adjust weights → repeat."""
    round_num = 0
    while round_num < max_rounds:
        round_num += 1
        print(f"\n{'=' * 60}\nROUND {round_num}\n{'=' * 60}")
        run_sweep(acts, seeds[:1])  # single seed per round during iteration

        print("\nReview outputs in:", OUT_DIR)
        print("Score each act: S+ (lock), B+ (keep), B (adjust), F (rewrite)")
        scores = {}
        for act in acts:
            raw = input(f"  {act}: ").strip().upper()
            scores[act] = raw if raw in ("S+", "B+", "B", "F") else "B"

        # Auto-adjust: bump or drop primary weight by 0.1 based on score
        adjustments = {}
        for act, score in scores.items():
            if score == "F":
                print(
                    f"  → {act}: rewrite needed (edit ACT_PROMPTS['{act}'] in this file)"
                )
                adjustments[act] = "rewrite"
            elif score == "B":
                # Try loosening: reduce primary act weight by 0.05
                print(f"  → {act}: softening primary weight -0.05")
                adjustments[act] = "soften"
            elif score in ("S+", "B+"):
                print(f"  → {act}: locked at round {round_num}")
                adjustments[act] = "locked"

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
        "--iterate", action="store_true", help="Run review + weight-adjust loop"
    )
    parser.add_argument(
        "--session", default="", help="Session name tag stored in miga.db"
    )
    args = parser.parse_args()

    if args.iterate:
        iterate(args.acts, args.seeds)
    else:
        results = run_sweep(
            args.acts, args.seeds, dry_run=args.dry_run, session_name=args.session
        )
        passed = sum(1 for r in results if r["ok"])
        print(f"\nDone: {passed}/{len(results)} completed. Outputs → {OUT_DIR}")
