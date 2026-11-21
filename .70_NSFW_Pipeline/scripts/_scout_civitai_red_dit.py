#!/usr/bin/env python3
"""Civitai Red/NSFW scout for Krea 2 + Flux.2 Klein (REST nsfw=true)."""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

OUT = Path(__file__).resolve().parent / "nsfw_dit_civitai_red_scout.json"
UA = {"User-Agent": "Mozilla/5.0"}

BASES = (
    "Krea 2",
    "Krea 2 Turbo",
    "Flux.2 Klein 9B",
    "Flux.2 Klein 9B-base",
    "Flux.2 Klein 4B",
)

QUERIES = (
    "",
    "nsfw",
    "nude",
    "slider",
    "identity",
    "uncensored",
    "realistic",
    "breast",
)


def fetch(params: dict) -> dict:
    q = urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(
        "https://civitai.com/api/v1/models?" + q, headers=UA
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
        "creator": ((it.get("creator") or {}).get("username")),
        "sizeKB": files.get("sizeKB"),
        "tags": tags[:12],
        "url": f"https://civitai.com/models/{it.get('id')}",
    }


def main() -> None:
    seen: dict[int, dict] = {}
    searches: dict = {}
    for base in BASES:
        for q in QUERIES:
            label = f"{base}|{q or 'top'}"
            params = {
                "baseModels": base,
                "nsfw": "true",
                "limit": "20",
                "sort": "Most Downloaded",
                "types": "LORA",
            }
            if q:
                params["query"] = q
            try:
                items = fetch(params).get("items") or []
                keep = []
                for it in items:
                    row = summarize(it)
                    # API sometimes ignores baseModels — keep if any version matches.
                    vers = it.get("modelVersions") or []
                    bases = {v.get("baseModel") for v in vers}
                    if base not in bases and row.get("baseModel") != base:
                        continue
                    keep.append(row)
                    if row["id"] not in seen:
                        seen[row["id"]] = row
                searches[label] = keep[:12]
                print(f"{label}: {len(keep)}")
            except Exception as e:
                searches[label] = [{"error": str(e)}]
                print(label, "ERR", e)

    payload = {
        "title": "Civitai Red scout for Krea 2 / Klein DiT",
        "updated_at": date.today().isoformat(),
        "source": "civitai.com/api/v1/models?nsfw=true",
        "count": len(seen),
        "items": sorted(seen.values(), key=lambda r: -(r.get("downloads") or 0)),
        "searches": searches,
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("wrote", OUT, "unique", len(seen))


if __name__ == "__main__":
    main()
