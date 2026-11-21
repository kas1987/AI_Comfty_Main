"""Pool woman-prompt bands into Pony photoreal vs SDXL NL keeper ranks."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import importlib.util

spec = importlib.util.spec_from_file_location("fa", Path(__file__).with_name("fetch_and_analyze.py"))
fa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fa)

ROOT = Path(__file__).resolve().parent

PONY_LANES = ["crp17", "ultra_bsy_v20", "pony_v6"]
SDXL_LANES = ["crxl_v90", "crxl_v100"]


def load_band(lane: str, nsfw: str) -> list[dict]:
    path = ROOT / f"{lane}_{nsfw.lower()}.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def pool(lanes: list[str], bands: list[str]) -> list[dict]:
    rows = []
    for lane in lanes:
        for band in bands:
            rows.extend(fa.woman_filter(load_band(lane, band)))
    return rows


def report(name: str, rows: list[dict]) -> dict:
    prompts = [r["prompt"] for r in rows]
    negs = [r["negative"] for r in rows if r["negative"]]
    dial = Counter(fa.dialect_of(p) for p in prompts)
    out = {
        "name": name,
        "n_woman": len(rows),
        "n_neg": len(negs),
        "dialects": dict(dial),
        "quality": fa.count_tokens(prompts, fa.QUALITY)[:15],
        "camera": fa.count_tokens(prompts, fa.CAMERA)[:15],
        "subject": fa.count_tokens(prompts, fa.SUBJECT)[:15],
        "act": fa.count_tokens(prompts, fa.ACT)[:15],
        "negatives": fa.count_tokens(negs, fa.NEG_COMMON)[:15] if negs else [],
        "neg_chunks": fa.top_neg_chunks(negs, 20),
        "sample_urls": [r["url"] for r in rows[:6]],
    }
    return out


def fmt(rows):
    return [(t, c, round(p, 1)) for t, c, p in rows if c > 0]


def main():
    pools = {
        "pony_sfw": report("Pony photoreal SFW (None)", pool(PONY_LANES, ["None"])),
        "pony_soft": report("Pony photoreal Soft", pool(PONY_LANES, ["Soft"])),
        "pony_x": report("Pony photoreal X", pool(PONY_LANES, ["X"])),
        "sdxl_sfw": report("CRXL SDXL SFW (None)", pool(SDXL_LANES, ["None"])),
        "sdxl_soft": report("CRXL SDXL Soft", pool(SDXL_LANES, ["Soft"])),
        "sdxl_x": report("CRXL SDXL X", pool(SDXL_LANES, ["X"])),
        "pony_all": report("Pony all bands", pool(PONY_LANES, ["None", "Soft", "X"])),
        "sdxl_all": report("CRXL all bands", pool(SDXL_LANES, ["None", "Soft", "X"])),
    }
    # pretty print
    for k, p in pools.items():
        print("####", p["name"], "n=", p["n_woman"], "neg=", p["n_neg"], p["dialects"])
        for part in ("quality", "camera", "subject", "act", "negatives"):
            print(" ", part, fmt(p[part])[:10])
        print("  neg_chunks", p["neg_chunks"][:10])
        print("  samples", p["sample_urls"][:4])
        print()
    Path(__file__).with_name("pooled_keepers.json").write_text(
        json.dumps(pools, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
