#!/usr/bin/env python3
"""Kay IL realism seats × better_cum across POV / act cameras.

Seats that graded detailed on the fluid dial:
  - unnamedixlRealisticModel_v7
  - perfectionRealisticILXL_60

Arms: baseline (no LoRA) vs better_cum @0.5 — same lean Kay lock, soft placement.
subtle stays off IL (poison risk from prior dial).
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
OUT_ROOT = "NSFW/kay_il_pov_act"
SEED = 918273
LORA = r"Pony\fluid\better_cum_pony.safetensors"
LORA_W = 0.5

KAY = (
    "masterpiece, best quality, photographic, adult blonde woman, "
    "long blonde hair, large natural breasts, teardrop hang, "
    "photogenic, clean-girl makeup, glossy lips"
)
NEG = (
    "worst quality, anime, cartoon, thick thighs, pear shaped, implants, fake breasts, "
    "watermark, text, logo, heavy makeup, pageant makeup, outdoor"
)

CKPTS = [
    {
        "id": "unnamed_il",
        "ckpt": r"Illustrious\unnamedixlRealisticModel_v7.safetensors",
        "file_tag": "unnamedixlRealisticModel_v7",
        "steps": 30,
        "cfg": 5.0,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
    },
    {
        "id": "perfection_ilxl",
        "ckpt": r"SDXL\perfectionRealisticILXL_60.safetensors",
        "file_tag": "perfectionRealisticILXL_60",
        "steps": 30,
        "cfg": 5.0,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
    },
]

ARMS = [
    ("baseline", None),
    ("better_cum", LORA_W),
]

# Pose / act + one soft placement — no heavy-cum pile.
SCENES = [
    (
        "kneel_look_up",
        "nude, on her knees, looking up at viewer, pov, bedroom, cum on face",
    ),
    (
        "missionary_pov",
        "nude, on her back, missionary, legs open, looking at viewer, "
        "pov from above, bedroom, cum on breasts",
    ),
    (
        "cowgirl_pov_up",
        "nude, cowgirl, straddling viewer, looking down at viewer, "
        "pov from below, bedroom, cum on face",
    ),
    (
        "doggy_lookback",
        "nude, doggystyle, on all fours, looking back at viewer, "
        "pov from behind, bedroom, cum on back",
    ),
    (
        "bj_pov",
        "nude, on her knees, fellatio, looking up at viewer, "
        "pov, bedroom, cum on lips, cum on face",
    ),
    (
        "standing_close",
        "nude, standing close to viewer, looking at viewer, "
        "pov, bedroom, cum on chest",
    ),
    (
        "spoon_side",
        "nude, lying on side, spooning, looking back at viewer, "
        "pov from behind, bedroom, cum on hip",
    ),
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


def build_graph(ckpt: dict, strength: float | None, pos: str, prefix: str) -> dict:
    nodes: dict = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt["ckpt"]}},
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": 896, "height": 1152, "batch_size": 1},
        },
    }
    model_ref: list = ["1", 0]
    clip_ref: list = ["1", 1]
    if strength is not None:
        nodes["10"] = {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": LORA,
                "strength_model": float(strength),
                "strength_clip": float(strength),
                "model": model_ref,
                "clip": clip_ref,
            },
        }
        model_ref = ["10", 0]
        clip_ref = ["10", 1]
    nodes["3"] = {"class_type": "CLIPTextEncode", "inputs": {"text": pos, "clip": clip_ref}}
    nodes["4"] = {"class_type": "CLIPTextEncode", "inputs": {"text": NEG, "clip": clip_ref}}
    nodes["6"] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": SEED,
            "steps": ckpt["steps"],
            "cfg": ckpt["cfg"],
            "sampler_name": ckpt["sampler"],
            "scheduler": ckpt["scheduler"],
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

    board = "il_pov_act_s918273"
    n = len(CKPTS) * len(ARMS) * len(SCENES)
    print(f"IL POV/act sweep board={board} jobs={n} seed={SEED}")
    jobs: list[dict] = []
    for ckpt in CKPTS:
        for arm_id, strength in ARMS:
            for scene_id, scene_pos in SCENES:
                pos = f"{KAY}, {scene_pos}"
                prefix = (
                    f"{OUT_ROOT}/{board}/{ckpt['id']}/{arm_id}/{scene_id}/"
                    f"{slugify(ckpt['file_tag'])}__kay_{arm_id}_{scene_id}_s{SEED}"
                )
                jobs.append(
                    {
                        "id": f"{ckpt['id']}/{arm_id}/{scene_id}",
                        "ckpt": ckpt["ckpt"],
                        "lora": LORA if strength is not None else "none",
                        "strength": strength,
                        "seed": SEED,
                        "sampler": f"{ckpt['sampler']}/{ckpt['scheduler']}",
                        "steps": ckpt["steps"],
                        "cfg": ckpt["cfg"],
                        "prefix": prefix,
                        "positive": pos,
                        "negative": NEG,
                    }
                )
                print(f"  {ckpt['id']:16} {arm_id:12} {scene_id:16} w={strength}")
                if args.dry_run or args.write_prompts_only:
                    continue
                resp = http_json(
                    "POST",
                    f"{COMFY}/prompt",
                    {
                        "prompt": build_graph(ckpt, strength, pos, prefix),
                        "client_id": "kay-il-pov-act",
                    },
                )
                print(f"    -> {resp.get('prompt_id')}")
                time.sleep(0.1)

    log_path = write_board_log(
        board_dir(OUT_ROOT, board),
        title=f"Kay IL POV/Act Sweep — {board}",
        meta={
            "board": board,
            "out": f"{OUT_ROOT}/{board}",
            "seed": SEED,
            "loras": "baseline | better_cum@0.5 (subtle off IL)",
            "scenes": len(SCENES),
            "ckpts": [c["id"] for c in CKPTS],
            "jobs": n,
            "script": Path(__file__).name,
            "note": "Grade hang + fluid placement + act coherence per seat",
        },
        jobs=jobs,
    )
    print(f"Wrote prompt log: {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
