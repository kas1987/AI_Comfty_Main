#!/usr/bin/env python3
"""
Breast cue × act loops. Grade between rounds; keep matrix small.

Round 1: 4 size-dial candidates × 5 acts × 2 eth = 40
Round 2: (edit BREASTS_R2 after grade) winners × more eth or refine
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
OUT_PREFIX_ROOT = "NSFW/Tests/PonyBreastActLoops"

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

FQ = "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw"
NEG_BASE = (
    "score_6, score_5, score_4, worst quality, low quality, bad anatomy, extra limbs, "
    "bad hands, anime, cartoon, watermark, logo, text, deformed, mutated, plastic skin, "
    "doll-like, clothing, lingerie, extra people, "
    "(smartphone:1.5), (cellphone:1.5), (holding phone:1.5), "
    "(huge breasts:1.4), (gigantic breasts:1.35), (massive breasts:1.3), (implants:1.25)"
)

# From size dial — moderate size, keep simple (no 1.4 stacks)
BREASTS_R1 = [
    {"id": "full_pend_11", "pos": "(full pendulous breasts:1.1)"},
    {"id": "pend_teardrop", "pos": "pendulous teardrop breasts"},
    {"id": "soft_hang_full", "pos": "soft hanging full breasts"},
    {"id": "full_sag_11", "pos": "(full natural saggy breasts:1.1)"},
]

# Filled after r1 grade
BREASTS_R2 = [
    {"id": "full_pend_11", "pos": "(full pendulous breasts:1.1)"},
    {"id": "pend_teardrop", "pos": "pendulous teardrop breasts"},
]

ETH_R1 = ["latina_curvy", "east_euro_blonde"]
ETH_R2 = ["latina_curvy", "latina_athletic", "east_euro_blonde", "nordic_blonde", "american_tan"]

# Different gravity / camera stress on breasts
ACTS = [
    {
        "id": "cowgirl_lean_pov",
        "pos": (
            "man's point of view, first person from below, viewer lying on back looking up, "
            "cowgirl, woman on top, (leaning forward:1.3), hands on man's chest, "
            "vaginal penetration, looking down at viewer, bedroom, exactly two people"
        ),
        "neg": "reverse cowgirl, blowjob, doggy",
        "tests": "hang toward lens",
    },
    {
        "id": "missionary_pov",
        "pos": (
            "man's point of view, first person looking down, "
            "missionary, man on top, woman on back, legs spread, "
            "natural breasts falling aside, vaginal penetration, looking at viewer, "
            "bedroom, exactly two people"
        ),
        "neg": "cowgirl, doggy, blowjob, woman on top",
        "tests": "side-spread / soft tissue on back",
    },
    {
        "id": "blowjob_pov",
        "pos": (
            "man's point of view, first person looking down, "
            "blowjob, woman kneeling, sucking cock, looking up at viewer, "
            "breasts hanging down, bedroom, exactly two people"
        ),
        "neg": "vaginal penetration, cowgirl, doggy",
        "tests": "hang while kneeling looking up",
    },
    {
        "id": "doggy_pov",
        "pos": (
            "man's point of view, first person from behind, "
            "doggy style, woman on all fours, vaginal penetration from behind, "
            "looking back over shoulder, side view of hanging breasts, "
            "bedroom, exactly two people"
        ),
        "neg": "cowgirl, missionary, blowjob, front view facing camera",
        "tests": "side hang on all fours",
    },
    {
        "id": "titjob_pov",
        "pos": (
            "man's point of view, first person from above, "
            "titjob, paizuri, cock between breasts, woman looking up at viewer, "
            "kneeling, bedroom, exactly two people"
        ),
        "neg": "vaginal penetration, cowgirl, doggy",
        "tests": "soft wrap / fullness without hyper size",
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
    round_n = 1
    for a in sys.argv[1:]:
        if a.startswith("--round="):
            round_n = int(a.split("=", 1)[1])

    breasts = BREASTS_R1 if round_n == 1 else BREASTS_R2
    eth_pool = ETH_R1 if round_n == 1 else ETH_R2
    # r2: only cowgirl+blowjob+doggy to cut jobs if eth expanded
    acts = ACTS if round_n == 1 else [a for a in ACTS if a["id"] in (
        "cowgirl_lean_pov", "blowjob_pov", "doggy_pov", "missionary_pov"
    )]

    ck = next(c for c in CHECKPOINTS if c["slug"] == "pony_v23")
    manifest_path = SCRIPT_DIR / f"nsfw_pony_breast_act_loops_r{round_n}_manifest.json"

    jobs = []
    for eth in eth_pool:
        char = CHARACTERS[eth]
        char_pos = strip_mass_breast_tags(char["char"], STRIP)
        for b in breasts:
            for act in acts:
                pos = ", ".join([FQ, b["pos"], char_pos, act["pos"]])
                neg = ", ".join([NEG_BASE, char["neg_char"], act["neg"]])
                prefix = (
                    f"{OUT_PREFIX_ROOT}/r{round_n}/{ck['slug']}/"
                    f"{eth}/{act['id']}/{b['id']}"
                )
                jobs.append(
                    {
                        "round": round_n,
                        "eth": eth,
                        "act": act["id"],
                        "breast_id": b["id"],
                        "breast": b["pos"],
                        "tests": act["tests"],
                        "seed": SEED,
                        "prefix": prefix,
                        "positive": pos,
                        "negative": neg,
                    }
                )

    print(
        f"Act-loop r{round_n}: {len(jobs)} = "
        f"{len(eth_pool)} eth × {len(breasts)} breast × {len(acts)} acts"
    )
    print("Breasts:", ", ".join(b["id"] for b in breasts))
    print("Acts:", ", ".join(a["id"] for a in acts))
    print("Eth:", ", ".join(eth_pool))

    manifest = {
        "suite": "pony_breast_act_loops",
        "round": round_n,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "breasts": breasts,
        "acts": [{"id": a["id"], "tests": a["tests"]} for a in acts],
        "ethnicity_pool": eth_pool,
        "jobs": [],
    }

    if dry:
        manifest_path.write_text(
            json.dumps(
                manifest
                | {
                    "jobs": [
                        {k: j[k] for k in ("eth", "act", "breast_id", "prefix")}
                        for j in jobs
                    ]
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"Dry-run. {manifest_path}")
        return 0

    for i, j in enumerate(jobs, 1):
        graph = build_graph(ck, j["positive"], j["negative"], j["prefix"], j["seed"], None)
        client_id = str(uuid.uuid4())
        resp = http_json("POST", f"{COMFY}/prompt", {"prompt": graph, "client_id": client_id})
        pid = resp.get("prompt_id", "?")
        manifest["jobs"].append({**j, "prompt_id": pid, "client_id": client_id})
        if i <= 5 or i == len(jobs) or i % 10 == 0:
            print(f"[{i}/{len(jobs)}] {j['eth']} / {j['act']} / {j['breast_id']} -> {pid}")

    manifest["queued"] = len(jobs)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Queued {len(jobs)}. Manifest: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
