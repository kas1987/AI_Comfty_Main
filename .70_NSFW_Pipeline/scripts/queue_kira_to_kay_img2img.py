#!/usr/bin/env python3
"""Img2img ladder: Kira Queen refs → Kay cast. Minimal prompts. Multi-seat.

Copies selected Atlas stills into Comfy input/, queues LoadImage→VAEEncode→KSampler.
Pose/composition come from the source; arms only add Kay deltas.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.generation_run import COMFY_URL, queue_graph
from comfyui_harness.poller import poll

ATLAS_GALLERY = Path(r"D:\.101_Persona_Metadata_Atlas\.01_Active_Atlas_Profiles\kira_queen\media\images")
COMFY_INPUT = Path(r"D:\.000_AI\ComfyUI-Art\input")
OUT_PREFIX_ROOT = "matrix/kira_to_kay_img2img_v2"

SEED = 918273
STEPS = 30

SOURCES = [
    ("standing_hj", "89577944_001_d42f.jpg"),
    ("kneel_oral", "89577944_008_ad9a.jpg"),
    ("titjob_cum", "89577944_016_b231.jpg"),
]

# Minimal ladder — only the Kay delta at each step. Source holds pose/act/wardrobe.
ARMS = [
    {
        "id": "A1_blonde",
        "delta": "long blonde hair",
        "neg": "black hair, dark hair",
    },
    {
        "id": "A2_blonde_american",
        "delta": "american woman, long blonde hair, hazel eyes",
        "neg": "black hair, dark hair, russian woman",
    },
    {
        "id": "A3_teardrop",
        "delta": "american woman, long blonde hair, hazel eyes, (teardrop breasts:1.3)",
        "neg": "black hair, dark hair, russian woman",
    },
    {
        "id": "A4_kay_card",
        "delta": (
            "fair skin, american woman, tall, long blonde hair, hazel eyes, "
            "full natural breasts"
        ),
        "neg": "black hair, dark hair, russian woman",
    },
]

CKPTS = {
    "unnamed_il": {
        "checkpoint": r"Illustrious\unnamedixlRealisticModel_v7.safetensors",
        "quality": "masterpiece, best quality, photographic",
        "cfg": 5.0,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
    },
    "perfection_ilxl": {
        "checkpoint": r"SDXL\perfectionRealisticILXL_60.safetensors",
        "quality": "masterpiece, best quality, photographic",
        "cfg": 5.0,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
    },
    "crp_v18": {
        "checkpoint": r"Pony\cyberrealisticPony_v180Coreshift_pruned_fp16.safetensors",
        "quality": "score_9, score_8_up, score_7_up",
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
    },
}


def stage_inputs() -> dict[str, str]:
    COMFY_INPUT.mkdir(parents=True, exist_ok=True)
    staged: dict[str, str] = {}
    for key, name in SOURCES:
        src = next((p for p in ATLAS_GALLERY.rglob(name) if p.is_file()), None)
        if src is None:
            raise SystemExit(f"Atlas image not found under {ATLAS_GALLERY}: {name}")
        if not src.is_file():
            raise FileNotFoundError(src)
        dest_name = f"kira_to_kay_{key}_{name}"
        shutil.copy2(src, COMFY_INPUT / dest_name)
        staged[key] = dest_name
        print(f"staged {dest_name}", flush=True)
    return staged


def build_img2img_graph(
    *,
    ckpt: dict,
    image_name: str,
    positive: str,
    negative: str,
    denoise: float,
    filename_prefix: str,
) -> dict:
    return {
        "1": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": ckpt["checkpoint"]},
        },
        "2": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": positive, "clip": ["1", 1]},
        },
        "3": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": negative, "clip": ["1", 1]},
        },
        "4": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "5": {
            "class_type": "VAEEncode",
            "inputs": {"pixels": ["4", 0], "vae": ["1", 2]},
        },
        "6": {
            "class_type": "KSampler",
            "inputs": {
                "seed": SEED,
                "control_after_generate": "fixed",
                "steps": STEPS,
                "cfg": ckpt["cfg"],
                "sampler_name": ckpt["sampler"],
                "scheduler": ckpt["scheduler"],
                "denoise": float(denoise),
                "model": ["1", 0],
                "positive": ["2", 0],
                "negative": ["3", 0],
                "latent_image": ["5", 0],
            },
        },
        "7": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["6", 0], "vae": ["1", 2]},
        },
        "8": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": filename_prefix, "images": ["7", 0]},
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--denoise", type=float, default=0.40)
    ap.add_argument(
        "--ckpts",
        nargs="+",
        default=list(CKPTS),
        choices=list(CKPTS),
    )
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--wait", action="store_true")
    ap.add_argument("--print-prompts", action="store_true")
    args = ap.parse_args()

    if args.print_prompts:
        for ckpt_id in args.ckpts:
            q = CKPTS[ckpt_id]["quality"]
            print(f"\n=== {ckpt_id} quality: {q}")
            for arm in ARMS:
                print(f"  {arm['id']} POS: {q}, {arm['delta']}")
                print(f"           NEG: {arm['neg']}")
        return 0

    staged = stage_inputs()
    jobs: list[tuple[str, dict]] = []

    for ckpt_id in args.ckpts:
        ckpt = CKPTS[ckpt_id]
        for src_key, image_name in staged.items():
            for arm in ARMS:
                positive = f"{ckpt['quality']}, {arm['delta']}"
                prefix = (
                    f"{OUT_PREFIX_ROOT}/{ckpt_id}_{src_key}_{arm['id']}"
                    f"_d{args.denoise:.2f}"
                )
                graph = build_img2img_graph(
                    ckpt=ckpt,
                    image_name=image_name,
                    positive=positive,
                    negative=arm["neg"],
                    denoise=args.denoise,
                    filename_prefix=prefix,
                )
                jobs.append((f"{ckpt_id}/{src_key}/{arm['id']}", graph))

    manifest = {
        "version": 2,
        "seed": SEED,
        "denoise": args.denoise,
        "ckpts": args.ckpts,
        "sources": SOURCES,
        "arms": ARMS,
        "jobs": [j[0] for j in jobs],
    }
    out_dir = _PIPELINE / "manual_analysis" / "matrices" / "kira_to_kay_img2img"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "LAST_PLAN.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print(json.dumps({"planned": len(jobs), "denoise": args.denoise, "ckpts": args.ckpts}, indent=2), flush=True)

    if args.dry_run:
        return 0

    # One ckpt at a time so the model stays loaded for its 12-job slice.
    prompt_ids: list[str] = []
    by_ckpt: dict[str, list[tuple[str, dict]]] = {}
    for label, graph in jobs:
        by_ckpt.setdefault(label.split("/")[0], []).append((label, graph))

    for ckpt_id, slice_jobs in by_ckpt.items():
        print(f"=== queue slice {ckpt_id} ({len(slice_jobs)}) ===", flush=True)
        slice_ids: list[str] = []
        for label, graph in slice_jobs:
            pid = queue_graph(graph, client_id="kira_to_kay_img2img")
            slice_ids.append(pid)
            prompt_ids.append(pid)
            print(f"queued {label} -> {pid}", flush=True)
        if args.wait:
            for pid in slice_ids:
                res = poll(pid, timeout_seconds=600, interval_seconds=2.0)
                status = "ok" if res.success else f"FAIL {res.error}"
                print(f"done {pid} {status}", flush=True)
                time.sleep(0.2)

    print(json.dumps({"queued": len(prompt_ids)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
