#!/usr/bin/env python3
"""
Quick A/B: toned+1.3 vs no-tone+1.1 vs unweighted pendulous teardrop.
Locks man's POV from below (no phone). EE + latina/asian mix.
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
MANIFEST_PATH = SCRIPT_DIR / "nsfw_pony_breast_weight_ab_manifest.json"
OUT_PREFIX_ROOT = "NSFW/Tests/PonyBreastWeightAB"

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
    "curvy body",
    "hourglass figure",
]

SEED = 42042
CAM = (
    "man's point of view, first person view from below, viewer lying on back looking up, "
    "woman straddling viewer, looking down at viewer, low angle, intimate framing"
)
ACT = (
    "cowgirl position, woman on top riding, vaginal penetration, "
    "spent finish pose, looking at viewer, man underneath, bedroom, exactly two people"
)
FQ_POS = "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw"
FQ_NEG = (
    "score_6, score_5, score_4, worst quality, low quality, bad anatomy, extra limbs, "
    "bad hands, anime, cartoon, watermark, logo, text, deformed, mutated, plastic skin, doll-like, "
    "(smartphone:1.5), (cellphone:1.5), (holding phone:1.5), (phone in hand:1.5), "
    "(camera in hand:1.4), (DSLR:1.3), (tripod:1.3), clothing, lingerie, extra people, "
    "(huge breasts:1.25), (gigantic breasts:1.2)"
)

CHARS = {
    "east_euro_blonde": {
        "pos": strip_mass_breast_tags(CHARACTERS["east_euro_blonde"]["char"], STRIP),
        "neg": CHARACTERS["east_euro_blonde"]["neg_char"],
    },
    "latina_asian_mix": {
        "pos": (
            "1girl, 24, (light tan skin:1.15), (warm golden complexion:1.05), "
            "mixed latina asian woman, filipina mexicana blend, exotic mixed features, "
            "long dark wavy hair, dark almond eyes, full lips, high cheekbones"
        ),
        "neg": "(pale skin:1.2), (very dark skin:1.15), (blonde hair:1.2), (blue eyes:1.1)",
    },
}

VARIANTS = [
    {
        "id": "toned_w13",
        "body": "toned body, slim waist, flat stomach, light muscle definition",
        "breast": "(full pendulous breasts:1.3)",
        "note": "toned needs higher weight — try 1.3",
    },
    {
        "id": "notone_w11",
        "body": "",
        "breast": "(full pendulous breasts:1.1)",
        "note": "no toned; prior Eth3Full winner weight",
    },
    {
        "id": "pend_teardrop_noweight",
        "body": "",
        "breast": "pendulous teardrop breasts",
        "note": "shape only, no weight, no full/large/toned",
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
    jobs = []
    for eth, ch in CHARS.items():
        for v in VARIANTS:
            parts = [FQ_POS, ch["pos"]]
            if v["body"]:
                parts.append(v["body"])
            parts.extend([v["breast"], CAM, ACT])
            pos = ", ".join(parts)
            neg = ", ".join([FQ_NEG, ch["neg"]])
            prefix = f"{OUT_PREFIX_ROOT}/{ck['slug']}/{eth}/{v['id']}"
            jobs.append(
                {
                    "variant_id": v["id"],
                    "eth": eth,
                    "body": v["body"] or "(none)",
                    "breast": v["breast"],
                    "note": v["note"],
                    "seed": SEED,
                    "prefix": prefix,
                    "positive": pos,
                    "negative": neg,
                }
            )

    print(f"Plan: {len(jobs)} = {len(CHARS)} eth × {len(VARIANTS)} variants")
    for v in VARIANTS:
        print(f"  {v['id']:22} | body={v['body'] or '(none)'} | {v['breast']}")

    manifest = {
        "suite": "pony_breast_weight_ab",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "cam": "mans_pov_below",
        "variants": VARIANTS,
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
    q = http_json("GET", f"{COMFY}/queue")
    print(
        f"Queued {len(jobs)}. Queue: running={len(q.get('queue_running',[]))} "
        f"pending={len(q.get('queue_pending',[]))}. Manifest: {MANIFEST_PATH}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
