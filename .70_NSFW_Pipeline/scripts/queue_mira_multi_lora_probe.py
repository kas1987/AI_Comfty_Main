#!/usr/bin/env python3
"""Quick Mira identity × Pony acts/multi LoRA solo probes on CRP V16."""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from pathlib import Path

COMFY = "http://127.0.0.1:8188"
MULTI_DIR = Path(r"D:\.000_AI\.70_NSFW_Pipeline\models\loras\Pony\acts\multi")
# Original Mira portraits used CRP V16 (no longer on disk). Closest live CRP Pony:
CKPT = r"Pony\cyberrealisticPony_v170.safetensors"
CHAR_LORA = r"Pony\archetype\tattoogirls-PN.safetensors"
OUT_PREFIX = "NSFW/mira_multi_probe"
SEED = 547528988
WIDTH, HEIGHT = 832, 1216
STEPS, CFG = 28, 6.0
SAMPLER, SCHEDULER = "dpmpp_2m_sde", "karras"
CHAR_STRENGTH = 0.6
ACT_STRENGTH = 0.55

POS = (
    "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw, "
    "(Mira:1.1), gothic elegance, intelligent eyes, steampunk mystic aesthetic, "
    "candlelit warm lighting, painterly skin, cinematic composition, detailed face, "
    "(natural makeup:1.2), (smoky eye makeup:1.3), (glossy lips:1.1), subtle blush, "
    "(ornate jewelry:1.1), gold earrings, layered necklace, silver rings, "
    "tattooed woman, (visible tattoos:1.3), (beautiful detailed tattoos:1.2), "
    "(lower back tattoo:1.4), culturally meaningful tattoo art, "
    "1girl, group sex, multiple partners, double penetration, "
    "photorealistic, raw photo"
)
NEG = (
    "score_1, score_2, score_3, (face tattoo:1.6), (neck tattoo:1.6), "
    "(forehead tattoo:1.5), vacant expression, modern streetwear, harsh studio lighting, "
    "poorly drawn tattoos, blurry tattoos, plastic skin, cartoon, anime, "
    "deformed hands, extra limbs, watermark, text, blurry, worst quality, low quality"
)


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
    return s[:60]


def build_graph(act_lora: str | None, prefix: str) -> dict:
    nodes: dict = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": CKPT}},
        "4": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": WIDTH, "height": HEIGHT, "batch_size": 1},
        },
    }
    model_ref: list = ["1", 0]
    clip_ref: list = ["1", 1]
    nid = 10
    for lora_name, sm, sc in (
        (CHAR_LORA, CHAR_STRENGTH, CHAR_STRENGTH),
        *(( (act_lora, ACT_STRENGTH, ACT_STRENGTH),) if act_lora else ()),
    ):
        nodes[str(nid)] = {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": lora_name,
                "strength_model": sm,
                "strength_clip": sc,
                "model": model_ref,
                "clip": clip_ref,
            },
        }
        model_ref = [str(nid), 0]
        clip_ref = [str(nid), 1]
        nid += 1

    nodes["2"] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": POS, "clip": clip_ref},
    }
    nodes["3"] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": NEG, "clip": clip_ref},
    }
    nodes["5"] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": SEED,
            "steps": STEPS,
            "cfg": CFG,
            "sampler_name": SAMPLER,
            "scheduler": SCHEDULER,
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--include-baseline", action="store_true", help="Also queue Mira+tattoo with no multi LoRA")
    args = ap.parse_args()

    weights = sorted(MULTI_DIR.glob("*.safetensors"))
    if not weights:
        print(f"No safetensors in {MULTI_DIR}")
        return 1

    jobs: list[tuple[str, str | None]] = []
    if args.include_baseline:
        jobs.append(("baseline_tattoo_only", None))
    for p in weights:
        jobs.append((slugify(p.name), rf"Pony\acts\multi\{p.name}"))

    print(f"jobs={len(jobs)} ckpt={CKPT} seed={SEED} steps={STEPS}")
    for i, (slug, lora) in enumerate(jobs, 1):
        prefix = f"{OUT_PREFIX}/{slug}"
        graph = build_graph(lora, prefix)
        print(f"[{i}/{len(jobs)}] {slug}  lora={lora or '-'}")
        if args.dry_run:
            continue
        resp = http_json(
            "POST",
            f"{COMFY}/prompt",
            {"prompt": graph, "client_id": "mira-multi-probe"},
        )
        print(f"  -> {resp.get('prompt_id')}")
        time.sleep(0.15)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
