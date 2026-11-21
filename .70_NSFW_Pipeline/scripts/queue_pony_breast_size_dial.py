#!/usr/bin/env python3
"""
Size dial — ease off dial-r1 overshoot (1.4 hanging + ptosis = too big).
Few simple formulas, same lean man-POV cowgirl, one eth (latina + EE).
Less stacking / less matrix sprawl.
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
MANIFEST_PATH = SCRIPT_DIR / "nsfw_pony_breast_size_dial_manifest.json"
OUT_PREFIX_ROOT = "NSFW/Tests/PonyBreastSizeDial"

sys.path.insert(0, str(SCRIPT_DIR))
from ethnicity_sweep import CHARACTERS  # noqa: E402
from queue_pony_eth_breast_sweep import (  # noqa: E402
    CHECKPOINTS,
    build_graph,
    strip_mass_breast_tags,
)

SEED = 42042
STRIP = [
    "large natural breasts",
    "heavy breasts",
    "heavy soft breasts",
    "large breasts",
    "huge breasts",
    "massive breasts",
    "enormous breasts",
]

# Fixed frame — only breast cue changes
LEAN_POV = (
    "man's point of view, first person view from below, viewer lying on back looking up, "
    "cowgirl, woman on top, (leaning forward:1.3), hands on man's chest, "
    "vaginal penetration, looking down at viewer, bedroom, exactly two people"
)
FQ = "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw"
NEG = (
    "score_6, score_5, score_4, worst quality, low quality, bad anatomy, extra limbs, "
    "bad hands, anime, cartoon, watermark, logo, text, deformed, mutated, plastic skin, "
    "doll-like, clothing, lingerie, extra people, "
    "(smartphone:1.5), (cellphone:1.5), (holding phone:1.5), "
    "(huge breasts:1.4), (gigantic breasts:1.35), (massive breasts:1.3), "
    "(hyper breasts:1.3), (implants:1.25)"
)

ETH = ["latina_curvy", "east_euro_blonde"]

# Simple single-cue or light pairs — no 3-stack overdrive
VARIANTS = [
    {"id": "s01_full_pend_11", "breast": "(full pendulous breasts:1.1)"},
    {"id": "s02_full_pend_12", "breast": "(full pendulous breasts:1.2)"},
    {"id": "s03_pend_hang_12", "breast": "(pendulous breasts hanging:1.2)"},
    {"id": "s04_pend_hang_125", "breast": "(pendulous breasts hanging:1.25)"},
    {"id": "s05_ptosis_12", "breast": "(breast ptosis:1.2), soft hanging breasts"},
    {"id": "s06_full_sag_11", "breast": "(full natural saggy breasts:1.1)"},
    {"id": "s07_pend_teardrop", "breast": "pendulous teardrop breasts"},
    {"id": "s08_soft_hang_full", "breast": "soft hanging full breasts"},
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
    jobs = []
    for eth in ETH:
        char = CHARACTERS[eth]
        char_pos = strip_mass_breast_tags(char["char"], STRIP)
        for v in VARIANTS:
            pos = ", ".join([FQ, v["breast"], char_pos, LEAN_POV])
            neg = ", ".join([NEG, char["neg_char"]])
            prefix = f"{OUT_PREFIX_ROOT}/{ck['slug']}/{eth}/{v['id']}"
            jobs.append(
                {
                    "eth": eth,
                    "variant_id": v["id"],
                    "breast": v["breast"],
                    "seed": SEED,
                    "prefix": prefix,
                    "positive": pos,
                    "negative": neg,
                }
            )

    print(f"Plan: {len(jobs)} = {len(ETH)} eth × {len(VARIANTS)} simple cues")
    print("Easing off: no 1.4 stacks, single/light breast cue only, lean POV fixed")
    for v in VARIANTS:
        print(f"  {v['id']:22} | {v['breast']}")

    manifest = {
        "suite": "pony_breast_size_dial",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "note": "dial r1 hang worked but size too big; simplify and ease weights",
        "cancelled_prior": "PonyBreastMansPovPos 48-job run cleared mid-queue",
        "jobs": [],
    }

    if dry:
        MANIFEST_PATH.write_text(json.dumps(manifest | {"jobs": jobs}, indent=2), encoding="utf-8")
        print(f"Dry-run. {MANIFEST_PATH}")
        return 0

    for i, j in enumerate(jobs, 1):
        graph = build_graph(ck, j["positive"], j["negative"], j["prefix"], j["seed"], None)
        client_id = str(uuid.uuid4())
        resp = http_json("POST", f"{COMFY}/prompt", {"prompt": graph, "client_id": client_id})
        pid = resp.get("prompt_id", "?")
        manifest["jobs"].append({**j, "prompt_id": pid, "client_id": client_id})
        print(f"[{i}/{len(jobs)}] {j['eth']} {j['variant_id']} -> {pid}")

    manifest["queued"] = len(jobs)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Queued {len(jobs)}. Manifest: {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
