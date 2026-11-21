#!/usr/bin/env python3
"""Bukkake LoRA strength ladder on BSY / CRP v17 / Pony Ultra.

Uses cookbook/author settings per seat. Trimmed Kay kneel POV — no cum words
in pos/neg (fluid should come from the LoRA). Optional trigger arm.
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
OUT_ROOT = "NSFW/kay_bukkake_strength"
SEED = 918273
LORA = r"Pony\fluid\bukkake_excessive_cum_pony.safetensors"

# Lean Kay kneel template — soft amount (not heavy), no trigger pile.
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

CKPTS = [
    {
        "id": "bsy_pony_v4",
        "ckpt": r"Pony\Realism-BSY-Pony-V4-Pro-fp16-c1.safetensors",
        "file_tag": "Realism_BSY_Pony_V4_Pro",
        "steps": 27,
        "cfg": 4.5,
        "sampler": "dpmpp_sde",
        "scheduler": "karras",
        "clip_skip": -2,
        "width": 896,
        "height": 1152,
    },
    {
        "id": "crp_v17",
        "ckpt": r"Pony\cyberrealisticPony_v170.safetensors",
        "file_tag": "cyberrealisticPony_v170",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "clip_skip": None,
        "width": 896,
        "height": 1152,
    },
]

# baseline + lower dial ladder (heavy prompt + high weight was overcooking)
ARMS = [
    ("w0_baseline", None, POS),
    ("w035", 0.35, POS),
    ("w050", 0.5, POS),
    ("w065", 0.65, POS),
    ("w080", 0.8, POS),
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
            "inputs": {"width": ckpt["width"], "height": ckpt["height"], "batch_size": 1},
        },
    }
    model_ref: list = ["1", 0]
    clip_ref: list = ["1", 1]
    if ckpt["clip_skip"] is not None:
        nodes["2"] = {
            "class_type": "CLIPSetLastLayer",
            "inputs": {"clip": clip_ref, "stop_at_clip_layer": ckpt["clip_skip"]},
        }
        clip_ref = ["2", 0]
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

    board = "bukkake_ladder_soft_s918273"
    jobs: list[dict] = []
    print(f"Bukkake strength ladder board={board} seed={SEED} jobs={len(CKPTS)*len(ARMS)}")
    for ckpt in CKPTS:
        for arm_id, strength, pos in ARMS:
            prefix = (
                f"{OUT_ROOT}/{board}/{ckpt['id']}/{arm_id}/"
                f"{slugify(ckpt['file_tag'])}__bukkake_{arm_id}_s{SEED}"
            )
            jobs.append(
                {
                    "id": f"{ckpt['id']}/{arm_id}",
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
            print(
                f"  {ckpt['id']:12} {arm_id:14} "
                f"{ckpt['sampler']}/{ckpt['scheduler']} "
                f"steps={ckpt['steps']} cfg={ckpt['cfg']} clip={ckpt['clip_skip']} w={strength}"
            )
            if args.dry_run or args.write_prompts_only:
                continue
            resp = http_json(
                "POST",
                f"{COMFY}/prompt",
                {
                    "prompt": build_graph(ckpt, strength, pos, prefix),
                    "client_id": "kay-bukkake-strength",
                },
            )
            print(f"    -> {resp.get('prompt_id')}")
            time.sleep(0.1)

    log_path = write_board_log(
        board_dir(OUT_ROOT, board),
        title=f"Kay Bukkake Strength Ladder — {board}",
        meta={
            "board": board,
            "out": f"{OUT_ROOT}/{board}",
            "seed": SEED,
            "lora": LORA,
            "hypothesis": "Prior @0.7 on CRP looked dead; retest strength + seats + optional trigger",
            "script": Path(__file__).name,
        },
        jobs=jobs,
    )
    print(f"Wrote prompt log: {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
