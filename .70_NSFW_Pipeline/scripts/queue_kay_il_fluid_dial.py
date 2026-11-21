#!/usr/bin/env python3
"""Kay lean kneel fluid dial on IL seats — better_cum only (subtle banned on ILXL)."""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from pathlib import Path

from board_prompt_log import board_dir, write_board_log

COMFY = "http://127.0.0.1:8188"
OUT_ROOT = "NSFW/kay_il_fluid_dial"
SEED = 918273
LORA = r"Pony\fluid\better_cum_pony.safetensors"

POS = (
    "masterpiece, best quality, photographic, adult blonde woman, "
    "long blonde hair, large natural breasts, teardrop hang, "
    "photogenic, clean-girl makeup, glossy lips, "
    "nude, on her knees, looking up at viewer, pov, bedroom, cum on face"
)
NEG = (
    "worst quality, anime, cartoon, thick thighs, pear shaped, implants, fake breasts, "
    "watermark, text, logo, heavy makeup, pageant makeup"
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
    ("better_cum_w40", 0.4),
    ("better_cum_w50", 0.5),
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


def build_graph(ckpt: dict, strength: float | None, prefix: str) -> dict:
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
    nodes["3"] = {"class_type": "CLIPTextEncode", "inputs": {"text": POS, "clip": clip_ref}}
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

    board = "il_better_cum_kneel_s918273"
    jobs: list[dict] = []
    print(f"IL fluid dial board={board} jobs={len(CKPTS)*len(ARMS)}")
    for ckpt in CKPTS:
        for arm_id, strength in ARMS:
            prefix = (
                f"{OUT_ROOT}/{board}/{ckpt['id']}/{arm_id}/"
                f"{slugify(ckpt['file_tag'])}__kay_{arm_id}_s{SEED}"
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
                    "positive": POS,
                    "negative": NEG,
                }
            )
            print(f"  {ckpt['id']:16} {arm_id:16} w={strength}")
            if args.dry_run or args.write_prompts_only:
                continue
            resp = http_json(
                "POST",
                f"{COMFY}/prompt",
                {
                    "prompt": build_graph(ckpt, strength, prefix),
                    "client_id": "kay-il-fluid-dial",
                },
            )
            print(f"    -> {resp.get('prompt_id')}")
            time.sleep(0.1)

    log_path = write_board_log(
        board_dir(OUT_ROOT, board),
        title=f"Kay IL Fluid Dial — {board}",
        meta={
            "board": board,
            "out": f"{OUT_ROOT}/{board}",
            "seed": SEED,
            "note": "better_cum only; subtle banned on ILXL; lean kneel + cum on face",
            "script": Path(__file__).name,
        },
        jobs=jobs,
    )
    print(f"Wrote prompt log: {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
