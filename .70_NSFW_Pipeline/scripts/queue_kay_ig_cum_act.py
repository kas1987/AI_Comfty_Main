#!/usr/bin/env python3
"""Kay IG/TikTok seat × cum + act LoRA pilot.

Uses the winning Kay IG/TikTok prompt + body lock on CRP anatomy seats.
Keeper fluid: better_cum / subtle-cum. Small act set only — not full catalog.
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
OUT_ROOT = "NSFW/kay_ig_cum_act"
SEED = 918273

# Winning Kay IG/TikTok seat (lean) + body lock
KAY_IG = (
    "score_9, score_8_up, source_real, realistic photo, adult blonde woman, "
    "long blonde hair, large natural breasts, teardrop hang, "
    "photogenic, clean-girl makeup, glossy lips, "
    "nude, sitting on bed, modern bedroom, natural window light"
)
BASE_NEG = (
    "anime, cartoon, 3d render, thick thighs, pear shaped, implants, fake breasts, "
    "watermark, text, logo, heavy makeup, pageant makeup"
)

CKPTS = [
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
        "id": "crp_v17",
        "ckpt": r"Pony\cyberrealisticPony_v170.safetensors",
        "file_tag": "cyberrealisticPony_v170",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "clip_skip": None,
    },
]

# (arm_id, loras[(path, strength)], pos_extra, neg_extra)
# Cum keepers from cum_lora_keepers_plus_il / cum_act_sweep
ARMS = [
    ("baseline", [], "", ""),
    (
        "better_cum_facial",
        [(r"Pony\fluid\better_cum_pony.safetensors", 0.5)],
        "facial",
        "",
    ),
    (
        "subtle_cum_facial",
        [(r"Pony\fluid\subtle-cum-xl3.safetensors", 0.7)],
        "facial",
        "",
    ),
    (
        "better_cum_chest",
        [(r"Pony\fluid\better_cum_pony.safetensors", 0.5)],
        "on breasts",
        "",
    ),
    (
        "act_oral_dt",
        [
            (r"Pony\acts\oral\subtle-deepthroat-xl3.safetensors", 0.55),
            (r"Pony\fluid\better_cum_pony.safetensors", 0.5),
        ],
        "oral sex, deepthroat, looking at viewer",
        "",
    ),
    (
        "act_doggy",
        [
            (r"Pony\acts\penetration\doggystyle_face_down_pony.safetensors", 0.55),
            (r"Pony\fluid\better_cum_pony.safetensors", 0.5),
        ],
        "doggystyle, sex, from behind, looking back",
        "",
    ),
    (
        "act_cowgirl",
        [
            (r"Pony\acts\penetration\cowgirl_nonpov_pony.safetensors", 0.55),
            (r"Pony\fluid\better_cum_pony.safetensors", 0.5),
        ],
        "cowgirl, sex, straddling, looking at viewer",
        "",
    ),
    (
        "act_titjob",
        [(r"Pony\fluid\better_cum_pony.safetensors", 0.5)],
        "titjob, paizuri, penis between breasts, looking up",
        "extra people",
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


def build_graph(ckpt: dict, loras: list[tuple[str, float]], pos: str, neg: str, prefix: str) -> dict:
    nodes: dict = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt["ckpt"]}},
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": 896, "height": 1152, "batch_size": 1},
        },
    }
    model_ref: list = ["1", 0]
    clip_ref: list = ["1", 1]
    next_id = 10
    if ckpt["clip_skip"] is not None:
        nodes["2"] = {
            "class_type": "CLIPSetLastLayer",
            "inputs": {"clip": clip_ref, "stop_at_clip_layer": ckpt["clip_skip"]},
        }
        clip_ref = ["2", 0]
    for path, strength in loras:
        nid = str(next_id)
        next_id += 1
        nodes[nid] = {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": path,
                "strength_model": strength,
                "strength_clip": strength,
                "model": model_ref,
                "clip": clip_ref,
            },
        }
        model_ref = [nid, 0]
        clip_ref = [nid, 1]
    nodes["3"] = {"class_type": "CLIPTextEncode", "inputs": {"text": pos, "clip": clip_ref}}
    nodes["4"] = {"class_type": "CLIPTextEncode", "inputs": {"text": neg, "clip": clip_ref}}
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

    board = "pilot_ig_s918273"
    print(f"Kay IG cum/act board={board} seed={SEED} arms={len(ARMS)} ckpts={len(CKPTS)}")
    jobs: list[dict] = []
    for ckpt in CKPTS:
        for arm_id, loras, pos_extra, neg_extra in ARMS:
            pos = KAY_IG if not pos_extra else f"{KAY_IG}, {pos_extra}"
            neg = BASE_NEG if not neg_extra else f"{BASE_NEG}, {neg_extra}"
            prefix = (
                f"{OUT_ROOT}/{board}/{ckpt['id']}/{arm_id}/"
                f"{slugify(ckpt['file_tag'])}__kay_ig_{arm_id}_s{SEED}"
            )
            lora_note = "+".join(slugify(p.split("\\")[-1])[:20] for p, _ in loras) or "none"
            jobs.append(
                {
                    "id": f"{ckpt['id']}/{arm_id}",
                    "ckpt": ckpt["ckpt"],
                    "lora": lora_note,
                    "strength": ",".join(str(s) for _, s in loras) or None,
                    "seed": SEED,
                    "sampler": f"{ckpt['sampler']}/{ckpt['scheduler']}",
                    "steps": ckpt["steps"],
                    "cfg": ckpt["cfg"],
                    "prefix": prefix,
                    "positive": pos,
                    "negative": neg,
                }
            )
            print(f"  {ckpt['id']:8} {arm_id:22} loras={lora_note}")
            if args.dry_run or args.write_prompts_only:
                continue
            resp = http_json(
                "POST",
                f"{COMFY}/prompt",
                {
                    "prompt": build_graph(ckpt, loras, pos, neg, prefix),
                    "client_id": "kay-ig-cum-act",
                },
            )
            print(f"    -> {resp.get('prompt_id')}")
            time.sleep(0.1)

    log_path = write_board_log(
        board_dir(OUT_ROOT, board),
        title=f"Kay IG Cum/Act — {board}",
        meta={
            "board": board,
            "out": f"{OUT_ROOT}/{board}",
            "seed": SEED,
            "script": Path(__file__).name,
        },
        jobs=jobs,
    )
    print(f"Wrote prompt log: {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
