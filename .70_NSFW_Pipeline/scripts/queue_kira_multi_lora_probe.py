#!/usr/bin/env python3
"""Kira Queen × multi-act LoRA probes: Pony ULTRA/V23 + Illustrious BSY V3.5.

Pony acts/multi LoRAs are Pony-only — they are NOT applied to Illustrious.
Illustrious seat uses Illustrious\\acts\\* multi-equivalent LoRAs instead.
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from pathlib import Path

COMFY = "http://127.0.0.1:8188"
PONY_MULTI = Path(r"D:\.000_AI\.70_NSFW_Pipeline\models\loras\Pony\acts\multi")
OUT_ROOT = "NSFW/kira_multi_probe"
SEED = 918273  # Kay/Kira screening seed

# Card lock (character.json prompt_lock + Soft Size) + multi act bite
KIRA_POS_CORE = (
    "1girl, 26, olive skin, eastern european woman, russian woman, "
    "long black hair, blue eyes, angular face, high cheekbones, full lips, "
    "narrow jaw, narrow hips, very large natural breasts, soft natural hang, "
    "subtle asymmetry"
)
KIRA_ACT = "group sex, multiple partners, double penetration, nsfw"
KIRA_NEG = (
    "fair skin, pale skin, dark brown skin, wide hips, thick thighs, pear shaped, "
    "worst quality, low quality, bad anatomy, extra limbs, deformed hands, "
    "watermark, text, blurry, cartoon, anime"
)

CKPTS = {
    "pony_ultra": {
        "ckpt": r"Pony\ponyRealism_V23ULTRA.safetensors",
        "family": "pony",
        "steps": 28,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "clip_skip": None,
        "width": 832,
        "height": 1216,
        "pos_prefix": "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw, ",
        "lora_dir": "pony",
    },
    "pony_v23": {
        "ckpt": r"Pony\ponyRealism_V23.safetensors",
        "family": "pony",
        "steps": 28,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "clip_skip": None,
        "width": 832,
        "height": 1216,
        "pos_prefix": "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw, ",
        "lora_dir": "pony",
    },
    # Top Kay/Kira IL seat (BSY_PRO_SCREEN): official SDE+SGM lock
    "bsy_il_v35": {
        "ckpt": r"Illustrious\Realism-BSY-Illustrious-V3.5-Pro-fp16-c3.safetensors",
        "family": "illustrious",
        "steps": 27,
        "cfg": 5.0,
        "sampler": "dpmpp_sde",
        "scheduler": "sgm_uniform",
        "clip_skip": -2,
        "width": 896,
        "height": 1152,
        "pos_prefix": "masterpiece, best quality, nsfw, photorealistic, ",
        "lora_dir": "illustrious",
    },
}

# Illustrious multi-equivalent act LoRAs (visible on :8188)
IL_MULTI = [
    r"Illustrious\acts\multi_presence\3p_sex_doggy.safetensors",
    r"Illustrious\acts\multi_presence\3p_sex_missionary.safetensors",
    r"Illustrious\acts\multi_penetration\DAPdoubleanalQuiron_illus.safetensors",
    r"Illustrious\acts\spit_roast\Dangling_Legs_Spitroast_V1.5-000012.safetensors",
    r"Illustrious\acts\multi_penetration\Double_Anal_-_Illustrious-000014.safetensors",
    r"Illustrious\acts\multi_presence\Group Sex Slider- Illustrious_alpha1.0_rank4_noxattn_last.safetensors",
    r"Illustrious\acts\multi_penetration\NM_DAP_ill_v2.safetensors",
    r"Illustrious\acts\spit_roast\Spitroast_facing_all4s_0.90-000020.safetensors",
    r"Illustrious\acts\multi_penetration\double_anal_ilxl_goofy.safetensors",
    r"Illustrious\acts\multi_penetration\doublepenetration_r1.safetensors",
    r"Illustrious\acts\spit_roast\spitroast-v7-illustriousxl-lora-nochekaiser.safetensors",
]

ACT_STRENGTH = 0.55


def http_json(method: str, url: str, payload: dict | None = None) -> dict:
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def slugify(name: str) -> str:
    s = re.sub(r"\.safetensors$", "", name, flags=re.I)
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_")
    return s[:55]


def build_graph(ckpt: dict, act_lora: str | None, prefix: str) -> dict:
    nodes: dict = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt["ckpt"]}},
        "4": {
            "class_type": "EmptyLatentImage",
            "inputs": {
                "width": ckpt["width"],
                "height": ckpt["height"],
                "batch_size": 1,
            },
        },
    }
    model_ref: list = ["1", 0]
    clip_ref: list = ["1", 1]

    if ckpt.get("clip_skip") is not None:
        nodes["8"] = {
            "class_type": "CLIPSetLastLayer",
            "inputs": {"clip": clip_ref, "stop_at_clip_layer": int(ckpt["clip_skip"])},
        }
        clip_ref = ["8", 0]

    if act_lora:
        nodes["10"] = {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": act_lora,
                "strength_model": ACT_STRENGTH,
                "strength_clip": ACT_STRENGTH,
                "model": model_ref,
                "clip": clip_ref,
            },
        }
        model_ref = ["10", 0]
        clip_ref = ["10", 1]

    pos = f"{ckpt['pos_prefix']}{KIRA_POS_CORE}, {KIRA_ACT}"
    nodes["2"] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": pos, "clip": clip_ref},
    }
    nodes["3"] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": KIRA_NEG, "clip": clip_ref},
    }
    nodes["5"] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": SEED,
            "steps": ckpt["steps"],
            "cfg": ckpt["cfg"],
            "sampler_name": ckpt["sampler"],
            "scheduler": ckpt["scheduler"],
            "denoise": 1.0,
            "model": model_ref,
            "positive": ["2", 0],
            "negative": ["3", 0],
            "latent_image": ["4", 0],
        },
    }
    nodes["6"] = {
        "class_type": "VAEDecode",
        "inputs": {"samples": ["5", 0], "vae": ["1", 2]},
    }
    nodes["7"] = {
        "class_type": "SaveImage",
        "inputs": {"images": ["6", 0], "filename_prefix": prefix},
    }
    return nodes


def pony_jobs() -> list[tuple[str, str, str | None]]:
    out: list[tuple[str, str, str | None]] = []
    for ckpt_id in ("pony_ultra", "pony_v23"):
        out.append((ckpt_id, "baseline", None))
        for p in sorted(PONY_MULTI.glob("*.safetensors")):
            out.append((ckpt_id, slugify(p.name), rf"Pony\acts\multi\{p.name}"))
    return out


def il_jobs() -> list[tuple[str, str, str | None]]:
    out: list[tuple[str, str, str | None]] = [("bsy_il_v35", "baseline", None)]
    for path in IL_MULTI:
        out.append(("bsy_il_v35", slugify(Path(path).name), path))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pony-only", action="store_true")
    ap.add_argument("--il-only", action="store_true")
    args = ap.parse_args()

    jobs: list[tuple[str, str, str | None]] = []
    if not args.il_only:
        jobs.extend(pony_jobs())
    if not args.pony_only:
        jobs.extend(il_jobs())

    print(
        f"jobs={len(jobs)} seed={SEED} "
        f"(Pony multi LoRAs on ULTRA/V23 only; IL uses Illustrious\\acts multi set)"
    )
    for i, (ckpt_id, slug, lora) in enumerate(jobs, 1):
        ckpt = CKPTS[ckpt_id]
        prefix = f"{OUT_ROOT}/{ckpt_id}/{slug}"
        graph = build_graph(ckpt, lora, prefix)
        print(f"[{i}/{len(jobs)}] {ckpt_id}/{slug}  lora={lora or '-'}")
        if args.dry_run:
            continue
        resp = http_json(
            "POST",
            f"{COMFY}/prompt",
            {"prompt": graph, "client_id": "kira-multi-probe"},
        )
        print(f"  -> {resp.get('prompt_id')}")
        time.sleep(0.12)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
