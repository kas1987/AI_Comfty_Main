#!/usr/bin/env python3
"""
Queue Pony LoRA full-catalog solo probes into ComfyUI (8188).

Solo one LoRA at a time + bare baselines per probe template, on pony_ultra /
pony_v23 / biglove. Catalog SoT: nsfw_pony_lora_catalog.json

Usage:
  python queue_pony_lora_catalog.py --dry-run
  python queue_pony_lora_catalog.py
  python queue_pony_lora_catalog.py --ckpt pony_ultra --category acts
  python queue_pony_lora_catalog.py --lora multiple_penetration --lora subtle_cum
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
PIPE = Path(r"D:\.000_AI\.70_NSFW_Pipeline")
SCRIPT_DIR = Path(__file__).resolve().parent
CATALOG_PATH = SCRIPT_DIR / "nsfw_pony_lora_catalog.json"
MANIFEST_PATH = SCRIPT_DIR / "nsfw_pony_lora_catalog_manifest.json"
ART_OUTPUT = Path(r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot")
OUT_PREFIX_ROOT = "NSFW/Tests/PonyLoraCatalog"

SEED = 42042
WIDTH, HEIGHT = 896, 1152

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
    },
    {
        "slug": "pony_v23",
        "label": "Pony Realism V23",
        "ckpt": r".01_Best\ponyRealism_V23.safetensors",
        "family": "pony",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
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
    """Catalog uses forward slashes; Comfy on Windows expects backslashes."""
    return rel_path.replace("/", "\\")


def build_graph(
    ckpt: dict,
    positive: str,
    negative: str,
    prefix: str,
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
                "lora_name": comfy_lora_name(lora["rel_path"]),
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
        "inputs": {"samples": ["5", 0], "vae": vae_ref},
    }
    nodes["7"] = {
        "class_type": "SaveImage",
        "inputs": {"filename_prefix": prefix, "images": ["6", 0]},
    }
    return nodes


def build_jobs(
    catalog: dict,
    ckpts: list[dict],
    lora_filter: set[str] | None,
    category_filter: set[str] | None,
    skip_baselines: bool,
) -> list[dict]:
    probes = catalog["probes"]
    negative = catalog["negative"]
    loras = [
        L
        for L in catalog["loras"]
        if L.get("status") == "queue"
        and (not lora_filter or L["id"] in lora_filter)
        and (not category_filter or L.get("category") in category_filter)
    ]

    needed_probes: set[str] = {L["probe_id"] for L in loras}
    jobs: list[dict] = []

    for ck in ckpts:
        if not skip_baselines:
            for pid in sorted(needed_probes):
                probe = probes[pid]
                prefix = f"{OUT_PREFIX_ROOT}/{ck['slug']}/_bare/{pid}"
                jobs.append(
                    {
                        "ckpt_slug": ck["slug"],
                        "lora_id": "_bare",
                        "category": "baseline",
                        "probe_id": pid,
                        "probe_name": probe["name"],
                        "look_for": probe["look_for"],
                        "strength_model": 0.0,
                        "rel_path": None,
                        "prefix": prefix,
                        "graph": build_graph(
                            ck, probe["positive"], negative, prefix, lora=None
                        ),
                    }
                )

        for L in loras:
            pid = L["probe_id"]
            probe = probes[pid]
            prefix = f"{OUT_PREFIX_ROOT}/{ck['slug']}/{L['id']}/{pid}"
            jobs.append(
                {
                    "ckpt_slug": ck["slug"],
                    "lora_id": L["id"],
                    "category": L["category"],
                    "probe_id": pid,
                    "probe_name": probe["name"],
                    "look_for": probe["look_for"],
                    "strength_model": L["strength_model"],
                    "rel_path": L["rel_path"],
                    "prefix": prefix,
                    "graph": build_graph(
                        ck, probe["positive"], negative, prefix, lora=L
                    ),
                }
            )
    return jobs


def verify_files(catalog: dict) -> list[str]:
    root = Path(catalog["root"])
    missing = []
    for L in catalog["loras"]:
        # rel_path is Pony/... under loras root's parent... catalog root IS Pony
        rel = L["rel_path"]
        if rel.startswith("Pony/") or rel.startswith("Pony\\"):
            disk = PIPE / "models" / "loras" / rel.replace("/", "\\")
        else:
            disk = root / rel.replace("/", "\\")
        if L.get("status") == "skip_corrupt":
            continue
        if not disk.is_file():
            missing.append(str(disk))
    return missing


def main() -> int:
    ap = argparse.ArgumentParser(description="Queue Pony LoRA catalog solo probes")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--ckpt", action="append", help="pony_ultra | pony_v23 | biglove")
    ap.add_argument("--lora", action="append", help="LoRA id from catalog")
    ap.add_argument(
        "--category",
        action="append",
        choices=["acts", "subtle", "anatomy", "fluid", "realism"],
    )
    ap.add_argument(
        "--skip-baselines",
        action="store_true",
        help="Do not queue bare probe baselines",
    )
    ap.add_argument("--comfy", default=COMFY)
    ap.add_argument("--delay", type=float, default=0.05)
    ap.add_argument("--catalog", type=Path, default=CATALOG_PATH)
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

    lora_filter = set(args.lora) if args.lora else None
    category_filter = set(args.category) if args.category else None
    if lora_filter:
        known = {L["id"] for L in catalog["loras"]}
        bad = lora_filter - known
        if bad:
            print("Unknown lora id:", ", ".join(sorted(bad)), file=sys.stderr)
            return 2

    jobs = build_jobs(
        catalog, ckpts, lora_filter, category_filter, args.skip_baselines
    )
    skipped = [L["id"] for L in catalog["loras"] if L.get("status") != "queue"]

    out_hint = ART_OUTPUT / OUT_PREFIX_ROOT.replace("/", "\\")
    manifest = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "suite": "pony_lora_catalog",
        "batch": "PonyLoraCatalog",
        "catalog": str(args.catalog),
        "comfy": args.comfy,
        "seed": SEED,
        "size": [WIDTH, HEIGHT],
        "output_root_hint": str(out_hint),
        "skipped_loras": skipped,
        "checkpoints": [
            {"slug": c["slug"], "label": c["label"], "ckpt": c["ckpt"]} for c in ckpts
        ],
        "jobs": [
            {
                "ckpt_slug": j["ckpt_slug"],
                "lora_id": j["lora_id"],
                "category": j["category"],
                "probe_id": j["probe_id"],
                "probe_name": j["probe_name"],
                "look_for": j["look_for"],
                "strength_model": j["strength_model"],
                "rel_path": j["rel_path"],
                "prefix": j["prefix"],
                "subfolder": "/".join(j["prefix"].split("/")[:-1]),
            }
            for j in jobs
        ],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    n_lora = sum(1 for j in jobs if j["lora_id"] != "_bare")
    n_bare = sum(1 for j in jobs if j["lora_id"] == "_bare")
    print(
        f"Plan: {len(ckpts)} ckpts x ({n_lora} lora jobs + {n_bare} bare baselines) = {len(jobs)} total"
    )
    if skipped:
        print(f"Skipped: {skipped}")
    print(f"Manifest: {MANIFEST_PATH}")
    print(f"Images -> {{Comfy output}}/{OUT_PREFIX_ROOT}/...")

    if args.dry_run:
        for j in jobs[:20]:
            lora_bit = j["lora_id"]
            print(f"  {j['ckpt_slug']:12} {lora_bit:28} {j['probe_id']}")
        if len(jobs) > 20:
            print(f"  ... +{len(jobs) - 20} more")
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
                "batch": "PonyLoraCatalog",
                "ckpt_slug": j["ckpt_slug"],
                "lora_id": j["lora_id"],
                "probe_id": j["probe_id"],
            },
        }
        try:
            resp = http_json("POST", f"{args.comfy}/prompt", payload)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            print(
                f"FAIL {j['ckpt_slug']} {j['lora_id']} {j['probe_id']}: HTTP {e.code}\n{body}",
                file=sys.stderr,
            )
            return 1
        print(
            f"[{i}/{len(jobs)}] queued {j['ckpt_slug']} / {j['lora_id']} / {j['probe_id']} -> {resp.get('prompt_id', '?')}"
        )
        queued += 1
        time.sleep(args.delay)

    manifest["queued"] = queued
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nQueued {queued} jobs.")
    print("Grade with nsfw_pony_lora_catalog_notes.json (effect / side_effects / keep_for).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
