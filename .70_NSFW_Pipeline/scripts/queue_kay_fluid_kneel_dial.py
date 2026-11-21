#!/usr/bin/env python3
"""Kay lean kneel · same prompt · all fluid LoRAs (dialed amount + weight).

Shared prompt (no heavy / no trigger pile):
  ... nude, on her knees, looking up at viewer, pov, bedroom, cum on face
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from pathlib import Path

from board_prompt_log import board_dir, write_board_log

COMFY = "http://127.0.0.1:8188"
OUT_ROOT = "NSFW/kay_fluid_kneel_dial"
SEED = 918273

POS = (
    "score_9, score_8_up, source_real, realistic photo, adult blonde woman, "
    "long blonde hair, large natural breasts, teardrop hang, "
    "photogenic, clean-girl makeup, glossy lips, "
    "nude, on her knees, looking up at viewer, pov, bedroom, cum on face"
)
NEG = (
    "anime, cartoon, 3d render, thick thighs, pear shaped, implants, fake breasts, "
    "watermark, text, logo, heavy makeup, pageant makeup"
)

CKPT = {
    "id": "crp_v18",
    "ckpt": r"Pony\cyberrealisticPony_v180Coreshift_pruned_fp16.safetensors",
    "file_tag": "cyberrealisticPony_v180Coreshift",
    "steps": 30,
    "cfg": 5.5,
    "sampler": "euler_ancestral",
    "scheduler": "normal",
}

# Same prompt for every LoRA; two dial weights
WEIGHTS = [0.4, 0.6]
# PM V2/V3 + realcum parked in Pony/fluid/Park_Dead/
FLUID = [
    ("baseline", None),
    ("better_cum", r"Pony\fluid\better_cum_pony.safetensors"),
    ("bukkake", r"Pony\fluid\bukkake_excessive_cum_pony.safetensors"),
    ("subtle_cum", r"Pony\fluid\subtle-cum-xl3.safetensors"),
]


def http_json(method: str, url: str, payload: dict | None = None) -> dict:
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def slugify(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_")[:55]


def build_graph(lora: str | None, strength: float | None, prefix: str) -> dict:
    nodes: dict = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": CKPT["ckpt"]}},
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": 896, "height": 1152, "batch_size": 1},
        },
    }
    model_ref: list = ["1", 0]
    clip_ref: list = ["1", 1]
    if lora:
        nodes["10"] = {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": lora,
                "strength_model": float(strength),
                "strength_clip": float(strength),
                "model": model_ref,
                "clip": clip_ref,
            },
        }
        model_ref = ["10", 0]
        clip_ref = ["10", 1]
    nodes["3"] = {"class_type": "CLIPTextEncode", "inputs": {"text": POS, "clip": clip_ref}}
    nodes["4"] = {"class_type": "CLIPTextEncode", "inputs": {"text": NEG, "clip": clip_ref}}
    nodes["6"] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": SEED,
            "steps": CKPT["steps"],
            "cfg": CKPT["cfg"],
            "sampler_name": CKPT["sampler"],
            "scheduler": CKPT["scheduler"],
            "denoise": 1.0,
            "model": model_ref,
            "positive": ["3", 0],
            "negative": ["4", 0],
            "latent_image": ["5", 0],
        },
    }
    nodes["7"] = {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["1", 2]}}
    nodes["8"] = {"class_type": "SaveImage", "inputs": {"images": ["7", 0], "filename_prefix": prefix}}
    return nodes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--write-prompts-only", action="store_true")
    args = ap.parse_args()

    board = "kneel_same_prompt_s918273"
    jobs: list[dict] = []
    print(f"Fluid kneel dial board={board} seed={SEED} prompt=shared kneel + cum on face")

    # one shared baseline
    arms: list[tuple[str, str | None, float | None]] = [("baseline", None, None)]
    for fluid_id, path in FLUID:
        if path is None:
            continue
        for w in WEIGHTS:
            arms.append((f"{fluid_id}_w{int(w*100):02d}", path, w))

    for arm_id, lora, strength in arms:
        prefix = (
            f"{OUT_ROOT}/{board}/{arm_id}/"
            f"{slugify(CKPT['file_tag'])}__kay_{arm_id}_s{SEED}"
        )
        jobs.append(
            {
                "id": arm_id,
                "ckpt": CKPT["ckpt"],
                "lora": lora or "none",
                "strength": strength,
                "seed": SEED,
                "sampler": f"{CKPT['sampler']}/{CKPT['scheduler']}",
                "steps": CKPT["steps"],
                "cfg": CKPT["cfg"],
                "prefix": prefix,
                "positive": POS,
                "negative": NEG,
            }
        )
        print(f"  {arm_id:22} w={strength}")
        if args.dry_run or args.write_prompts_only:
            continue
        resp = http_json(
            "POST",
            f"{COMFY}/prompt",
            {"prompt": build_graph(lora, strength, prefix), "client_id": "kay-fluid-kneel-dial"},
        )
        print(f"    -> {resp.get('prompt_id')}")
        time.sleep(0.1)

    log_path = write_board_log(
        board_dir(OUT_ROOT, board),
        title=f"Kay Fluid Kneel Dial — {board}",
        meta={
            "board": board,
            "out": f"{OUT_ROOT}/{board}",
            "seed": SEED,
            "checkpoint": CKPT["id"],
            "note": "same lean kneel prompt for all LoRAs; cum on face (not heavy); weights 0.4/0.6",
            "script": Path(__file__).name,
        },
        jobs=jobs,
    )
    print(f"Wrote prompt log: {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
