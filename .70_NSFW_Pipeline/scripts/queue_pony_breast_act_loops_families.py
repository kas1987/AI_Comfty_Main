#!/usr/bin/env python3
"""
Same breast × act matrix on SDXL (ultra_bsy) + Illustrious (realism_bsy_il).
Family-correct quality prefixes (no Pony score_ tags on SDXL/IL).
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
MANIFEST_PATH = SCRIPT_DIR / "nsfw_breast_act_loops_families_manifest.json"
OUT_PREFIX_ROOT = "NSFW/Tests/BreastActLoopsFamilies"

sys.path.insert(0, str(SCRIPT_DIR))
from ethnicity_sweep import CHARACTERS  # noqa: E402
from queue_nsfw_challenges import CHECKPOINTS as ALL_CKPTS  # noqa: E402
from queue_pony_eth_breast_sweep import build_graph, strip_mass_breast_tags  # noqa: E402
from queue_pony_breast_act_loops import (  # noqa: E402
    ACTS,
    BREASTS_R1,
    ETH_R1,
    NEG_BASE,
    SEED,
    STRIP,
)

FAMILY_FQ = {
    "sdxl": "(RAW photo:1.2), photorealistic, detailed skin, muted colors, mid contrast, nsfw, explicit",
    "illustrious": (
        "masterpiece, best quality, realistic, photorealistic, "
        "muted colors, mid contrast, detailed, nsfw, explicit"
    ),
    "pony": "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
}

# Default: ultra_bsy + realism_bsy_il
DEFAULT_SLUGS = ["ultra_bsy", "realism_bsy_il"]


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
    slugs = list(DEFAULT_SLUGS)
    for a in sys.argv[1:]:
        if a.startswith("--ckpt="):
            slugs = [a.split("=", 1)[1]]
        if a == "--both":
            slugs = list(DEFAULT_SLUGS)

    ckpts = []
    for slug in slugs:
        ck = next((c for c in ALL_CKPTS if c["slug"] == slug), None)
        if not ck:
            print(f"Unknown ckpt {slug}", file=sys.stderr)
            return 1
        ckpts.append(ck)

    breasts = BREASTS_R1
    eth_pool = ETH_R1
    acts = ACTS

    jobs = []
    for ck in ckpts:
        fq = FAMILY_FQ[ck["family"]]
        for eth in eth_pool:
            char = CHARACTERS[eth]
            char_pos = strip_mass_breast_tags(char["char"], STRIP)
            for b in breasts:
                for act in acts:
                    pos = ", ".join([fq, b["pos"], char_pos, act["pos"]])
                    neg = ", ".join([NEG_BASE, char["neg_char"], act["neg"]])
                    prefix = (
                        f"{OUT_PREFIX_ROOT}/{ck['slug']}/{eth}/{act['id']}/{b['id']}"
                    )
                    jobs.append(
                        {
                            "ckpt_slug": ck["slug"],
                            "family": ck["family"],
                            "eth": eth,
                            "act": act["id"],
                            "breast_id": b["id"],
                            "breast": b["pos"],
                            "seed": SEED,
                            "prefix": prefix,
                            "positive": pos,
                            "negative": neg,
                            "_ck": ck,
                        }
                    )

    print(
        f"Plan: {len(jobs)} = {len(ckpts)} ckpt × {len(eth_pool)} eth × "
        f"{len(breasts)} breast × {len(acts)} acts"
    )
    print("Ckpts:", ", ".join(f"{c['slug']}({c['family']})" for c in ckpts))
    print("Breasts:", ", ".join(b["id"] for b in breasts))
    print("Acts:", ", ".join(a["id"] for a in acts))

    manifest = {
        "suite": "breast_act_loops_families",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "checkpoints": [c["slug"] for c in ckpts],
        "note": "Parity with PonyBreastActLoops/r1; compare breast cue hold across SDXL + IL",
        "jobs": [],
    }

    if dry:
        slim = [{k: j[k] for k in j if k != "_ck" and k not in ("positive", "negative")} for j in jobs]
        MANIFEST_PATH.write_text(json.dumps(manifest | {"jobs": slim}, indent=2), encoding="utf-8")
        print(f"Dry-run. {MANIFEST_PATH}")
        return 0

    for i, j in enumerate(jobs, 1):
        ck = j.pop("_ck")
        graph = build_graph(ck, j["positive"], j["negative"], j["prefix"], j["seed"], None)
        client_id = str(uuid.uuid4())
        resp = http_json("POST", f"{COMFY}/prompt", {"prompt": graph, "client_id": client_id})
        pid = resp.get("prompt_id", "?")
        manifest["jobs"].append({**j, "prompt_id": pid, "client_id": client_id})
        if i <= 4 or i == len(jobs) or i % 20 == 0:
            print(
                f"[{i}/{len(jobs)}] {j['ckpt_slug']:16} {j['eth']:18} "
                f"{j['act']:18} {j['breast_id']} -> {pid}"
            )

    manifest["queued"] = len(jobs)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    q = http_json("GET", f"{COMFY}/queue")
    print(
        f"Queued {len(jobs)}. Queue: running={len(q.get('queue_running',[]))} "
        f"pending={len(q.get('queue_pending',[]))}. Manifest: {MANIFEST_PATH}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
