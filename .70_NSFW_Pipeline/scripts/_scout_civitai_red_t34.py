#!/usr/bin/env python3
"""Civitai Red/NSFW scout for T3/T4 act LoRAs + ckpts (REST nsfw=true)."""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent / "nsfw_t34_civitai_red_scout.json"
UA = {"User-Agent": "Mozilla/5.0"}


def fetch(params: dict) -> dict:
    q = urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(
        "https://civitai.com/api/v1/models?" + q, headers=UA
    )
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.loads(r.read().decode())


def fetch_model(mid: int) -> dict:
    req = urllib.request.Request(
        f"https://civitai.com/api/v1/models/{mid}", headers=UA
    )
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.loads(r.read().decode())


def summarize(it: dict) -> dict:
    vers = it.get("modelVersions") or []
    v = vers[0] if vers else {}
    stats = it.get("stats") or {}
    tags = []
    for t in it.get("tags") or []:
        tags.append(t.get("name") if isinstance(t, dict) else str(t))
    files = (v.get("files") or [{}])[0]
    return {
        "id": it.get("id"),
        "name": it.get("name"),
        "type": it.get("type"),
        "nsfw": it.get("nsfw"),
        "nsfwLevel": it.get("nsfwLevel"),
        "downloads": stats.get("downloadCount"),
        "baseModel": v.get("baseModel"),
        "versionId": v.get("id"),
        "versionName": v.get("name"),
        "triggers": (v.get("trainedWords") or [])[:10],
        "sizeKB": files.get("sizeKB"),
        "tags": tags[:10],
        "url": f"https://civitai.com/models/{it.get('id')}",
    }


BAD = (
    "mcdonald",
    "dress",
    "bun",
    "cheese",
    "peace sign",
    "bass",
    "lightsaber",
    "spiderverse",
    "pokemon",
    "elsword",
)
KEYS = (
    "penetrat",
    "dap",
    "spit",
    "gang",
    "anal",
    "bukkake",
    "dvp",
    "triple",
    "group sex",
    "double vaginal",
    "double anal",
    "all holes",
)


def relevant(it: dict) -> bool:
    name = (it.get("name") or "").lower()
    tags = " ".join(
        (t.get("name") if isinstance(t, dict) else str(t)).lower()
        for t in (it.get("tags") or [])
    )
    blob = name + " " + tags
    if any(b in blob for b in BAD):
        return False
    return any(k in blob for k in KEYS) or bool(it.get("nsfw"))


SEARCHES = [
    ("pony_multi_pen", {"query": "Multiple Penetration", "types": "LORA", "baseModels": "Pony"}),
    ("pony_dp", {"query": "double penetration", "types": "LORA", "baseModels": "Pony"}),
    ("pony_dap", {"query": "double anal", "types": "LORA", "baseModels": "Pony"}),
    ("pony_spit", {"query": "spitroast", "types": "LORA", "baseModels": "Pony"}),
    ("pony_gang", {"query": "gangbang", "types": "LORA", "baseModels": "Pony"}),
    ("pony_tp", {"query": "triple penetration", "types": "LORA", "baseModels": "Pony"}),
    ("il_dp", {"query": "double penetration", "types": "LORA", "baseModels": "Illustrious"}),
    ("il_dap", {"query": "DAP double anal", "types": "LORA", "baseModels": "Illustrious"}),
    ("il_spit", {"query": "spitroast", "types": "LORA", "baseModels": "Illustrious"}),
    ("sdxl_dp", {"query": "double penetration", "types": "LORA", "baseModels": "SDXL 1.0"}),
    ("sdxl_gang", {"query": "gangbang", "types": "LORA", "baseModels": "SDXL 1.0"}),
    ("pony_ckpt", {"query": "pornmaster", "types": "Checkpoint", "baseModels": "Pony"}),
    ("il_ckpt", {"query": "realism", "types": "Checkpoint", "baseModels": "Illustrious"}),
    ("sdxl_ckpt", {"query": "realistic", "types": "Checkpoint", "baseModels": "SDXL 1.0"}),
]

DETAIL_IDS = [
    938371,
    609055,
    764808,
    1609499,
    89125,
    1442763,
    1336016,
    538203,
    772112,
]


def main() -> None:
    searches: dict = {}
    for label, base in SEARCHES:
        params = {
            **base,
            "nsfw": "true",
            "limit": "20",
            "sort": "Most Downloaded",
        }
        try:
            items = fetch(params).get("items") or []
            if label.endswith("_ckpt"):
                keep = [summarize(it) for it in items[:10]]
            else:
                keep = [summarize(it) for it in items if relevant(it)][:12]
            searches[label] = keep
            print(f"{label}: {len(keep)}")
            for k in keep[:4]:
                print(f"  {k['downloads']:>8}  {k['name'][:55]}  [{k['baseModel']}]")
        except Exception as e:
            searches[label] = [{"error": str(e)}]
            print(label, "ERR", e)

    details = []
    for mid in DETAIL_IDS:
        try:
            it = fetch_model(mid)
            row = summarize(it)
            row["all_versions"] = [
                {
                    "id": v.get("id"),
                    "name": v.get("name"),
                    "baseModel": v.get("baseModel"),
                    "triggers": v.get("trainedWords") or [],
                }
                for v in (it.get("modelVersions") or [])[:6]
            ]
            details.append(row)
            print("detail", mid, row["name"][:50], row["baseModel"])
        except Exception as e:
            details.append({"id": mid, "error": str(e)})

    # Rank shortlist for our top-5 families
    shortlist = {
        "pony": [
            "938371 Multiple Penetration - Pony (direct match to our ceiling acts)",
            "609055 Double / Triple Penetration - Pony",
            "764808 All Holes Filled - Pony (TP-leaning)",
            "1609499 Multiple penetrations (DAP/group tags)",
            "spitroast concepts: 1442763 / 1336016 / 649869",
        ],
        "illustrious": [
            "Prefer DAP_Illustrious_v2 already owned; scout IL DP/spit from searches",
        ],
        "sdxl": [
            "SDXL DP/gangbang LoRAs from sdxl_* searches; Facial_Cumshot already owned",
        ],
        "checkpoints_note": "Do not replace top-5 without PeriodFocus + bare ladder retest; ckpt scout is optional specialist only",
    }

    payload = {
        "title": "Civitai Red scout for T3/T4 acts",
        "updated_at": "2026-10-03",
        "source": "civitai.com/api/v1/models?nsfw=true (MCP search_models strips Red/X)",
        "owned_already": {
            "pony": [
                "Pony/acts/Multiple_Penetration_Pony_v1.safetensors",
                "Pony subtle-* / fluid/*",
            ],
            "sdxl_il": [
                "SDXL/DAP_Illustrious_v2.safetensors",
                "SDXL/Facial_Cumshot_v1.safetensors",
            ],
        },
        "shortlist": shortlist,
        "details": details,
        "searches": searches,
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
