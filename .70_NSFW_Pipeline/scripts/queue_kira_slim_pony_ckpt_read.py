#!/usr/bin/env python3
"""Kira Queen slim profile checkpoint read across Pony-family checkpoints."""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request

COMFY = "http://127.0.0.1:8188"
OUT_ROOT = "NSFW/kira_slim_pony_ckpt_read"
SEED = 918273
FINALIST_IDS = {"bsy_pony_v4", "crp_v17", "crp_v18"}
FINALIST_SEEDS = [918273, 130100, 42042]

POS = (
    "score_9, score_8_up, source_real, realistic photo, "
    "adult russian woman, long black hair, "
    "large natural breasts, teardrop hang, "
    "black tank top, denim shorts, standing in bedroom"
)
NEG = (
    "anime, cartoon, 3d render, pale skin, wide hips, thick thighs, "
    "implants, fake breasts, watermark, text"
)

CKPTS = [
    {
        "id": "crp_v17",
        "ckpt": r"Pony\cyberrealisticPony_v170.safetensors",
        "file_tag": "cyberrealisticPony_v170",
        "steps": 28,
        "cfg": 6.5,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
        "clip_skip": -2,
    },
    {
        "id": "crp_v18",
        "ckpt": r"Pony\cyberrealisticPony_v180Coreshift_pruned_fp16.safetensors",
        "file_tag": "cyberrealisticPony_v180Coreshift",
        "steps": 28,
        "cfg": 6.5,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
        "clip_skip": -2,
    },
    {
        "id": "pony_v22",
        "ckpt": r"Pony\ponyRealism_V22.safetensors",
        "file_tag": "ponyRealism_V22",
        "steps": 28,
        "cfg": 6.5,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
        "clip_skip": -2,
    },
    {
        "id": "pony_v23",
        "ckpt": r"Pony\ponyRealism_V23.safetensors",
        "file_tag": "ponyRealism_V23",
        "steps": 28,
        "cfg": 6.5,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
        "clip_skip": -2,
    },
    {
        "id": "pony_ultra",
        "ckpt": r"Pony\ponyRealism_V23ULTRA.safetensors",
        "file_tag": "ponyRealism_V23ULTRA",
        "steps": 28,
        "cfg": 6.5,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
        "clip_skip": -2,
    },
    {
        "id": "bsy_pony_v4",
        "ckpt": r"Pony\Realism-BSY-Pony-V4-Pro-fp16-c1.safetensors",
        "file_tag": "Realism_BSY_Pony_V4_Pro",
        "steps": 27,
        "cfg": 4.5,
        "sampler": "dpmpp_sde",
        "scheduler": "karras",
        "clip_skip": -2,
    },
    {
        "id": "biglove_photo5",
        "ckpt": r"Pony\bigLove_photo5.safetensors",
        "file_tag": "bigLove_photo5",
        "steps": 28,
        "cfg": 6.5,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
        "clip_skip": -2,
    },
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
    return re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_")


def build_graph(ckpt: dict, prefix: str, seed: int) -> dict:
    clip_ref = ["1", 1]
    nodes: dict = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt["ckpt"]}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": POS, "clip": clip_ref}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": NEG, "clip": clip_ref}},
        "5": {"class_type": "EmptyLatentImage", "inputs": {"width": 896, "height": 1152, "batch_size": 1}},
        "6": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": ckpt["steps"],
                "cfg": ckpt["cfg"],
                "sampler_name": ckpt["sampler"],
                "scheduler": ckpt["scheduler"],
                "denoise": 1.0,
                "model": ["1", 0],
                "positive": ["3", 0],
                "negative": ["4", 0],
                "latent_image": ["5", 0],
            },
        },
        "7": {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["1", 2]}},
        "8": {"class_type": "SaveImage", "inputs": {"images": ["7", 0], "filename_prefix": prefix}},
    }
    if ckpt["clip_skip"] is not None:
        nodes["2"] = {
            "class_type": "CLIPSetLastLayer",
            "inputs": {"clip": ["1", 1], "stop_at_clip_layer": ckpt["clip_skip"]},
        }
        nodes["3"]["inputs"]["clip"] = ["2", 0]
        nodes["4"]["inputs"]["clip"] = ["2", 0]
    return nodes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--finalists", action="store_true", help="Only bsy_pony_v4 + CRP v17/v18")
    ap.add_argument("--multi-seed", action="store_true", help=f"Use finalist seed set: {FINALIST_SEEDS}")
    ap.add_argument("--crp-native", action="store_true", help="CRP v17/v18 only, card settings, no clip skip")
    args = ap.parse_args()

    ckpts = [c for c in CKPTS if not args.finalists or c["id"] in FINALIST_IDS]
    if args.crp_native:
        ckpts = [
            {
                **c,
                "steps": 30,
                "cfg": 5.5,
                "sampler": "euler_ancestral",
                "scheduler": "normal",
                "clip_skip": None,
            }
            for c in ckpts
            if c["id"] in {"crp_v17", "crp_v18"}
        ]
    seeds = FINALIST_SEEDS if args.multi_seed else [SEED]

    print(f"Kira slim Pony checkpoint read seeds={seeds} out={OUT_ROOT}/...")
    for seed in seeds:
        for ckpt in ckpts:
            if args.crp_native:
                subroot = f"{OUT_ROOT}/crp_native_sweep/s{seed}"
            else:
                subroot = f"{OUT_ROOT}/finalists_no_color_sweep/s{seed}" if args.finalists and args.multi_seed else OUT_ROOT
            prefix = f"{subroot}/{ckpt['id']}/{slugify(ckpt['file_tag'])}__kira_slim_s{seed}"
            print(
                f"  s={seed} {ckpt['id']}/{ckpt['file_tag']} ckpt={ckpt['ckpt']} "
                f"{ckpt['sampler']}/{ckpt['scheduler']} steps={ckpt['steps']} cfg={ckpt['cfg']} clip={ckpt['clip_skip']}"
            )
            if args.dry_run:
                continue
            resp = http_json(
                "POST",
                f"{COMFY}/prompt",
                {"prompt": build_graph(ckpt, prefix, seed), "client_id": "kira-slim-pony-ckpt-read"},
            )
            print(f"    -> {resp.get('prompt_id')}")
            time.sleep(0.1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
