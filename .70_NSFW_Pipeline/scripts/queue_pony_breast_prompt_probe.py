#!/usr/bin/env python3
"""
Small A/B probe: same eth/act/seed, vary breast prompt wording (~10 jobs).
Locks wording before full eth breast sweep.
"""
from __future__ import annotations

import json
import sys
import time
import uuid
import urllib.request
from pathlib import Path

COMFY = "http://127.0.0.1:8188"
SCRIPT_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = SCRIPT_DIR / "nsfw_pony_breast_prompt_probe_r2_manifest.json"
OUT_PREFIX_ROOT = "NSFW/Tests/PonyBreastPromptProbe/r2"

sys.path.insert(0, str(SCRIPT_DIR))
from ethnicity_sweep import CHARACTERS  # noqa: E402
from queue_pony_eth_breast_sweep import (  # noqa: E402
    CHECKPOINTS,
    build_graph,
    strip_mass_breast_tags,
)

STRIP = [
    "large natural breasts",
    "heavy breasts",
    "heavy soft breasts",
    "large breasts",
    "huge breasts",
    "massive breasts",
    "enormous breasts",
]

# Fixed frame so only breast wording changes
ETH = "east_euro_blonde"
SEED = 42042
ACT_POS = (
    "cinematic still, dramatic soft key light, shallow depth of field, "
    "photorealistic cowgirl finish pose, woman on top after climax, spent riding pose, "
    "vaginal penetration still joined, head tilted back, eyes half-closed, "
    "facing camera three-quarter, full body, man underneath, bedroom, exactly two people"
)
ACT_NEG = (
    "reverse cowgirl, mid-bounce action blur, camera tripod, photography equipment, "
    "wrong act, extra people, clothing, lingerie"
)
FQ_POS = "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw"
FQ_NEG = (
    "score_6, score_5, score_4, worst quality, low quality, bad anatomy, extra limbs, "
    "bad hands, anime, cartoon, watermark, logo, text, deformed, mutated, plastic skin, doll-like"
)

# Round 2: r1 v01–v05 were OK; fold in pendulous / teardrop shape without losing that base.
VARIANTS = [
    {
        "id": "r2_01_lns_teardrop",
        "pos": "large natural saggy breasts, teardrop breasts",
        "neg": "",
    },
    {
        "id": "r2_02_lns_pendulous",
        "pos": "large natural saggy breasts, pendulous breasts",
        "neg": "",
    },
    {
        "id": "r2_03_lns_teardrop_pendulous",
        "pos": "large natural saggy breasts, teardrop breasts, pendulous breasts",
        "neg": "",
    },
    {
        "id": "r2_04_large_saggy_teardrop",
        "pos": "large natural breasts, saggy breasts, teardrop breasts",
        "neg": "",
    },
    {
        "id": "r2_05_large_saggy_pendulous",
        "pos": "large natural breasts, saggy breasts, pendulous breasts",
        "neg": "",
    },
    {
        "id": "r2_06_lns_w12_teardrop",
        "pos": "(large natural saggy breasts:1.2), teardrop breasts",
        "neg": "",
    },
    {
        "id": "r2_07_lns_w12_pendulous",
        "pos": "(large natural saggy breasts:1.2), pendulous breasts",
        "neg": "",
    },
    {
        "id": "r2_08_lns_soft_teardrop",
        "pos": "large natural saggy breasts, soft teardrop breasts",
        "neg": "(huge breasts:1.3), (implants:1.25)",
    },
    {
        "id": "r2_09_lns_hanging_pendulous",
        "pos": "large natural saggy breasts, soft hanging pendulous breasts",
        "neg": "(huge breasts:1.3), (implants:1.25)",
    },
    {
        "id": "r2_10_lns_teardrop_soft_hang",
        "pos": "large natural saggy breasts, teardrop shape, soft hanging breasts",
        "neg": "(huge breasts:1.3), (implants:1.25)",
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


def main() -> int:
    dry = "--dry-run" in sys.argv
    ck = next(c for c in CHECKPOINTS if c["slug"] == "pony_v23")
    char = CHARACTERS[ETH]
    char_pos = strip_mass_breast_tags(char["char"], STRIP)

    jobs = []
    for v in VARIANTS:
        pos_parts = [FQ_POS, char_pos, v["pos"], ACT_POS]
        neg_parts = [FQ_NEG, char["neg_char"], v.get("neg") or "", ACT_NEG]
        positive = ", ".join(p for p in pos_parts if p)
        negative = ", ".join(p for p in neg_parts if p)
        prefix = f"{OUT_PREFIX_ROOT}/{ck['slug']}/{v['id']}"
        jobs.append(
            {
                "variant_id": v["id"],
                "breast_pos": v["pos"],
                "breast_neg": v.get("neg") or "",
                "ckpt_slug": ck["slug"],
                "eth": ETH,
                "seed": SEED,
                "prefix": prefix,
                "positive": positive,
                "negative": negative,
            }
        )

    manifest = {
        "suite": "pony_breast_prompt_probe",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "eth": ETH,
        "seed": SEED,
        "ckpt": ck["slug"],
        "act": "T2_Cowgirl_cinematic_finish",
        "note": "Same eth/act/seed; only breast wording varies. Grade sag vs mass.",
        "jobs": [],
    }

    print(f"Plan: {len(jobs)} breast-prompt probe jobs on {ck['slug']} / {ETH}")
    for j in jobs:
        print(f"  {j['variant_id']:32} | {j['breast_pos']}")

    if dry:
        MANIFEST_PATH.write_text(json.dumps(manifest | {"jobs": jobs}, indent=2), encoding="utf-8")
        print(f"Dry-run only. Manifest: {MANIFEST_PATH}")
        return 0

    queued = 0
    for i, j in enumerate(jobs, 1):
        graph = build_graph(ck, j["positive"], j["negative"], j["prefix"], j["seed"], None)
        client_id = str(uuid.uuid4())
        resp = http_json("POST", f"{COMFY}/prompt", {"prompt": graph, "client_id": client_id})
        pid = resp.get("prompt_id", "?")
        entry = {**j, "prompt_id": pid, "client_id": client_id}
        # drop full prompts from compact print list; keep in manifest
        manifest["jobs"].append(entry)
        print(f"[{i}/{len(jobs)}] {j['variant_id']} -> {pid}")
        queued += 1

    manifest["queued"] = queued
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Queued {queued}. Manifest: {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
