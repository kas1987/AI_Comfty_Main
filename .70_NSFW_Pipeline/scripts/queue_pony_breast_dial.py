#!/usr/bin/env python3
"""
Dial loop: fix breast hang under man's POV.

Diagnosis from failed MansPov/WeightAB:
- Upright cowgirl + toned → firm/perky even at :1.3
- Eth3Full hang worked when LEANING FORWARD (hands on chest)
- ethnicity_sweep uses: pendulous breasts hanging, breast ptosis

Strategy: breast tags early + lean-forward + ptosis/hanging + anti-perky neg.
No phone. Iterate rounds via --round N.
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
OUT_PREFIX_ROOT = "NSFW/Tests/PonyBreastDial"

sys.path.insert(0, str(SCRIPT_DIR))
from queue_pony_eth_breast_sweep import CHECKPOINTS, build_graph  # noqa: E402

SEED = 42042
FQ = "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw"
CHAR = (
    "1girl, 24, (light tan skin:1.1), mixed latina asian woman, "
    "long dark wavy hair, dark almond eyes, full lips"
)
CHAR_NEG = "(pale skin:1.15), (blonde hair:1.2), (blue eyes:1.1)"

# Core act that creates hang: MUST lean forward
LEAN_ACT = (
    "cowgirl, woman on top, (leaning forward:1.35), (hands on man's chest:1.25), "
    "breasts hanging toward viewer, vaginal penetration, looking down at viewer, "
    "man lying underneath, bedroom, exactly two people"
)

POV = (
    "man's point of view, first person view from below, "
    "viewer lying on back looking up, low angle"
)

DEVICE_NEG = (
    "(smartphone:1.5), (cellphone:1.5), (holding phone:1.5), (phone in hand:1.5), "
    "(camera in hand:1.4), (DSLR:1.3), (tripod:1.3)"
)
PERKY_NEG = (
    "(perky breasts:1.45), (firm breasts:1.35), (small breasts:1.4), "
    "(tiny breasts:1.3), (implants:1.35), (bolted on breasts:1.3), "
    "(perfect round breasts:1.25), (upturned breasts:1.25)"
)
BASE_NEG = (
    "score_6, score_5, score_4, worst quality, low quality, bad anatomy, extra limbs, "
    "bad hands, anime, cartoon, watermark, logo, text, deformed, mutated, plastic skin, "
    "doll-like, clothing, lingerie, extra people, upright sitting stiff pose"
)

ROUNDS = {
    # Round 1: prove hang under POV with lean + ptosis (no toned)
    1: [
        {
            "id": "r1_ptosis_hang",
            "breast": "(pendulous breasts hanging:1.4), (breast ptosis:1.35), soft hanging breasts",
            "body": "",
            "extra": "",
        },
        {
            "id": "r1_full_ptosis",
            "breast": "(full pendulous breasts:1.25), (pendulous breasts hanging:1.35), (breast ptosis:1.3)",
            "body": "",
            "extra": "",
        },
        {
            "id": "r1_saggy_ptosis",
            "breast": "(natural saggy breasts:1.3), (pendulous breasts hanging:1.35), (breast ptosis:1.3), teardrop breasts",
            "body": "",
            "extra": "",
        },
        {
            "id": "r1_heavy_soft",
            "breast": "(heavy soft breasts:1.3), (hanging breasts:1.35), (breast ptosis:1.35), natural breasts",
            "body": "",
            "extra": "",
        },
        {
            "id": "r1_mirror_lean",
            "breast": "(pendulous breasts hanging:1.35), (breast ptosis:1.3)",
            "body": "",
            "extra": "bedroom mirror behind bed, reflection visible, looking at viewer",
        },
        {
            "id": "r1_close_hang",
            "breast": "(pendulous breasts hanging:1.45), (breast ptosis:1.4), breasts filling foreground",
            "body": "",
            "extra": "extreme close-up from below, breasts close to camera",
        },
        {
            "id": "r1_toned_ptosis_13",
            "breast": "(full pendulous breasts:1.3), (pendulous breasts hanging:1.4), (breast ptosis:1.35)",
            "body": "toned stomach, slim waist",
            "extra": "",
        },
        {
            "id": "r1_eth3_winner_lean_pov",
            "breast": "(full pendulous breasts:1.1), pendulous breasts",
            "body": "",
            "extra": "",
        },
    ],
}


def http_json(method: str, url: str, payload: dict | None = None) -> dict:
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def assemble(v: dict) -> tuple[str, str]:
    # Breast EARLY — after quality, before char (CLIP priority)
    parts = [FQ, v["breast"]]
    if v.get("body"):
        parts.append(v["body"])
    parts.extend([CHAR, POV, LEAN_ACT])
    if v.get("extra"):
        parts.append(v["extra"])
    pos = ", ".join(p for p in parts if p)
    neg = ", ".join([BASE_NEG, CHAR_NEG, DEVICE_NEG, PERKY_NEG])
    return pos, neg


def main() -> int:
    dry = "--dry-run" in sys.argv
    round_n = 1
    for a in sys.argv[1:]:
        if a.startswith("--round="):
            round_n = int(a.split("=", 1)[1])
    variants = ROUNDS[round_n]
    ck = next(c for c in CHECKPOINTS if c["slug"] == "pony_v23")
    manifest_path = SCRIPT_DIR / f"nsfw_pony_breast_dial_r{round_n}_manifest.json"

    jobs = []
    for v in variants:
        pos, neg = assemble(v)
        prefix = f"{OUT_PREFIX_ROOT}/r{round_n}/{ck['slug']}/{v['id']}"
        jobs.append({**v, "prefix": prefix, "positive": pos, "negative": neg, "seed": SEED})

    print(f"Dial round {round_n}: {len(jobs)} jobs")
    print("KEY FIX: lean-forward + breast ptosis/hanging early + anti-perky neg")
    for j in jobs:
        print(f"  {j['id']:28} | {j['breast'][:70]}")

    manifest = {
        "suite": "pony_breast_dial",
        "round": round_n,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "diagnosis": "upright POV killed hang; lean+ptosis required",
        "jobs": [],
    }

    if dry:
        manifest_path.write_text(json.dumps(manifest | {"jobs": jobs}, indent=2), encoding="utf-8")
        print(f"Dry-run. {manifest_path}")
        return 0

    for i, j in enumerate(jobs, 1):
        graph = build_graph(ck, j["positive"], j["negative"], j["prefix"], j["seed"], None)
        client_id = str(uuid.uuid4())
        resp = http_json("POST", f"{COMFY}/prompt", {"prompt": graph, "client_id": client_id})
        pid = resp.get("prompt_id", "?")
        manifest["jobs"].append({**j, "prompt_id": pid, "client_id": client_id})
        print(f"[{i}/{len(jobs)}] {j['id']} -> {pid}")

    manifest["queued"] = len(jobs)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Queued {len(jobs)}. Manifest: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
