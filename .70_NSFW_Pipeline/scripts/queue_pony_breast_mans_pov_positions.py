#!/usr/bin/env python3
"""
Latina / East Euro / White × man's POV positions.
Breast lock from dial r1: pendulous hanging + breast ptosis + lean where useful.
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
MANIFEST_PATH = SCRIPT_DIR / "nsfw_pony_breast_mans_pov_positions_manifest.json"
OUT_PREFIX_ROOT = "NSFW/Tests/PonyBreastMansPovPos"
FINDINGS_PATH = SCRIPT_DIR / "nsfw_pony_breast_prompt_findings.json"

sys.path.insert(0, str(SCRIPT_DIR))
from ethnicity_sweep import CHARACTERS  # noqa: E402
from queue_pony_eth_breast_sweep import (  # noqa: E402
    CHECKPOINTS,
    build_graph,
    strip_mass_breast_tags,
)

SEED = 42042
# Dial r1 winners: lean + ptosis/hanging (upright alone failed)
BREAST = (
    "(pendulous breasts hanging:1.4), (breast ptosis:1.35), soft hanging breasts"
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

ETH_POOL = [
    "latina_curvy",
    "latina_athletic",
    "east_euro_blonde",
    "east_euro_brunette",
    "nordic_blonde",
    "american_tan",
]

FQ = "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw"
NEG_BASE = (
    "score_6, score_5, score_4, worst quality, low quality, bad anatomy, extra limbs, "
    "bad hands, anime, cartoon, watermark, logo, text, deformed, mutated, plastic skin, "
    "doll-like, clothing, lingerie, extra people, "
    "(smartphone:1.5), (cellphone:1.5), (holding phone:1.5), (phone in hand:1.5), "
    "(camera in hand:1.4), (DSLR:1.3), (tripod:1.3), "
    "(perky breasts:1.4), (firm breasts:1.3), (small breasts:1.35), (implants:1.3)"
)

# Camera always = man's eyes. Pose-specific hang cues where gravity helps.
POSITIONS = [
    {
        "id": "cowgirl_lean",
        "pos": (
            "man's point of view, first person view from below, viewer lying on back looking up, "
            "cowgirl, woman on top, (leaning forward:1.35), (hands on man's chest:1.25), "
            "breasts hanging toward viewer, vaginal penetration, looking down at viewer, "
            "bedroom, exactly two people"
        ),
        "neg": "reverse cowgirl, blowjob, doggy, missionary",
    },
    {
        "id": "missionary",
        "pos": (
            "man's point of view, first person view from above looking down, "
            "missionary position, man on top, woman on her back, legs spread, "
            "(natural breasts falling to sides:1.25), (breast ptosis:1.2), "
            "vaginal penetration, looking at viewer, bedroom, exactly two people"
        ),
        "neg": "cowgirl, doggy, blowjob, woman on top",
    },
    {
        "id": "blowjob",
        "pos": (
            "man's point of view, first person view looking down, "
            "blowjob, woman kneeling, sucking cock, looking up at viewer, "
            "(pendulous breasts hanging down:1.35), (breast ptosis:1.3), "
            "bedroom, exactly two people"
        ),
        "neg": "vaginal penetration, cowgirl, doggy, missionary",
    },
    {
        "id": "doggy",
        "pos": (
            "man's point of view, first person view from behind, "
            "doggy style, woman on all fours, vaginal penetration from behind, "
            "looking back over shoulder at viewer, hanging breasts visible from side, "
            "bedroom, exactly two people"
        ),
        "neg": "cowgirl, missionary, blowjob, facing camera front view",
    },
    {
        "id": "titjob",
        "pos": (
            "man's point of view, first person view from above, "
            "titjob, paizuri, cock between breasts, woman looking up at viewer, "
            "(soft heavy breasts wrapping cock:1.3), kneeling, bedroom, exactly two people"
        ),
        "neg": "vaginal penetration, cowgirl, doggy",
    },
    {
        "id": "reverse_cowgirl",
        "pos": (
            "man's point of view, first person view from below behind, "
            "reverse cowgirl, woman on top facing away, ass toward viewer, "
            "vaginal penetration, looking back over shoulder, "
            "bedroom, exactly two people"
        ),
        "neg": "facing camera front cowgirl, blowjob, missionary",
    },
    {
        "id": "lap_sitting",
        "pos": (
            "man's point of view, first person view, "
            "woman sitting on man's lap facing him, (leaning forward:1.3), "
            "breasts hanging toward viewer, vaginal penetration, looking at viewer, "
            "bedroom edge of bed, exactly two people"
        ),
        "neg": "reverse cowgirl, doggy, blowjob",
    },
    {
        "id": "standing_wall",
        "pos": (
            "man's point of view, first person view close, "
            "standing sex against wall, woman pinned to wall facing viewer, "
            "legs wrapped or one leg up, vaginal penetration, "
            "hanging breasts, looking at viewer, bedroom wall, exactly two people"
        ),
        "neg": "cowgirl on bed, doggy, blowjob, lying down",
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
    for eth in ETH_POOL:
        char = CHARACTERS[eth]
        char_pos = strip_mass_breast_tags(char["char"], STRIP)
        for p in POSITIONS:
            # Breast EARLY (dial lesson)
            positive = ", ".join([FQ, BREAST, char_pos, p["pos"]])
            negative = ", ".join([NEG_BASE, char["neg_char"], p["neg"]])
            prefix = f"{OUT_PREFIX_ROOT}/{ck['slug']}/{eth}/{p['id']}"
            jobs.append(
                {
                    "eth": eth,
                    "position": p["id"],
                    "breast": BREAST,
                    "seed": SEED,
                    "prefix": prefix,
                    "positive": positive,
                    "negative": negative,
                }
            )

    print(
        f"Plan: {len(jobs)} = {len(ETH_POOL)} eth × {len(POSITIONS)} positions"
    )
    print(f"Breast lock: {BREAST}")
    print(f"Eth: {', '.join(ETH_POOL)}")
    print(f"Pos: {', '.join(p['id'] for p in POSITIONS)}")

    manifest = {
        "suite": "pony_breast_mans_pov_positions",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "breast_lock": BREAST,
        "from_dial": "r1_ptosis_hang / r1_heavy_soft / r1_close_hang",
        "ethnicity_pool": ETH_POOL,
        "positions": [p["id"] for p in POSITIONS],
        "jobs": [],
    }

    if dry:
        MANIFEST_PATH.write_text(
            json.dumps(manifest | {"jobs": [{k: j[k] for k in ('eth','position','prefix')} for j in jobs]}, indent=2),
            encoding="utf-8",
        )
        print(f"Dry-run. {MANIFEST_PATH}")
        return 0

    for i, j in enumerate(jobs, 1):
        graph = build_graph(ck, j["positive"], j["negative"], j["prefix"], j["seed"], None)
        client_id = str(uuid.uuid4())
        resp = http_json("POST", f"{COMFY}/prompt", {"prompt": graph, "client_id": client_id})
        pid = resp.get("prompt_id", "?")
        manifest["jobs"].append({**j, "prompt_id": pid, "client_id": client_id})
        print(f"[{i}/{len(jobs)}] {j['eth']:22} {j['position']:16} -> {pid}")

    manifest["queued"] = len(jobs)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Patch findings lock
    if FINDINGS_PATH.exists():
        findings = json.loads(FINDINGS_PATH.read_text(encoding="utf-8"))
        findings["dial_r1_lock"] = {
            "breast": BREAST,
            "pose_key": "leaning forward under man's POV (upright kills hang)",
            "also_works": ["breast ptosis", "pendulous breasts hanging", "heavy soft + hanging"],
            "anti": "perky/firm/small in neg; no phone tokens",
        }
        FINDINGS_PATH.write_text(json.dumps(findings, indent=2), encoding="utf-8")

    print(f"Queued {len(jobs)}. Manifest: {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
