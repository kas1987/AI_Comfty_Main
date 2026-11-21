#!/usr/bin/env python3
"""
Exotic / mixed-ethnicity probe appended after Eth3Full + POV body probe.
Locks: (full pendulous breasts:1.1) + petite-toned + POV phone selfie.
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
MANIFEST_PATH = SCRIPT_DIR / "nsfw_pony_breast_exotic_mix_probe_manifest.json"
OUT_PREFIX_ROOT = "NSFW/Tests/PonyBreastExoticMix"

sys.path.insert(0, str(SCRIPT_DIR))
from queue_pony_eth_breast_sweep import CHECKPOINTS, build_graph  # noqa: E402

BREAST = "(full pendulous breasts:1.1)"
BODY = "petite toned body, slim waist, light muscle definition"
CAM = (
    "POV from below, phone selfie video still, handheld smartphone camera, "
    "slight fish-eye, looking down at viewer, arm extended holding phone out of frame, "
    "vertical phone framing, casual phone video quality, intimate POV"
)
ACT_CORE = (
    "cowgirl finish pose, woman on top after climax, spent riding pose, "
    "vaginal penetration still joined, eyes half-closed, man underneath, bedroom, exactly two people"
)
SEED = 42042

FQ_POS = "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw"
FQ_NEG = (
    "score_6, score_5, score_4, worst quality, low quality, bad anatomy, extra limbs, "
    "bad hands, anime, cartoon, watermark, logo, text, deformed, mutated, plastic skin, doll-like, "
    "cinematic still, shallow depth of field, studio portrait, professional photo, "
    "camera tripod, DSLR, photography studio, (huge breasts:1.3), (gigantic breasts:1.25), "
    "clothing, lingerie, extra people"
)

# Hand-built exotic blends (past favor: mixed heritage / unexpected feature combos)
MIXES = [
    {
        "id": "x01_latina_asian",
        "char": (
            "1girl, 24, (light tan skin:1.15), (warm golden complexion:1.05), "
            "mixed latina asian woman, filipina mexicana blend, exotic mixed features, "
            "long dark wavy hair, dark almond eyes, full lips, high cheekbones"
        ),
        "neg": "(pale skin:1.2), (very dark skin:1.15), (blonde hair:1.2), (blue eyes:1.1)",
    },
    {
        "id": "x02_black_latina",
        "char": (
            "1girl, 25, (medium brown skin:1.2), (warm bronze complexion:1.1), "
            "mixed black latina woman, afro-latina, exotic mixed heritage, "
            "long curly dark hair, brown eyes, full lips, defined cheekbones"
        ),
        "neg": "(pale skin:1.3), (fair skin:1.25), (blonde hair:1.2), (blue eyes:1.15)",
    },
    {
        "id": "x03_indo_caribbean",
        "char": (
            "1girl, 24, (medium brown skin:1.15), (warm amber complexion:1.05), "
            "indo-caribbean mixed woman, indian trinidadian blend, exotic features, "
            "long black wavy hair, dark brown eyes, full lips, soft jaw"
        ),
        "neg": "(pale skin:1.25), (blonde hair:1.2), (blue eyes:1.15), (east asian:1.0)",
    },
    {
        "id": "x04_persian_slavic",
        "char": (
            "1girl, 25, (light olive skin:1.15), (warm fair complexion:1.05), "
            "mixed persian eastern european woman, iranian polish blend, exotic beauty, "
            "long dark brown hair with soft waves, hazel-green eyes, strong brows, full lips"
        ),
        "neg": "(very dark skin:1.2), (blonde hair:1.15), (flat asian features:1.1)",
    },
    {
        "id": "x05_brazilian_japanese",
        "char": (
            "1girl, 23, (light golden tan:1.15), (warm complexion:1.05), "
            "mixed brazilian japanese woman, hafu latina asian, exotic mixed race, "
            "long straight dark hair, dark almond eyes, delicate nose, full lips"
        ),
        "neg": "(pale porcelain:1.15), (very dark skin:1.2), (blonde hair:1.2), (red:1.3)",
    },
    {
        "id": "x06_ethiopian_italian",
        "char": (
            "1girl, 24, (rich brown skin:1.2), (warm deep complexion:1.1), "
            "mixed ethiopian italian woman, east african mediterranean blend, exotic features, "
            "long curly black hair, dark brown eyes, high cheekbones, full lips"
        ),
        "neg": "(pale skin:1.3), (fair skin:1.25), (blonde hair:1.2), (blue eyes:1.15)",
    },
    {
        "id": "x07_filipina_nordic",
        "char": (
            "1girl, 23, (light warm skin:1.1), (soft golden undertone:1.05), "
            "mixed filipina scandinavian woman, asian nordic blend, exotic mixed features, "
            "long light brown hair, hazel eyes, soft asian-european face, slim nose"
        ),
        "neg": "(very dark skin:1.2), (platinum blonde:1.1), (pure east asian:1.0)",
    },
    {
        "id": "x08_moroccan_french",
        "char": (
            "1girl, 25, (light olive skin:1.2), (warm mediterranean complexion:1.1), "
            "mixed moroccan french woman, north african european blend, exotic beauty, "
            "long dark wavy hair, amber brown eyes, arched brows, full lips"
        ),
        "neg": "(pale porcelain:1.15), (very dark skin:1.15), (blonde hair:1.15), (blue eyes:1.1)",
    },
    {
        "id": "x09_dominican_korean",
        "char": (
            "1girl, 24, (light caramel skin:1.15), (warm tan complexion:1.05), "
            "mixed dominican korean woman, caribbean asian blend, exotic mixed race, "
            "long dark hair with soft curls, dark almond eyes, full lips, high cheekbones"
        ),
        "neg": "(pale skin:1.2), (very dark skin:1.15), (blonde hair:1.2), (red:1.25)",
    },
    {
        "id": "x10_mixed_bw_green_eyes",
        "char": (
            "1girl, 24, (light brown skin:1.2), (warm caramel complexion:1.1), "
            "mixed race woman, biracial black white, exotic striking features, "
            "long curly brown hair, striking green hazel eyes, full lips, defined features"
        ),
        "neg": "(very pale skin:1.2), (very dark skin:1.15), (straight blonde hair:1.15)",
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
    for m in MIXES:
        pos = ", ".join([FQ_POS, m["char"], BODY, BREAST, CAM, ACT_CORE])
        neg = ", ".join([FQ_NEG, m["neg"]])
        prefix = f"{OUT_PREFIX_ROOT}/{ck['slug']}/{m['id']}"
        jobs.append(
            {
                "variant_id": m["id"],
                "eth_mix": m["id"],
                "char": m["char"],
                "breast": BREAST,
                "body": BODY,
                "seed": SEED,
                "prefix": prefix,
                "positive": pos,
                "negative": neg,
            }
        )

    print(f"Plan: {len(jobs)} exotic mix jobs (breast={BREAST}, body=petite toned, cam=POV phone)")
    for j in jobs:
        print(f"  {j['variant_id']}")

    manifest = {
        "suite": "pony_breast_exotic_mix_probe",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "breast_locked": BREAST,
        "body_locked": BODY,
        "cam": "pov_phone_from_below",
        "note": "Append only — do not clear Eth3Full / POV body queue.",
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
    q = http_json("GET", f"{COMFY}/queue")
    print(
        f"Queued {len(jobs)}. Queue now: running={len(q.get('queue_running',[]))} "
        f"pending={len(q.get('queue_pending',[]))}. Manifest: {MANIFEST_PATH}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
