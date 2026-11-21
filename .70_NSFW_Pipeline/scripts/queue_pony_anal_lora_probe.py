#!/usr/bin/env python3
"""Pony anal LoRA probe on the CRP v17 workhorse seat.

Arms: no-LoRA baseline vs each anal LoRA at one strength, same double-anal prompt.
A LoRA arm adds that LoRA's trigger tokens; the baseline has none.
Screening seeds only (918273, 440011).

Usage:
  python queue_pony_anal_lora_probe.py           # print plan (dry run)
  python queue_pony_anal_lora_probe.py --queue   # submit and wait for each run
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.generation_run import GenerationRun, GenerationRuns, HttpComfyClient  # noqa: E402
from comfyui_harness.prompt_recipe import PromptRecipe  # noqa: E402
from comfyui_harness.seed_policy import screening  # noqa: E402

CKPT = r"Pony\cyberrealisticPony_v170.safetensors"
SIZE = (832, 1216)
STEPS = 30
CFG = 5.5
SAMPLER = "euler_ancestral"
SCHEDULER = "normal"
STRENGTH = 0.55
SEEDS = [918273, 440011]
SESSION = "pony_anal_lora_probe_2026-10-13"
OUT_PREFIX = "lora_probe"

QUALITY = "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw"
SUBJECT = "1girl, adult woman, 25, (large natural breasts:1.3), wide hips, (curvy body:1.1)"
ACT = (
    "2boys, mmf threesome, (double anal:1.4), (two penises in anus:1.4), "
    "both shafts stacked in anus, pussy empty, reclining, legs spread, looking at viewer"
)
CAMERA = (
    "photorealistic, raw photo, 50mm lens, amateur aesthetic, "
    "studio lighting, white seamless studio background"
)
NEG = (
    "score_1-6, worst quality, low quality, bad anatomy, extra limbs, bad hands, "
    "extra fingers, (anime:1.3), (cartoon:1.3), (watermark:1.5), (logo:1.4), "
    "(text overlay:1.4), (implants:1.2), (fake breasts:1.2), (outdoor:1.3), (beach:1.2), "
    "phone, camera, tripod, photography equipment, props, "
    "vaginal, vaginal penetration, vaginal sex, double penetration, 1boy"
)

# (arm name, LoRA widget name or None, trigger tokens)
ARMS = [
    ("baseline", None, ""),
    ("double_anal_000018", r"Pony\acts\anal\dap\Double_anal-000018.safetensors", "dap, double anal"),
]


def make_run(arm: str, lora: str | None, trigger: str, seed_value: int) -> GenerationRun:
    act = f"{trigger}, {ACT}" if trigger else ACT
    recipe = PromptRecipe(quality=QUALITY, subject=SUBJECT, act=act, camera=CAMERA, negatives=[NEG])
    positive, negative = recipe.render()
    seed = screening(seed_value)
    loras = [{"name": lora, "weight_model": STRENGTH, "weight_clip": STRENGTH}] if lora else []
    return GenerationRun(
        run_name=f"{arm}_s{seed.value}",
        checkpoint_path=CKPT,
        positive_prompt=positive,
        negative_prompt=negative,
        seed=seed.value,
        steps=STEPS,
        cfg=CFG,
        sampler=SAMPLER,
        scheduler=SCHEDULER,
        width=SIZE[0],
        height=SIZE[1],
        output_prefix=f"{OUT_PREFIX}/{arm}_s{seed.value}",
        loras=loras,
        session_name=SESSION,
        metadata={
            "lora_probe": arm,
            "lora_strength": STRENGTH if lora else None,
            "prompt_parts": recipe.parts_dict(),
            "seed_role": seed.role,
        },
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--queue", action="store_true", help="Submit runs to ComfyUI (default: print plan)")
    args = parser.parse_args()

    runs = [make_run(arm, lora, trigger, seed) for arm, lora, trigger in ARMS for seed in SEEDS]
    for run in runs:
        lora_name = run.loras[0]["name"] if run.loras else "none"
        print(f"{run.run_name:36} lora={lora_name} seed={run.seed} role={run.metadata['seed_role']}")
    print(f"\n{len(runs)} runs | ckpt={CKPT} | {STEPS} steps cfg {CFG} {SAMPLER}/{SCHEDULER} | strength {STRENGTH}")

    if not args.queue:
        print("Dry run: nothing submitted. Pass --queue to submit.")
        return 0

    with GenerationRuns(HttpComfyClient()) as store:
        for run in runs:
            handle = store.submit(run)
            if handle.prompt_id is None:
                print(f"SKIPPED {run.run_name} (queue failed, run_id={handle.run_id})")
                continue
            result = store.wait(handle)
            status = "OK" if result.ok else f"FAIL ({result.error or 'timeout'})"
            print(f"{run.run_name} run_id={handle.run_id} {status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
