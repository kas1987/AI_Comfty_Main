#!/usr/bin/env python3
"""Kay Lovely · trimmed realism · Pony LoRA solo catalog (+ shared baseline).

Pilot first (CRP v17 vs V23 · known bust/skin LoRAs), then --full on the winner.
Evidence: breast_lora_screen (TigOl@0.65 on CRP), BSY_PRO (crp_v17 hang keeper),
skip pony_ultra (cartoon/semi polish).
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from pathlib import Path

COMFY = "http://127.0.0.1:8188"
OUT_ROOT = "NSFW/blonde_teardrop_pony_lora"
ACTS_MATRIX_OUT_ROOT = "NSFW/blonde_busty_pony_acts_matrix"
ACTS_DIAG_OUT_ROOT = "NSFW/blonde_busty_pony_acts_diag"
SEED = 918273

# Basic blonde body profile for LoRA screening, no Kay identity soup.
POS = (
    "score_9, score_8_up, score_7_up, source_real, "
    "1girl, blonde woman, busty, "
    "large natural breasts, natural teardrop breasts"
)
NEG = (
    "anime, cartoon, 3d render, "
    "implants, perky breasts, fake breasts, "
    "worst quality, bad anatomy, watermark, text"
)

CKPTS = {
    "crp_v17": {
        "ckpt": r"Pony\cyberrealisticPony_v170.safetensors",
        "file_tag": "cyberrealisticPony_v170",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "width": 832,
        "height": 1216,
    },
    "pony_v23": {
        "ckpt": r"Pony\ponyRealism_V23.safetensors",
        "file_tag": "ponyRealism_V23",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "width": 832,
        "height": 1216,
    },
}

# Prior evidence weights (breast_lora_screen / lora library)
PILOT_LORAS = [
    (None, "baseline", None),
    (r"Pony\anatomy\Hang\TigOlBitties_PONY.safetensors", "tigol", 0.65),
    (r"Pony\anatomy\Hang\LargeBreasts_By_Stable_Yogi_PD_V1.safetensors", "yogi_large", 0.60),
    (r"Pony\skin\skin_texture_photorealistic_v4.5.safetensors", "skin_v45", 0.35),
]

DEFAULT_ACT_STRENGTH = 0.55
DEFAULT_BODY_STRENGTH = 0.60
DEFAULT_SKIN_STRENGTH = 0.35
DEFAULT_STYLE_STRENGTH = 0.45

ACT_GROUPS = ("anal", "extremities", "multi", "oral", "penetration", "sliders")

ACT_DIAG_BASE = (
    "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw, "
    "realistic photo, full body, adult blonde woman, busty, large natural breasts, "
    "natural teardrop breasts, bedroom, cinematic soft light"
)

ACT_DIAG_NEG = (
    "anime, cartoon, 3d render, solo, portrait, cropped body, "
    "implants, fake breasts, worst quality, bad anatomy, extra limbs, watermark, text"
)

ACT_DIAG_SCENARIOS = [
    (
        "anal_subtle",
        r"Pony\acts\anal\subtle-analsex-xl3.safetensors",
        "two adults, rear view pose, explicit anal sex scene",
    ),
    (
        "oral_deepthroat",
        r"Pony\acts\oral\subtle-deepthroat-xl3.safetensors",
        "two adults, oral sex scene, deepthroat pose",
    ),
    (
        "penetration_doggy",
        r"Pony\acts\penetration\doggystyle_face_down_pony.safetensors",
        "two adults, doggystyle sex scene, face down pose",
    ),
    (
        "multi_dp",
        r"Pony\acts\multi\multi_penetration\Multiple_Penetration_Pony_v1.safetensors",
        "three adults, multiple partners, double penetration sex scene",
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


def slugify(name: str) -> str:
    s = re.sub(r"\.safetensors$", "", name, flags=re.I)
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_")
    return s[:55]


def strength_for(path: str) -> float:
    low = path.lower().replace("\\", "/")
    if "/skin/" in low or "skin_texture" in low:
        return DEFAULT_SKIN_STRENGTH
    if "/anatomy/" in low or "tigol" in low or "breast" in low or "nipple" in low:
        return DEFAULT_BODY_STRENGTH
    if "/acts/" in low or "/fluid/" in low:
        return DEFAULT_ACT_STRENGTH
    if "/realism/" in low or "/style/" in low or "/lighting/" in low:
        return DEFAULT_STYLE_STRENGTH
    return DEFAULT_ACT_STRENGTH


def list_pony_loras() -> list[str]:
    info = http_json("GET", f"{COMFY}/object_info/LoraLoader")
    names = info["LoraLoader"]["input"]["required"]["lora_name"][0]
    return sorted(n for n in names if n.replace("/", "\\").startswith("Pony\\"))


def list_acts_loras(group: str) -> list[str]:
    prefix = f"Pony\\acts\\{group}\\"
    return [name for name in list_pony_loras() if name.replace("/", "\\").startswith(prefix)]


def build_graph(ckpt: dict, lora: str | None, strength: float | None, prefix: str) -> dict:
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
    if lora:
        w = float(strength if strength is not None else strength_for(lora))
        nodes["10"] = {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": lora,
                "strength_model": w,
                "strength_clip": w,
                "model": model_ref,
                "clip": clip_ref,
            },
        }
        model_ref = ["10", 0]
        clip_ref = ["10", 1]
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


def build_diag_graph(ckpt: dict, lora: str | None, strength: float | None, prefix: str, pos: str) -> dict:
    graph = build_graph(ckpt, lora, strength, prefix)
    graph["2"]["inputs"]["text"] = pos
    graph["3"]["inputs"]["text"] = ACT_DIAG_NEG
    return graph


def queue_job(
    ckpt_id: str,
    slug: str,
    lora: str | None,
    strength: float | None,
    dry: bool,
    out_root: str = OUT_ROOT,
    group: str | None = None,
) -> None:
    ckpt = CKPTS[ckpt_id]
    # Filename carries checkpoint so a flat folder / Explorer sort still shows the model.
    # Example: .../crp_v17/cyberrealisticPony_v170__baseline_00001_.png
    tag = ckpt["file_tag"]
    folder = f"{out_root}/{ckpt_id}"
    if group:
        folder = f"{folder}/{group}"
    prefix = f"{folder}/{tag}__{slug}"
    w = strength if strength is not None else (strength_for(lora) if lora else None)
    print(f"  {ckpt_id}/{tag}__{slug}  ckpt={ckpt['ckpt']}  lora={lora or '-'}  w={w if w is not None else '-'}")
    if dry:
        return
    graph = build_graph(ckpt, lora, strength, prefix)
    resp = http_json(
        "POST",
        f"{COMFY}/prompt",
        {"prompt": graph, "client_id": "kay-pony-lora-realism"},
    )
    print(f"    -> {resp.get('prompt_id')}")
    time.sleep(0.1)


def queue_diag_job(
    ckpt_id: str,
    slug: str,
    lora: str | None,
    strength: float | None,
    pos: str,
    dry: bool,
    dpmpp: bool = True,
) -> None:
    ckpt = dict(CKPTS[ckpt_id])
    if dpmpp:
        ckpt.update({"steps": 28, "cfg": 6.0, "sampler": "dpmpp_2m_sde", "scheduler": "karras"})
    tag = ckpt["file_tag"]
    prefix = f"{ACTS_DIAG_OUT_ROOT}/{ckpt_id}/{tag}__{slug}"
    w = strength if strength is not None else "-"
    sampler_tag = f"{ckpt['sampler']}/{ckpt['scheduler']}"
    print(f"  {ckpt_id}/{tag}__{slug}  sampler={sampler_tag}  lora={lora or '-'}  w={w}")
    if dry:
        return
    graph = build_diag_graph(ckpt, lora, strength, prefix, pos)
    resp = http_json(
        "POST",
        f"{COMFY}/prompt",
        {"prompt": graph, "client_id": "kay-pony-acts-diag"},
    )
    print(f"    -> {resp.get('prompt_id')}")
    time.sleep(0.1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pilot", action="store_true", help="CRP v17 + V23 · baseline + evidence LoRAs only")
    ap.add_argument("--full", action="store_true", help="All Comfy-visible Pony\\* LoRAs on --ckpt")
    ap.add_argument("--acts-matrix", action="store_true", help="Pony\\acts\\<group> matrix with a baseline in each group")
    ap.add_argument("--acts-diag", action="store_true", help="Small targeted prompt/strength/checkpoint diagnosis sample")
    ap.add_argument("--groups", nargs="+", choices=ACT_GROUPS, default=list(ACT_GROUPS))
    ap.add_argument("--ckpt", default="crp_v17", choices=sorted(CKPTS.keys()))
    args = ap.parse_args()

    if args.pilot:
        print(f"PILOT seed={SEED} out={OUT_ROOT}/{{crp_v17,pony_v23}}/…")
        for ckpt_id in ("crp_v17", "pony_v23"):
            for lora, slug, w in PILOT_LORAS:
                queue_job(ckpt_id, slug, lora, w, args.dry_run)
        return 0

    if args.full:
        loras = list_pony_loras()
        print(f"FULL ckpt={args.ckpt} loras={len(loras)} + baseline seed={SEED}")
        queue_job(args.ckpt, "baseline", None, None, args.dry_run)
        for path in loras:
            queue_job(args.ckpt, slugify(Path(path).name), path, None, args.dry_run)
        return 0

    if args.acts_matrix:
        print(f"ACTS MATRIX ckpt={args.ckpt} seed={SEED} out={ACTS_MATRIX_OUT_ROOT}/{args.ckpt}/<group>/...")
        for group in args.groups:
            loras = list_acts_loras(group)
            print(f"{group}: {len(loras)} LoRAs + baseline")
            queue_job(args.ckpt, "baseline", None, None, args.dry_run, ACTS_MATRIX_OUT_ROOT, group)
            for path in loras:
                queue_job(args.ckpt, slugify(Path(path).name), path, None, args.dry_run, ACTS_MATRIX_OUT_ROOT, group)
        return 0

    if args.acts_diag:
        print(f"ACTS DIAG seed={SEED} out={ACTS_DIAG_OUT_ROOT}/...")
        for scenario, lora, scene_prompt in ACT_DIAG_SCENARIOS:
            pos = f"{ACT_DIAG_BASE}, {scene_prompt}"
            queue_diag_job("crp_v17", f"{scenario}__baseline_prompt_only", None, None, pos, args.dry_run)
            for strength in (0.40, 0.65):
                weight_slug = str(strength).replace(".", "p")
                queue_diag_job("crp_v17", f"{scenario}__w{weight_slug}", lora, strength, pos, args.dry_run)

        scenario, lora, scene_prompt = ACT_DIAG_SCENARIOS[2]
        pos = f"{ACT_DIAG_BASE}, {scene_prompt}"
        queue_diag_job("pony_v23", f"{scenario}__baseline_prompt_only", None, None, pos, args.dry_run)
        queue_diag_job("pony_v23", f"{scenario}__w0p40", lora, 0.40, pos, args.dry_run)
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
