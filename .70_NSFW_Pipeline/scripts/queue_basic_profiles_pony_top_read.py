#!/usr/bin/env python3
"""Basic Kay/Kira profile read across top Pony-family checkpoints."""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request

COMFY = "http://127.0.0.1:8188"
OUT_ROOT = "NSFW/basic_profiles_pony_top_read"

SUBJECTS = {
    "kira": {
        "pos": (
            "score_9, score_8_up, source_real, realistic photo, "
            "adult east european woman, long black hair, large natural breasts, teardrop hang, "
            "black tank top, denim shorts, standing in bedroom"
        ),
        "neg": "anime, cartoon, 3d render, pale skin, wide hips, thick thighs, implants, fake breasts, watermark, text",
    },
    "kay": {
        "pos": (
            "score_9, score_8_up, source_real, realistic photo, "
            "adult american woman, long blonde hair, large natural breasts, teardrop hang, "
            "black tank top, denim shorts, standing in bedroom"
        ),
        "neg": "anime, cartoon, 3d render, thick thighs, pear shaped, implants, fake breasts, watermark, text",
    },
}

NUDE_EAST_EURO_SUBJECTS = {
    "kira_easteuro_nude": {
        "pos": (
            "score_9, score_8_up, source_real, realistic photo, "
            "adult east european woman, long black hair, large natural breasts, teardrop hang, "
            "nude, standing in bedroom, natural window light"
        ),
        "neg": "anime, cartoon, 3d render, implants, fake breasts, watermark, text",
    }
}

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
    },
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
        "id": "pony_v23",
        "ckpt": r"Pony\ponyRealism_V23.safetensors",
        "file_tag": "ponyRealism_V23",
        "steps": 28,
        "cfg": 6.5,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
        "clip_skip": -2,
    },
]

SCREEN_SEEDS = [918273]
FIVE_SEEDS = [918273, 130100, 42042, 777331, 20261007]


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


def build_graph(ckpt: dict, subject: dict, prefix: str, seed: int) -> dict:
    clip_ref = ["1", 1]
    nodes: dict = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt["ckpt"]}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": subject["pos"], "clip": clip_ref}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": subject["neg"], "clip": clip_ref}},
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
    ap.add_argument("--five-seed", action="store_true")
    ap.add_argument("--nude-east-euro", action="store_true")
    ap.add_argument("--ckpt", action="append", choices=[c["id"] for c in CKPTS])
    args = ap.parse_args()

    seeds = [918273, 42042] if args.nude_east_euro else (FIVE_SEEDS if args.five_seed else SCREEN_SEEDS)
    subjects = NUDE_EAST_EURO_SUBJECTS if args.nude_east_euro else SUBJECTS
    ckpts = [c for c in CKPTS if not args.ckpt or c["id"] in set(args.ckpt)]
    board = "nude_east_euro" if args.nude_east_euro else ("five_seed" if args.five_seed else "screen")

    print(f"Basic Kay/Kira Pony top read board={board} seeds={seeds} out={OUT_ROOT}/...")
    for seed in seeds:
        for subject_id, subject in subjects.items():
            for ckpt in ckpts:
                prefix = (
                    f"{OUT_ROOT}/{board}/s{seed}/{subject_id}/{ckpt['id']}/"
                    f"{slugify(ckpt['file_tag'])}__{subject_id}_s{seed}"
                )
                print(
                    f"  s={seed} {subject_id}/{ckpt['id']} {ckpt['sampler']}/{ckpt['scheduler']} "
                    f"steps={ckpt['steps']} cfg={ckpt['cfg']} clip={ckpt['clip_skip']}"
                )
                if args.dry_run:
                    continue
                resp = http_json(
                    "POST",
                    f"{COMFY}/prompt",
                    {"prompt": build_graph(ckpt, subject, prefix, seed), "client_id": "basic-profiles-pony-top"},
                )
                print(f"    -> {resp.get('prompt_id')}")
                time.sleep(0.1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
