#!/usr/bin/env python3
"""Kay Lovely look-lane screen: IG/TikTok, cover model, lived-in."""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from pathlib import Path

from board_prompt_log import board_dir, write_board_log

COMFY = "http://127.0.0.1:8188"
OUT_ROOT = "NSFW/kay_style_lanes"
SEEDS = [918273, 42042]
CONFIRM_SEEDS = [918273, 42042, 777001, 314159, 555121]

KAY_BASE = "score_9, score_8_up, source_real, realistic photo, adult blonde woman, long blonde hair, large natural breasts, teardrop hang"
BASE_NEG = "anime, cartoon, 3d render, thick thighs, pear shaped, implants, fake breasts, watermark, text, logo, letters, words, printed shirt text"

LOOKS = {
    "ig_tiktok": {
        "pos": (
            "social media model, influencer style, photogenic, clean-girl makeup, glossy lips, "
            "plain black crop top, denim shorts, standing in modern bedroom, natural window light"
        ),
        "neg_extra": "heavy makeup, heavy contour, false eyelashes, pageant makeup, shirt logo",
    },
    "cover_model": {
        "pos": (
            "editorial model, beauty portfolio pose, controlled makeup, confident expression, "
            "plain black fitted top, denim shorts, clean bedroom editorial set, soft cinematic light"
        ),
        "neg_extra": "clown makeup, heavy contour, pageant makeup, plastic skin, magazine cover, typography",
    },
    "lived_in": {
        "pos": (
            "lived-in candid, minimal makeup, relaxed expression, plain black tank top, denim shorts, "
            "standing in bedroom, morning window light, realistic skin texture"
        ),
        "neg_extra": "heavy makeup, glam makeup, false eyelashes, pageant makeup, shirt logo",
    },
}

NUDE_LOOKS = {
    "ig_tiktok": {
        "pos": (
            "social media model, influencer style, photogenic, clean-girl makeup, glossy lips, "
            "nude, sitting on bed, modern bedroom, natural window light"
        ),
        "neg_extra": "heavy makeup, heavy contour, false eyelashes, pageant makeup, clothing, shirt logo",
    },
    "cover_model": {
        "pos": (
            "editorial nude model, beauty portfolio pose, controlled makeup, confident expression, "
            "nude, clean bedroom editorial set, soft cinematic light"
        ),
        "neg_extra": "clown makeup, heavy contour, pageant makeup, plastic skin, magazine cover, typography, clothing",
    },
    "lived_in": {
        "pos": (
            "lived-in nude candid, minimal makeup, relaxed expression, nude, "
            "standing in bedroom, morning window light, realistic skin texture"
        ),
        "neg_extra": "heavy makeup, glam makeup, false eyelashes, pageant makeup, clothing, shirt logo",
    },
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
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "clip_skip": None,
    },
    {
        "id": "crp_v18",
        "ckpt": r"Pony\cyberrealisticPony_v180Coreshift_pruned_fp16.safetensors",
        "file_tag": "cyberrealisticPony_v180Coreshift",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "clip_skip": None,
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


def build_graph(ckpt: dict, pos: str, neg: str, prefix: str, seed: int) -> dict:
    clip_ref = ["1", 1]
    nodes: dict = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt["ckpt"]}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": pos, "clip": clip_ref}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": neg, "clip": clip_ref}},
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
    ap.add_argument("--nude", action="store_true")
    ap.add_argument(
        "--confirm",
        action="store_true",
        help="5-seed hang confirm: BSY v4 + CRP v17/v18, ig_tiktok+lived_in only (drops V23/cover)",
    )
    args = ap.parse_args()

    if args.confirm:
        looks = {k: NUDE_LOOKS[k] for k in ("ig_tiktok", "lived_in")}
        ckpts = [c for c in CKPTS if c["id"] in ("bsy_pony_v4", "crp_v17", "crp_v18")]
        seeds = CONFIRM_SEEDS
        board = "nude_confirm5"
    else:
        looks = NUDE_LOOKS if args.nude else LOOKS
        ckpts = CKPTS
        seeds = SEEDS
        board = "nude_refined" if args.nude else "screen_refined_v2"

    print(f"Kay style lanes board={board} seeds={seeds} out={OUT_ROOT}/...")
    jobs: list[dict] = []
    for seed in seeds:
        for look_id, look in looks.items():
            pos = f"{KAY_BASE}, {look['pos']}"
            neg = f"{BASE_NEG}, {look['neg_extra']}"
            for ckpt in ckpts:
                prefix = (
                    f"{OUT_ROOT}/{board}/s{seed}/{look_id}/{ckpt['id']}/"
                    f"{slugify(ckpt['file_tag'])}__kay_{look_id}_s{seed}"
                )
                jobs.append(
                    {
                        "id": f"s{seed}/{look_id}/{ckpt['id']}",
                        "ckpt": ckpt["ckpt"],
                        "lora": "none",
                        "strength": None,
                        "seed": seed,
                        "sampler": f"{ckpt['sampler']}/{ckpt['scheduler']}",
                        "steps": ckpt["steps"],
                        "cfg": ckpt["cfg"],
                        "prefix": prefix,
                        "positive": pos,
                        "negative": neg,
                    }
                )
                print(f"  s={seed} {look_id}/{ckpt['id']} {ckpt['sampler']}/{ckpt['scheduler']}")
                if args.dry_run:
                    continue
                resp = http_json(
                    "POST",
                    f"{COMFY}/prompt",
                    {"prompt": build_graph(ckpt, pos, neg, prefix, seed), "client_id": "kay-style-lanes"},
                )
                print(f"    -> {resp.get('prompt_id')}")
                time.sleep(0.1)

    log_path = write_board_log(
        board_dir(OUT_ROOT, board),
        title=f"Kay Style Lanes — {board}",
        meta={
            "board": board,
            "out": f"{OUT_ROOT}/{board}",
            "seeds": seeds,
            "script": Path(__file__).name,
        },
        jobs=jobs,
    )
    print(f"Wrote prompt log: {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
