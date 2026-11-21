#!/usr/bin/env python3
"""
Toned body + (full pendulous breasts:1.2) — man's POV / close / mirror.
NO 'phone' token (prior probe put devices in-frame).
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
MANIFEST_PATH = SCRIPT_DIR / "nsfw_pony_breast_mans_pov_probe_manifest.json"
OUT_PREFIX_ROOT = "NSFW/Tests/PonyBreastMansPov"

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

BODY = "toned body, slim waist, flat stomach, light muscle definition"
BREAST = "(full pendulous breasts:1.2)"
SEED = 42042

FQ_POS = "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw"
FQ_NEG = (
    "score_6, score_5, score_4, worst quality, low quality, bad anatomy, extra limbs, "
    "bad hands, anime, cartoon, watermark, logo, text, deformed, mutated, plastic skin, doll-like"
)

# Hard ban devices — prior "phone" prompts put phones in-frame
DEVICE_NEG = (
    "(smartphone:1.5), (cellphone:1.5), (holding phone:1.5), (phone in hand:1.5), "
    "(camera in hand:1.4), (taking a selfie with phone:1.4), (DSLR:1.3), (tripod:1.3), "
    "(huge breasts:1.25), (gigantic breasts:1.2), clothing, lingerie, extra people"
)

ACT = (
    "cowgirl position, woman on top riding, vaginal penetration, "
    "spent finish pose, eyes half-closed or looking at viewer, man underneath, bedroom, exactly two people"
)

# Two identity bases: EE (control) + exotic mix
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

# Camera-only variants — no phone/selfie-device words
CAMS = [
    {
        "id": "m01_mans_pov_below",
        "cam": (
            "man's point of view, first person view from below, viewer lying on back looking up, "
            "woman straddling viewer, looking down at viewer, low angle, intimate framing"
        ),
    },
    {
        "id": "m02_worms_eye",
        "cam": (
            "worm's eye view, extreme low angle looking up at woman on top, "
            "breasts hanging toward camera, face looking down at viewer, first person perspective"
        ),
    },
    {
        "id": "m03_close_hang_fill",
        "cam": (
            "extreme close-up from below, breasts filling foreground, "
            "soft hanging breasts toward lens, face partially in frame looking down, "
            "man's POV, intimate close shot"
        ),
    },
    {
        "id": "m04_chest_level_up",
        "cam": (
            "camera at man's chest looking up, first person cowgirl view, "
            "woman leaning over viewer, eye contact with viewer, tight medium close-up"
        ),
    },
    {
        "id": "m05_mirror_front",
        "cam": (
            "bedroom mirror reflection, full length mirror in front of bed, "
            "woman on top facing the mirror, reflection shows both bodies, "
            "viewer sees scene in mirror, natural bedroom lighting"
        ),
    },
    {
        "id": "m06_mirror_over_shoulder",
        "cam": (
            "shot from behind looking into large bedroom mirror, "
            "over-the-shoulder mirror view, woman riding facing mirror, "
            "her face and hanging breasts visible in reflection, intimate amateur couple photo"
        ),
    },
    {
        "id": "m07_mirror_close_torso",
        "cam": (
            "close reflection in wardrobe mirror, torso and face in mirror, "
            "cowgirl from below mirrored, hanging breasts in reflection, looking into mirror"
        ),
    },
    {
        "id": "m08_between_thighs_up",
        "cam": (
            "camera between man's thighs looking up, first person view, "
            "woman sitting on top filling frame, looking down at viewer, "
            "wide angle distortion, intimate POV"
        ),
    },
    {
        "id": "m09_lean_in_close",
        "cam": (
            "woman leaning very close toward viewer, face and hanging breasts close to camera, "
            "man's POV looking up, shallow intimate distance, looking at viewer"
        ),
    },
    {
        "id": "m10_mans_hands_pov",
        "cam": (
            "first person view, man's hands visible on her hips at frame edge, "
            "looking up at woman riding, her face looking down, low angle man's POV"
        ),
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
    # Default: one eth (latina_asian) × 10 cams = 10; --both for 20
    both = "--both" in sys.argv
    eth_keys = list(CHARS.keys()) if both else ["latina_asian_mix"]
    ck = next(c for c in CHECKPOINTS if c["slug"] == "pony_v23")

    jobs = []
    for eth in eth_keys:
        ch = CHARS[eth]
        for cam in CAMS:
            pos = ", ".join(
                [FQ_POS, ch["pos"], BODY, BREAST, cam["cam"], ACT]
            )
            neg = ", ".join([FQ_NEG, ch["neg"], DEVICE_NEG])
            prefix = f"{OUT_PREFIX_ROOT}/{ck['slug']}/{eth}/{cam['id']}"
            jobs.append(
                {
                    "variant_id": cam["id"],
                    "eth": eth,
                    "breast": BREAST,
                    "body": BODY,
                    "cam": cam["cam"],
                    "seed": SEED,
                    "prefix": prefix,
                    "positive": pos,
                    "negative": neg,
                }
            )

    print(f"Plan: {len(jobs)} jobs | body=toned | breast={BREAST} | no phone token")
    for j in jobs:
        print(f"  {j['eth']:18} {j['variant_id']}")

    manifest = {
        "suite": "pony_breast_mans_pov_probe",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "breast_locked": BREAST,
        "body_locked": BODY,
        "note": "toned shrinks breasts at 1.1 → use 1.2; avoid phone word (devices in frame)",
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
