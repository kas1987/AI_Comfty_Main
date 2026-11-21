#!/usr/bin/env python3
"""
Queue Pony group LoRA × ethnicity × seed matrix into ComfyUI (8188).

16 cells × pony_ultra/v23/biglove × 2 random seeds = 96 jobs.
Each job draws a random ethnicity card from ethnicity_sweep.CHARACTERS.

Catalog SoT: nsfw_pony_group_lora_matrix.json

Usage:
  python queue_pony_group_lora_matrix.py --dry-run
  python queue_pony_group_lora_matrix.py
  python queue_pony_group_lora_matrix.py --ckpt pony_v23 --act G_DP
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
import uuid
import urllib.error
import urllib.request
from pathlib import Path

COMFY = "http://127.0.0.1:8188"
PIPE = Path(r"D:\.000_AI\.70_NSFW_Pipeline")
SCRIPT_DIR = Path(__file__).resolve().parent
CATALOG_PATH = SCRIPT_DIR / "nsfw_pony_group_lora_matrix.json"
MANIFEST_PATH = SCRIPT_DIR / "nsfw_pony_group_lora_matrix_manifest.json"
ART_OUTPUT = Path(r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot")
OUT_PREFIX_ROOT = "NSFW/Tests/PonyGroupLoraMatrix"
WIDTH, HEIGHT = 896, 1152

# Import ethnicity cards
sys.path.insert(0, str(SCRIPT_DIR))
from ethnicity_sweep import CHARACTERS  # noqa: E402

CHECKPOINTS = [
    {
        "slug": "pony_ultra",
        "label": "Pony Realism ULTRA",
        "ckpt": r"Pony\ponyRealism_V23ULTRA.safetensors",
        "family": "pony",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "clip_skip": None,
    },
    {
        "slug": "pony_v23",
        "label": "Pony Realism V23",
        "ckpt": r"Pony\ponyRealism_V23.safetensors",
        "family": "pony",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "clip_skip": None,
    },
    {
        "slug": "biglove",
        "label": "bigLove photo5",
        "ckpt": r"Pony\bigLove_photo5.safetensors",
        "family": "pony",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "clip_skip": None,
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


def comfy_lora_name(rel_path: str) -> str:
    return rel_path.replace("/", "\\")


def resolve_lora_disk(rel_path: str) -> Path:
    return PIPE / "models" / "loras" / rel_path.replace("/", "\\")


def resolve_lora_rel(rel_path: str) -> str | None:
    p = resolve_lora_disk(rel_path)
    if p.is_file():
        return rel_path

    root = PIPE / "models" / "loras"
    name = Path(rel_path).name
    matches = sorted(root.rglob(name))
    if matches:
        return matches[0].relative_to(root).as_posix()
    return None


def pick_lora_def(catalog: dict, lora_id: str) -> dict:
    meta = catalog["loras"][lora_id]
    rel = resolve_lora_rel(meta["rel_path"])
    if not rel:
        fb = meta.get("fallback")
        if fb:
            rel = resolve_lora_rel(fb)
        else:
            rel = None
        if not rel:
            raise FileNotFoundError(f"LoRA missing: {meta['rel_path']}")
    return {
        "id": lora_id,
        "rel_path": rel,
        "strength_model": float(meta["strength_model"]),
        "strength_clip": float(meta["strength_clip"]),
    }


def build_graph(
    ckpt: dict,
    positive: str,
    negative: str,
    prefix: str,
    seed: int,
    lora_stack: list[dict],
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

    if ckpt.get("clip_skip") is not None:
        nodes["2"] = {
            "class_type": "CLIPSetLastLayer",
            "inputs": {
                "clip": clip_ref,
                "stop_at_clip_layer": int(ckpt["clip_skip"]),
            },
        }
        clip_ref = ["2", 0]

    for i, L in enumerate(lora_stack):
        nid = str(10 + i)
        nodes[nid] = {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": comfy_lora_name(L["rel_path"]),
                "strength_model": float(L["strength_model"]),
                "strength_clip": float(L["strength_clip"]),
                "model": model_ref,
                "clip": clip_ref,
            },
        }
        model_ref = [nid, 0]
        clip_ref = [nid, 1]

    nodes["20"] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": positive, "clip": clip_ref},
    }
    nodes["21"] = {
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
            "positive": ["20", 0],
            "negative": ["21", 0],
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


def assemble_prompts(catalog: dict, act_id: str, eth_key: str) -> tuple[str, str]:
    fq = catalog["family_quality"]
    probe = catalog["probes"][act_id]
    char = CHARACTERS[eth_key]
    positive = ", ".join(
        [
            fq["positive"],
            char["char"],
            probe["act_positive"],
        ]
    )
    negative = ", ".join(
        [
            fq["negative"],
            char["neg_char"],
            probe["act_negative"],
        ]
    )
    return positive, negative


def verify_files(catalog: dict) -> list[str]:
    missing = []
    for lid, meta in catalog["loras"].items():
        if resolve_lora_rel(meta["rel_path"]):
            continue
        fb = meta.get("fallback")
        if fb and resolve_lora_rel(fb):
            continue
        missing.append(f"{lid}: {meta['rel_path']}")
    return missing


def build_jobs(
    catalog: dict,
    ckpts: list[dict],
    act_filter: set[str] | None,
    arm_filter: set[str] | None,
) -> list[dict]:
    rng = random.Random(int(catalog["matrix_master_seed"]))
    eth_pool = list(catalog["ethnicity_pool"])
    for k in eth_pool:
        if k not in CHARACTERS:
            raise KeyError(f"ethnicity_pool key missing from CHARACTERS: {k}")

    seeds_per = int(catalog.get("seeds_per_cell", 2))
    jobs: list[dict] = []

    for ck in ckpts:
        for cell in catalog["cells"]:
            act_id = cell["act"]
            arm = cell["arm"]
            if act_filter and act_id not in act_filter:
                continue
            if arm_filter and arm not in arm_filter:
                continue

            stack = [pick_lora_def(catalog, lid) for lid in cell["loras"]]

            for _ in range(seeds_per):
                eth = rng.choice(eth_pool)
                seed = rng.randint(1, 2_147_483_647)
                positive, negative = assemble_prompts(catalog, act_id, eth)
                prefix = (
                    f"{OUT_PREFIX_ROOT}/{ck['slug']}/{act_id}/"
                    f"{arm}_{eth}_s{seed}"
                )
                jobs.append(
                    {
                        "ckpt_slug": ck["slug"],
                        "act_id": act_id,
                        "arm": arm,
                        "eth": eth,
                        "eth_label": CHARACTERS[eth]["label"],
                        "seed": seed,
                        "loras": [
                            {
                                "id": L["id"],
                                "rel_path": L["rel_path"],
                                "strength_model": L["strength_model"],
                            }
                            for L in stack
                        ],
                        "prefix": prefix,
                        "positive": positive,
                        "negative": negative,
                        "graph": build_graph(
                            ck, positive, negative, prefix, seed, stack
                        ),
                    }
                )
    return jobs


def main() -> int:
    ap = argparse.ArgumentParser(description="Queue Pony group LoRA eth×seed matrix")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--ckpt", action="append", help="pony_ultra | pony_v23 | biglove")
    ap.add_argument("--act", action="append", help="G_DP | G_DAP | G_DualFacial | G_SpitRoast")
    ap.add_argument("--arm", action="append", help="cell arm id e.g. multiple_penetration")
    ap.add_argument("--comfy", default=COMFY)
    ap.add_argument("--delay", type=float, default=0.05)
    ap.add_argument("--catalog", type=Path, default=CATALOG_PATH)
    ap.add_argument(
        "--preferred-pony-settings",
        action="store_true",
        help="Use newer Pony lock: dpmpp_2m/karras, 28 steps, CFG 6.5, clip skip 2",
    )
    args = ap.parse_args()

    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    missing = verify_files(catalog)
    if missing:
        print("Missing LoRA files:", file=sys.stderr)
        for m in missing:
            print(f"  {m}", file=sys.stderr)
        return 2

    ckpts = list(CHECKPOINTS)
    if args.ckpt:
        wanted = set(args.ckpt)
        ckpts = [c for c in ckpts if c["slug"] in wanted]
        bad = wanted - {c["slug"] for c in ckpts}
        if bad:
            print("Unknown ckpt:", ", ".join(sorted(bad)), file=sys.stderr)
            return 2
    if args.preferred_pony_settings:
        ckpts = [
            {
                **c,
                "steps": 28,
                "cfg": 6.5,
                "sampler": "dpmpp_2m",
                "scheduler": "karras",
                "clip_skip": -2,
            }
            if c["slug"] in {"pony_ultra", "pony_v23"} else c
            for c in ckpts
        ]

    act_filter = set(args.act) if args.act else None
    arm_filter = set(args.arm) if args.arm else None
    if act_filter:
        known = set(catalog["probes"])
        bad = act_filter - known
        if bad:
            print("Unknown act:", ", ".join(sorted(bad)), file=sys.stderr)
            return 2
    if arm_filter:
        known_arms = {c["arm"] for c in catalog["cells"]}
        bad = arm_filter - known_arms
        if bad:
            print("Unknown arm:", ", ".join(sorted(bad)), file=sys.stderr)
            return 2

    jobs = build_jobs(catalog, ckpts, act_filter, arm_filter)
    out_hint = ART_OUTPUT / OUT_PREFIX_ROOT.replace("/", "\\")

    manifest = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "suite": "pony_group_lora_matrix",
        "batch": "PonyGroupLoraMatrix",
        "catalog": str(args.catalog),
        "comfy": args.comfy,
        "matrix_master_seed": catalog["matrix_master_seed"],
        "seeds_per_cell": catalog["seeds_per_cell"],
        "size": [WIDTH, HEIGHT],
        "output_root_hint": str(out_hint),
        "matrix_framing": catalog.get("matrix_framing"),
        "checkpoints": [
            {"slug": c["slug"], "label": c["label"], "ckpt": c["ckpt"]} for c in ckpts
        ],
        "expected_jobs": catalog.get("expected_jobs"),
        "job_count": len(jobs),
        "jobs": [
            {
                "ckpt_slug": j["ckpt_slug"],
                "act_id": j["act_id"],
                "arm": j["arm"],
                "eth": j["eth"],
                "eth_label": j["eth_label"],
                "seed": j["seed"],
                "loras": j["loras"],
                "prefix": j["prefix"],
                "subfolder": "/".join(j["prefix"].split("/")[:-1]),
            }
            for j in jobs
        ],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(
        f"Plan: {len(ckpts)} ckpts × cells × {catalog['seeds_per_cell']} seeds "
        f"= {len(jobs)} jobs (expected {catalog.get('expected_jobs')})"
    )
    print(f"Manifest: {MANIFEST_PATH}")
    print(f"Images -> {{Comfy output}}/{OUT_PREFIX_ROOT}/...")

    if args.dry_run:
        for j in jobs[:30]:
            lora_s = "+".join(L["id"] for L in j["loras"]) or "_bare"
            print(
                f"  {j['ckpt_slug']:12} {j['act_id']:14} {j['arm']:28} "
                f"{j['eth']:22} s={j['seed']} [{lora_s}]"
            )
        if len(jobs) > 30:
            print(f"  ... +{len(jobs) - 30} more")
        return 0

    try:
        http_json("GET", f"{args.comfy}/system_stats")
    except Exception as e:
        print(f"ComfyUI not reachable at {args.comfy}: {e}", file=sys.stderr)
        return 1

    client_id = str(uuid.uuid4())
    queued = 0
    for i, j in enumerate(jobs, 1):
        payload = {
            "prompt": j["graph"],
            "client_id": client_id,
            "extra_data": {
                "batch": "PonyGroupLoraMatrix",
                "ckpt_slug": j["ckpt_slug"],
                "act_id": j["act_id"],
                "arm": j["arm"],
                "eth": j["eth"],
                "seed": j["seed"],
            },
        }
        try:
            resp = http_json("POST", f"{args.comfy}/prompt", payload)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            print(
                f"FAIL {j['ckpt_slug']} {j['act_id']} {j['arm']}: HTTP {e.code}\n{body}",
                file=sys.stderr,
            )
            return 1
        print(
            f"[{i}/{len(jobs)}] queued {j['ckpt_slug']} / {j['act_id']} / {j['arm']} / "
            f"{j['eth']} / s={j['seed']} -> {resp.get('prompt_id', '?')}"
        )
        queued += 1
        time.sleep(args.delay)

    manifest["queued"] = queued
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nQueued {queued} jobs.")
    print("Grade into nsfw_pony_group_lora_matrix_notes.json after renders.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
