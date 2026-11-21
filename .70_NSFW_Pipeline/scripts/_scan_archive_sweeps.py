"""Inventory archive/.01_OUT sweeps and checkpoint metadata from workflows."""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

root = Path(r"D:/.000_AI/.70_NSFW_Pipeline/archive/.01_OUT")

# Current ladder keywords for mapping archive ckpt paths → family/slug
LADDER_HINTS = {
    "pony_ultra": ["ponyRealism_V23ULTRA", "V23ULTRA", "pony_ultra"],
    "pony_v23": ["ponyRealism_V23.safetensors", "ponyRealism_V23", "/V23.", "pony_v23"],
    "biglove": ["bigLove", "biglove"],
    "realism_bsy_il": ["realismByStableYogi", "Illustrious", "realism_bsy_il", "BSY_IL", "ilxl"],
    "ultra_bsy": ["ultraRealisticByStableYogi", "ultra_bsy", "Ultra_BSY", "BSY_Ultra"],
    "pmp6": ["PMP6", "Pony_PMP", "pmp6"],
    "mop": ["mopMixture", "MixtureOfPerverts", "mop_"],
}


def extract_ckpts(obj, found: set[str]) -> None:
    if isinstance(obj, dict):
        if obj.get("class_type") == "CheckpointLoaderSimple":
            name = obj.get("inputs", {}).get("ckpt_name")
            if name:
                found.add(str(name))
        cn = obj.get("ckpt_name")
        if isinstance(cn, str):
            found.add(cn)
        for v in obj.values():
            extract_ckpts(v, found)
    elif isinstance(obj, list):
        for x in obj:
            extract_ckpts(x, found)


def map_slug(ckpt: str) -> list[str]:
    hits = []
    low = ckpt.replace("\\", "/")
    for slug, hints in LADDER_HINTS.items():
        for h in hints:
            if h.lower() in low.lower():
                hits.append(slug)
                break
    return hits or ["unknown"]


print("=== TOP DIRS ===")
dirs = []
for p in sorted(root.iterdir()):
    if not p.is_dir():
        continue
    png = len(list(p.rglob("*.png")))
    jn = len(list(p.rglob("*.json")))
    dirs.append(p)
    print(f"{p.name:45} png={png:5} json={jn:4}")

# Prefer sweep-ish dirs + anything with many workflows
interesting = []
for p in dirs:
    n = p.name.lower()
    if any(
        k in n
        for k in (
            "sweep",
            "ethnicity",
            "act",
            "character",
            "lora",
            "period",
            "profile",
            "style",
            "body",
            "bsy",
            "pony",
            "illustrious",
            "sdxl",
            "matrix",
            "combo",
        )
    ):
        interesting.append(p)
    elif len(list(p.rglob("*.workflow.json"))) >= 10:
        interesting.append(p)

interesting = sorted(set(interesting), key=lambda x: x.name)

print("\n=== CKPT FROM WORKFLOWS ===")
global_ckpts = Counter()
dir_slugs = {}

for d in interesting:
    wfs = sorted(d.rglob("*.workflow.json"))
    n_wf = len(wfs)
    sample = wfs[:50] if wfs else sorted(d.rglob("*.json"))[:30]
    found_all: Counter = Counter()
    for wf in sample:
        try:
            data = json.loads(wf.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        found: set[str] = set()
        if isinstance(data, dict) and "prompt" in data:
            extract_ckpts(data["prompt"], found)
        extract_ckpts(data, found)
        for c in found:
            found_all[c] += 1
            global_ckpts[c] += 1

    slugs = Counter()
    for c in found_all:
        for s in map_slug(c):
            slugs[s] += found_all[c]
    dir_slugs[d.name] = (n_wf, found_all, slugs, len(list(d.rglob("*.png"))))

    print(f"\n## {d.name}")
    print(f"   workflows={n_wf}  png={dir_slugs[d.name][3]}  sampled={len(sample)}")
    if found_all:
        for c, n in found_all.most_common(10):
            print(f"   ckpt x{n:3}: {c}")
        print(f"   ladder map: {dict(slugs)}")
    else:
        # filename cues
        names = [p.name for p in list(d.rglob("*.png"))[:8]]
        print(f"   no ckpt in json; sample png: {names}")

print("\n=== GLOBAL CKPT HITS (sampled) ===")
for c, n in global_ckpts.most_common(25):
    print(f"  {n:4}  {c}  -> {map_slug(c)}")

# Ethnicity / character specific
print("\n=== ETHNICITY / CHARACTER COVERAGE ===")
for name in [
    "ethnicity_sweep",
    "ethnicity_sweep_bsy",
    "act_sweep",
    "character_sweep",
    "body_sweep",
]:
    d = root / name
    if not d.is_dir():
        print(f"  missing: {name}")
        continue
    # profiles from filenames
    pngs = list(d.rglob("*.png"))
    profiles = Counter()
    acts = Counter()
    for p in pngs:
        stem = p.stem
        # pattern profile_act_s####
        m = re.match(r"([a-z0-9_]+?)_([a-z0-9_]+)_s\d+", stem, re.I)
        if m:
            profiles[m.group(1)] += 1
            acts[m.group(2)] += 1
        else:
            parts = stem.split("_")
            if len(parts) >= 2:
                profiles[parts[0]] += 1
    print(f"\n{name}: png={len(pngs)}")
    if profiles:
        print("  top filename prefixes/profiles:", profiles.most_common(20))
    if acts:
        print("  acts:", acts.most_common(20))

# REVIEW notes headers
print("\n=== REVIEW / MD NOTES ===")
for md in sorted(root.rglob("*.md")):
    rel = md.relative_to(root)
    head = md.read_text(encoding="utf-8", errors="replace")[:400].replace("\n", " | ")
    print(f"  {rel}")
    print(f"    {head[:220]}...")
