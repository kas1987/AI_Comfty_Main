#!/usr/bin/env python3
"""
Queue Pony ethnicity × natural-sag breast sweep (pony_v23 + pony_ultra).

15 eth × 2 ckpts × 2 acts (+ tattoo arm on 6 eth) = 72 jobs.
Catalog: nsfw_pony_eth_breast_sweep.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
import urllib.error
import urllib.request
from pathlib import Path

COMFY = "http://127.0.0.1:8188"
SCRIPT_DIR = Path(__file__).resolve().parent
CATALOG_PATH = SCRIPT_DIR / "nsfw_pony_eth_breast_sweep.json"
MANIFEST_PATH = SCRIPT_DIR / "nsfw_pony_eth_breast_sweep_manifest.json"
OUT_PREFIX_ROOT = "NSFW/Tests/PonyEthBreastSweep"
MODELS_LORAS = Path(r"D:\.000_AI\Models\loras")
WIDTH, HEIGHT = 896, 1152

sys.path.insert(0, str(SCRIPT_DIR))
from ethnicity_sweep import CHARACTERS  # noqa: E402

CHECKPOINTS = [
    {
        "slug": "pony_v23",
        "label": "Pony Realism V23",
        "ckpt": r".01_Best\ponyRealism_V23.safetensors",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
    },
    {
        "slug": "pony_ultra",
        "label": "Pony Realism ULTRA",
        "ckpt": r"Pony\ponyRealism_V23ULTRA.safetensors",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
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


def build_graph(
    ckpt: dict,
    positive: str,
    negative: str,
    prefix: str,
    seed: int,
    lora: dict | None,
) -> dict:
    nodes: dict = {
        "1": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": ckpt["ckpt"]},
        }
    }
    model_ref: list = ["1", 0]
    clip_ref: list = ["1", 1]
    vae_ref: list = ["1", 2]
    if lora is not None:
        nodes["10"] = {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": lora["rel_path"].replace("/", "\\"),
                "strength_model": float(lora["strength_model"]),
                "strength_clip": float(lora["strength_clip"]),
                "model": model_ref,
                "clip": clip_ref,
            },
        }
        model_ref = ["10", 0]
        clip_ref = ["10", 1]
    nodes["2"] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": positive, "clip": clip_ref},
    }
    nodes["3"] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": negative, "clip": clip_ref},
    }
    nodes["4"] = {
        "class_type": "EmptyLatentImage",
        "inputs": {"width": WIDTH, "height": HEIGHT, "batch_size": 1},
    }
    nodes["5"] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": int(seed),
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
        "inputs": {"samples": ["5", 0], "vae": vae_ref},
    }
    nodes["7"] = {
        "class_type": "SaveImage",
        "inputs": {"filename_prefix": prefix, "images": ["6", 0]},
    }
    return nodes


def strip_mass_breast_tags(char_pos: str, strip_list: list[str]) -> str:
    """Remove baked large/heavy breast tokens from eth cards — sag sweep owns breast shape."""
    import re

    out = char_pos
    for term in strip_list:
        # weighted (term:1.2) or bare term
        pat = re.compile(
            rf"\(?\s*{re.escape(term)}\s*(?::\s*[0-9.]+)?\s*\)?,?\s*",
            re.IGNORECASE,
        )
        out = pat.sub("", out)
    out = re.sub(r",\s*,+", ", ", out).strip(" ,")
    return out


def assemble(catalog: dict, act_id: str, eth: str, tattoo: bool) -> tuple[str, str]:
    fq = catalog["family_quality"]
    act = catalog["acts"][act_id]
    char = CHARACTERS[eth]
    char_pos = strip_mass_breast_tags(
        char["char"], catalog.get("strip_from_eth_char") or []
    )
    pos_parts = [
        fq["positive"],
        char_pos,
        catalog.get("breast_positive_add") or "",
        act["act_positive"],
    ]
    neg_parts = [
        fq["negative"],
        char["neg_char"],
        catalog.get("breast_negative_add") or "",
        act["act_negative"],
    ]
    if tattoo:
        pos_parts.append(catalog["tattoo_positive_add"])
        neg_parts.append(catalog["tattoo_negative_add"])
    return (
        ", ".join(p for p in pos_parts if p),
        ", ".join(p for p in neg_parts if p),
    )


def build_jobs(catalog: dict, ckpts: list[dict]) -> list[dict]:
    base_seed = int(catalog["seed"])
    tattoo_meta = catalog["tattoo_lora"]
    tattoo_disk = MODELS_LORAS / tattoo_meta["rel_path"].replace("/", "\\")
    if not tattoo_disk.is_file():
        raise FileNotFoundError(tattoo_disk)

    jobs = []
    for ck in ckpts:
        for eth in catalog["ethnicity_pool"]:
            if eth not in CHARACTERS:
                raise KeyError(eth)
            for act_id in catalog["acts"]:
                # bare
                pos, neg = assemble(catalog, act_id, eth, tattoo=False)
                prefix = f"{OUT_PREFIX_ROOT}/{ck['slug']}/{act_id}/bare_{eth}"
                jobs.append(
                    {
                        "ckpt_slug": ck["slug"],
                        "act_id": act_id,
                        "eth": eth,
                        "arm": "bare",
                        "seed": base_seed,
                        "prefix": prefix,
                        "graph": build_graph(ck, pos, neg, prefix, base_seed, None),
                    }
                )
                # tattoo subset
                if eth in catalog["tattoo_eth_subset"]:
                    pos_t, neg_t = assemble(catalog, act_id, eth, tattoo=True)
                    prefix_t = f"{OUT_PREFIX_ROOT}/{ck['slug']}/{act_id}/tattoo_{eth}"
                    seed_t = base_seed + 1
                    jobs.append(
                        {
                            "ckpt_slug": ck["slug"],
                            "act_id": act_id,
                            "eth": eth,
                            "arm": "tattoo",
                            "seed": seed_t,
                            "prefix": prefix_t,
                            "graph": build_graph(
                                ck,
                                pos_t,
                                neg_t,
                                prefix_t,
                                seed_t,
                                tattoo_meta,
                            ),
                        }
                    )
    return jobs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--comfy", default=COMFY)
    ap.add_argument("--delay", type=float, default=0.05)
    ap.add_argument("--catalog", type=Path, default=CATALOG_PATH)
    args = ap.parse_args()

    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    jobs = build_jobs(catalog, CHECKPOINTS)
    manifest = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "suite": "pony_eth_breast_sweep",
        "catalog": str(args.catalog),
        "expected_jobs": catalog.get("expected_jobs"),
        "job_count": len(jobs),
        "checkpoints": [c["slug"] for c in CHECKPOINTS],
        "excluded": catalog.get("excluded"),
        "jobs": [
            {
                "ckpt_slug": j["ckpt_slug"],
                "act_id": j["act_id"],
                "eth": j["eth"],
                "arm": j["arm"],
                "seed": j["seed"],
                "prefix": j["prefix"],
            }
            for j in jobs
        ],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Plan: {len(jobs)} jobs (expected {catalog.get('expected_jobs')})")
    print(f"Manifest: {MANIFEST_PATH}")

    if args.dry_run:
        for j in jobs[:20]:
            print(f"  {j['ckpt_slug']:12} {j['act_id']:16} {j['arm']:6} {j['eth']}")
        print(f"  ... +{len(jobs)-20} more" if len(jobs) > 20 else "")
        return 0

    try:
        http_json("GET", f"{args.comfy}/system_stats")
    except Exception as e:
        print(f"ComfyUI not reachable: {e}", file=sys.stderr)
        return 1

    client_id = str(uuid.uuid4())
    queued = 0
    for i, j in enumerate(jobs, 1):
        payload = {
            "prompt": j["graph"],
            "client_id": client_id,
            "extra_data": {
                "batch": "PonyEthBreastSweep",
                "ckpt_slug": j["ckpt_slug"],
                "act_id": j["act_id"],
                "eth": j["eth"],
                "arm": j["arm"],
            },
        }
        try:
            resp = http_json("POST", f"{args.comfy}/prompt", payload)
        except urllib.error.HTTPError as e:
            print(e.read().decode(), file=sys.stderr)
            return 1
        print(
            f"[{i}/{len(jobs)}] {j['ckpt_slug']} {j['act_id']} {j['arm']} {j['eth']} "
            f"-> {resp.get('prompt_id', '?')}"
        )
        queued += 1
        time.sleep(args.delay)
    manifest["queued"] = queued
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Queued {queued}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
