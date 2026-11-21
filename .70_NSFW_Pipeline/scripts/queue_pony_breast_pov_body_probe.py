#!/usr/bin/env python3
"""
Follow-on probe (runs after Eth3Full): lock (full pendulous breasts:1.1),
vary petite/toned body + POV phone-selfie framing.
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
MANIFEST_PATH = SCRIPT_DIR / "nsfw_pony_breast_pov_body_probe_manifest.json"
OUT_PREFIX_ROOT = "NSFW/Tests/PonyBreastPovBodyProbe"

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
    "wide hips",
]

BREAST = "(full pendulous breasts:1.1)"
ETH = "east_euro_blonde"
SEED = 42042

FQ_POS = "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw"
FQ_NEG = (
    "score_6, score_5, score_4, worst quality, low quality, bad anatomy, extra limbs, "
    "bad hands, anime, cartoon, watermark, logo, text, deformed, mutated, plastic skin, doll-like"
)

# Shared act skeleton — variants override camera / body
ACT_CORE = (
    "cowgirl finish pose, woman on top after climax, spent riding pose, "
    "vaginal penetration still joined, eyes half-closed, man underneath, bedroom, exactly two people"
)
ACT_NEG_BASE = (
    "reverse cowgirl, mid-bounce action blur, camera tripod, DSLR, photography studio, "
    "professional lighting rig, wrong act, extra people, clothing, lingerie, "
    "(huge breasts:1.3), (gigantic breasts:1.25)"
)

VARIANTS = [
    {
        "id": "b01_petite_pov_phone",
        "body": "petite body, slim waist, small frame",
        "cam": (
            "POV from below, phone selfie video still, handheld smartphone camera, "
            "slight fish-eye, looking down at viewer, arm extended holding phone out of frame, "
            "vertical phone framing, casual phone video quality, intimate POV"
        ),
        "neg_extra": "cinematic still, shallow depth of field, studio portrait, professional photo",
    },
    {
        "id": "b02_toned_pov_phone",
        "body": "toned body, slim athletic figure, flat stomach",
        "cam": (
            "POV from below, phone selfie video still, handheld smartphone camera, "
            "slight fish-eye, looking down at viewer, arm extended holding phone out of frame, "
            "vertical phone framing, casual phone video quality, intimate POV"
        ),
        "neg_extra": "cinematic still, shallow depth of field, studio portrait, professional photo",
    },
    {
        "id": "b03_petite_toned_pov_phone",
        "body": "petite toned body, slim waist, light muscle definition",
        "cam": (
            "POV from below, phone selfie video still, handheld smartphone camera, "
            "slight fish-eye, looking down at viewer, arm extended holding phone out of frame, "
            "vertical phone framing, casual phone video quality, intimate POV"
        ),
        "neg_extra": "cinematic still, shallow depth of field, studio portrait, professional photo",
    },
    {
        "id": "b04_petite_first_person_selfie",
        "body": "petite body, slim waist",
        "cam": (
            "first person POV, girlfriend selfie during sex, phone held in her hand visible at edge, "
            "looking into phone camera, mirrorless phone look, vertical 9:16 phone video frame, "
            "slight motion blur, bedroom selfie lighting"
        ),
        "neg_extra": "cinematic still, DSLR bokeh, movie lighting, tripod",
    },
    {
        "id": "b05_toned_first_person_selfie",
        "body": "toned slim body, athletic waist",
        "cam": (
            "first person POV, girlfriend selfie during sex, phone held in her hand visible at edge, "
            "looking into phone camera, mirrorless phone look, vertical 9:16 phone video frame, "
            "slight motion blur, bedroom selfie lighting"
        ),
        "neg_extra": "cinematic still, DSLR bokeh, movie lighting, tripod",
    },
    {
        "id": "b06_petite_pov_mans_view",
        "body": "petite body, slim frame",
        "cam": (
            "POV male looking up, woman riding on top facing down at camera, "
            "phone selfie from man lying underneath, amateur phone video, "
            "wide angle phone lens, close intimate framing, looking at viewer"
        ),
        "neg_extra": "cinematic still, shallow depth of field, studio portrait",
    },
    {
        "id": "b07_toned_pov_mans_view",
        "body": "toned body, slim athletic figure",
        "cam": (
            "POV male looking up, woman riding on top facing down at camera, "
            "phone selfie from man lying underneath, amateur phone video, "
            "wide angle phone lens, close intimate framing, looking at viewer"
        ),
        "neg_extra": "cinematic still, shallow depth of field, studio portrait",
    },
    {
        "id": "b08_petite_snapchat_selfie",
        "body": "petite body, slim waist, small frame",
        "cam": (
            "snapchat selfie style, front camera phone, arm-length selfie angle from above, "
            "woman on top leaning toward phone, amateur nudes video still, "
            "harsh phone flash optional soft room light, vertical phone crop"
        ),
        "neg_extra": "cinematic still, movie grade, DSLR, tripod, professional photo",
    },
    {
        "id": "b09_toned_snapchat_selfie",
        "body": "toned slim body, flat stomach",
        "cam": (
            "snapchat selfie style, front camera phone, arm-length selfie angle from above, "
            "woman on top leaning toward phone, amateur nudes video still, "
            "harsh phone flash optional soft room light, vertical phone crop"
        ),
        "neg_extra": "cinematic still, movie grade, DSLR, tripod, professional photo",
    },
    {
        "id": "b10_petite_toned_pov_close",
        "body": "petite toned body, slim waist",
        "cam": (
            "extreme close POV phone video, cowgirl from below, breasts hanging toward lens, "
            "handheld smartphone, amateur couple video, looking down at viewer, "
            "phone selfie aesthetic, slight fish-eye distortion"
        ),
        "neg_extra": "cinematic still, shallow depth of field, studio portrait, professional photo",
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
        pos = ", ".join(
            p
            for p in [FQ_POS, char_pos, v["body"], BREAST, v["cam"], ACT_CORE]
            if p
        )
        neg = ", ".join(
            p
            for p in [FQ_NEG, char["neg_char"], ACT_NEG_BASE, v.get("neg_extra") or ""]
            if p
        )
        prefix = f"{OUT_PREFIX_ROOT}/{ck['slug']}/{v['id']}"
        jobs.append(
            {
                "variant_id": v["id"],
                "body": v["body"],
                "cam": v["cam"],
                "breast": BREAST,
                "eth": ETH,
                "seed": SEED,
                "prefix": prefix,
                "positive": pos,
                "negative": neg,
            }
        )

    print(f"Plan: {len(jobs)} POV/body probe jobs (breast locked: {BREAST})")
    for j in jobs:
        print(f"  {j['variant_id']:28} | {j['body']}")

    manifest = {
        "suite": "pony_breast_pov_body_probe",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "eth": ETH,
        "seed": SEED,
        "breast_locked": BREAST,
        "note": "Appended after Eth3Full. Petite/toned + POV phone selfie. Do not clear Eth3Full queue.",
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
        print(f"[{i}/{len(jobs)}] {j['variant_id']} -> {pid}")

    manifest["queued"] = len(jobs)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Queued {len(jobs)} after current queue. Manifest: {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
