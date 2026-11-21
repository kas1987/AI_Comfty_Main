#!/usr/bin/env python3
"""
Queue Pony look-LoRA × strong-act matrix into ComfyUI (8188).

Solo one look LoRA at a time on T2L5_Cowgirl / T2L5_Facial / T3L6_SpitRoast,
on pony_v23 + pony_ultra. LoRAs live under Models/loras (not Pipeline).

Catalog SoT: nsfw_pony_look_lora_catalog.json

Usage:
  python queue_pony_look_lora_catalog.py --dry-run
  python queue_pony_look_lora_catalog.py
  python queue_pony_look_lora_catalog.py --ckpt pony_v23 --category skin
  python queue_pony_look_lora_catalog.py --act T2L5_Cowgirl --lora archetype_goth_pn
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
MODELS_LORAS = Path(r"D:\.000_AI\Models\loras")
SCRIPT_DIR = Path(__file__).resolve().parent
CATALOG_PATH = SCRIPT_DIR / "nsfw_pony_look_lora_catalog.json"
MANIFEST_PATH = SCRIPT_DIR / "nsfw_pony_look_lora_catalog_manifest.json"
ART_OUTPUT = Path(r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot")
OUT_PREFIX_ROOT = "NSFW/Tests/PonyLookLoraCatalog"

SEED = 42042
WIDTH, HEIGHT = 896, 1152

CHECKPOINTS = [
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
        "slug": "pony_ultra",
        "label": "Pony Realism ULTRA",
        "ckpt": r"Pony\ponyRealism_V23ULTRA.safetensors",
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


def probe_negative(catalog: dict, probe: dict) -> str:
    return probe.get("negative") or catalog.get("negative", "")


def build_jobs(
    catalog: dict,
    ckpts: list[dict],
    lora_filter: set[str] | None,
    category_filter: set[str] | None,
    act_filter: set[str] | None,
    skip_baselines: bool,
) -> list[dict]:
    probes = catalog["probes"]
    act_ids = list(catalog.get("act_ids") or probes.keys())
    if act_filter:
        act_ids = [a for a in act_ids if a in act_filter]

    loras = [
        L
        for L in catalog["loras"]
        if L.get("status") == "queue"
        and (not lora_filter or L["id"] in lora_filter)
        and (not category_filter or L.get("category") in category_filter)
    ]

    jobs: list[dict] = []

    for ck in ckpts:
        if not skip_baselines:
            for aid in act_ids:
                probe = probes[aid]
                prefix = f"{OUT_PREFIX_ROOT}/{ck['slug']}/_bare/{aid}"
                neg = probe_negative(catalog, probe)
                jobs.append(
                    {
                        "ckpt_slug": ck["slug"],
                        "lora_id": "_bare",
                        "category": "baseline",
                        "act_id": aid,
                        "probe_name": probe["name"],
                        "look_for": probe["look_for"],
                        "strength_model": 0.0,
                        "rel_path": None,
                        "prefix": prefix,
                        "graph": build_graph(
                            ck, probe["positive"], neg, prefix, lora=None
                        ),
                    }
                )

        for L in loras:
            L_acts = L.get("acts") or act_ids
            for aid in act_ids:
                if aid not in L_acts:
                    continue
                probe = probes[aid]
                prefix = f"{OUT_PREFIX_ROOT}/{ck['slug']}/{aid}/{L['id']}"
                neg = probe_negative(catalog, probe)
                jobs.append(
                    {
                        "ckpt_slug": ck["slug"],
                        "lora_id": L["id"],
                        "category": L["category"],
                        "act_id": aid,
                        "probe_name": probe["name"],
                        "look_for": probe["look_for"],
                        "strength_model": L["strength_model"],
                        "rel_path": L["rel_path"],
                        "prefix": prefix,
                        "graph": build_graph(
                            ck, probe["positive"], neg, prefix, lora=L
                        ),
                    }
                )
    return jobs


def verify_files(catalog: dict) -> list[str]:
    root = Path(catalog["root"])
    missing = []
    for L in catalog["loras"]:
        if L.get("status") == "skip_corrupt":
            continue
        rel = L["rel_path"].replace("/", "\\")
        disk = root / rel
        if not disk.is_file():
            # also try MODELS_LORAS explicitly
            alt = MODELS_LORAS / rel
            if not alt.is_file():
                missing.append(str(disk))
    return missing


def main() -> int:
    ap = argparse.ArgumentParser(description="Queue Pony look-LoRA strong-act matrix")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--ckpt", action="append", help="pony_v23 | pony_ultra")
    ap.add_argument("--lora", action="append", help="LoRA id from catalog")
    ap.add_argument(
        "--category",
        action="append",
        choices=["archetype", "realism", "skin", "style"],
    )
    ap.add_argument(
        "--act",
        action="append",
        help="T2L5_Cowgirl | T2L5_Facial | T3L6_SpitRoast",
    )
    ap.add_argument(
        "--skip-baselines",
        action="store_true",
        help="Do not queue bare act baselines",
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
    act_filter = set(args.act) if args.act else None
    if lora_filter:
        known = {L["id"] for L in catalog["loras"]}
        bad = lora_filter - known
        if bad:
            print("Unknown lora id:", ", ".join(sorted(bad)), file=sys.stderr)
            return 2
    if act_filter:
        known_acts = set(catalog.get("act_ids") or catalog["probes"].keys())
        bad = act_filter - known_acts
        if bad:
            print("Unknown act id:", ", ".join(sorted(bad)), file=sys.stderr)
            return 2

    jobs = build_jobs(
        catalog,
        ckpts,
        lora_filter,
        category_filter,
        act_filter,
        args.skip_baselines,
    )
    skipped = [L["id"] for L in catalog["loras"] if L.get("status") != "queue"]

    out_hint = ART_OUTPUT / OUT_PREFIX_ROOT.replace("/", "\\")
    manifest = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "suite": "pony_look_lora_catalog",
        "batch": "PonyLookLoraCatalog",
        "catalog": str(args.catalog),
        "comfy": args.comfy,
        "seed": SEED,
        "size": [WIDTH, HEIGHT],
        "output_root_hint": str(out_hint),
        "skipped_loras": skipped,
        "matrix_framing": catalog.get("matrix_framing"),
        "checkpoints": [
            {"slug": c["slug"], "label": c["label"], "ckpt": c["ckpt"]} for c in ckpts
        ],
        "jobs": [
            {
                "ckpt_slug": j["ckpt_slug"],
                "lora_id": j["lora_id"],
                "category": j["category"],
                "act_id": j["act_id"],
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
        for j in jobs[:24]:
            print(f"  {j['ckpt_slug']:12} {j['lora_id']:40} {j['act_id']}")
        if len(jobs) > 24:
            print(f"  ... +{len(jobs) - 24} more")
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
                "batch": "PonyLookLoraCatalog",
                "ckpt_slug": j["ckpt_slug"],
                "lora_id": j["lora_id"],
                "act_id": j["act_id"],
            },
        }
        try:
            resp = http_json("POST", f"{args.comfy}/prompt", payload)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            print(
                f"FAIL {j['ckpt_slug']} {j['lora_id']} {j['act_id']}: HTTP {e.code}\n{body}",
                file=sys.stderr,
            )
            return 1
        print(
            f"[{i}/{len(jobs)}] queued {j['ckpt_slug']} / {j['lora_id']} / {j['act_id']} -> {resp.get('prompt_id', '?')}"
        )
        queued += 1
        time.sleep(args.delay)

    manifest["queued"] = queued
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nQueued {queued} jobs.")
    print("Grade with nsfw_pony_look_lora_catalog_notes.json (look lift / act_ok / keep_for).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
