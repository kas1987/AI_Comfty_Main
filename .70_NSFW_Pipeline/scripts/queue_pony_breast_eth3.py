#!/usr/bin/env python3
"""
15 eth × 3 breast-prompt variants (pony_v23, T2 cinematic finish, bare).
No 'large' — test 'full' + pendulous (size word was eth-hostile).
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
MANIFEST_PATH = SCRIPT_DIR / "nsfw_pony_breast_eth3_full_manifest.json"
CATALOG_PATH = SCRIPT_DIR / "nsfw_pony_eth_breast_sweep.json"
OUT_PREFIX_ROOT = "NSFW/Tests/PonyBreastEth3Full"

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

VARIANTS = [
    {
        "id": "full_pend",
        "pos": "full pendulous breasts",
        "neg": "",
        "note": "plain full+pendulous — no large",
    },
    {
        "id": "w11_full_pend",
        "pos": "(full pendulous breasts:1.1)",
        "neg": "",
        "note": "weighted 1.1 full pendulous",
    },
    {
        "id": "w11_full_sag_pend",
        "pos": "(full natural saggy breasts:1.1), pendulous breasts",
        "neg": "",
        "note": "1.1 full natural saggy + pendulous (large removed)",
    },
]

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
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    eth_pool = catalog["ethnicity_pool"]
    ck = next(c for c in CHECKPOINTS if c["slug"] == "pony_v23")

    jobs = []
    for eth in eth_pool:
        char = CHARACTERS[eth]
        char_pos = strip_mass_breast_tags(char["char"], STRIP)
        for v in VARIANTS:
            pos = ", ".join(
                p for p in [FQ_POS, char_pos, v["pos"], ACT_POS] if p
            )
            neg = ", ".join(
                p for p in [FQ_NEG, char["neg_char"], v.get("neg") or "", ACT_NEG] if p
            )
            prefix = f"{OUT_PREFIX_ROOT}/{ck['slug']}/{v['id']}/{eth}"
            jobs.append(
                {
                    "variant_id": v["id"],
                    "breast_pos": v["pos"],
                    "eth": eth,
                    "ckpt_slug": ck["slug"],
                    "seed": SEED,
                    "prefix": prefix,
                    "positive": pos,
                    "negative": neg,
                }
            )

    expected = len(eth_pool) * len(VARIANTS)
    print(f"Plan: {len(jobs)} jobs (expected {expected} = {len(eth_pool)} eth × {len(VARIANTS)} variants)")
    for v in VARIANTS:
        print(f"  {v['id']:12} | {v['pos']}")

    manifest = {
        "suite": "pony_breast_eth3",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "ckpt": ck["slug"],
        "act": "T2_Cowgirl_cinematic_finish",
        "seed": SEED,
        "ethnicity_pool": eth_pool,
        "variants": VARIANTS,
        "note": "large was eth-hostile; retry with full pendulous / weighted full.",
        "jobs": [],
    }

    if dry:
        manifest["jobs"] = [
            {k: j[k] for k in ("variant_id", "eth", "prefix", "breast_pos")} for j in jobs
        ]
        MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"Dry-run. Manifest: {MANIFEST_PATH}")
        return 0

    queued = 0
    for i, j in enumerate(jobs, 1):
        graph = build_graph(ck, j["positive"], j["negative"], j["prefix"], j["seed"], None)
        client_id = str(uuid.uuid4())
        resp = http_json("POST", f"{COMFY}/prompt", {"prompt": graph, "client_id": client_id})
        pid = resp.get("prompt_id", "?")
        manifest["jobs"].append({**j, "prompt_id": pid, "client_id": client_id})
        print(f"[{i}/{len(jobs)}] {j['variant_id']:10} {j['eth']} -> {pid}")
        queued += 1

    manifest["queued"] = queued
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Queued {queued}. Manifest: {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
