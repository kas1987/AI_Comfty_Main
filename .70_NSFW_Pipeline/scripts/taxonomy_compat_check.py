#!/usr/bin/env python3
"""Meta/Micro taxonomy compatibility gate.

Fails on: registry hash drift, unknown Atlas acts, unresolved micro_tags,
invalid nsfw_tier values. Use --write-registry after intentional edits.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
TAX = PIPELINE / ".01_Taxonomy"
CONTRACTS = TAX / "contracts"
ATLAS = Path(PIPELINE.anchor) / ".101_Persona_Metadata_Atlas"
ATLAS_PROFILE_ROOT = ATLAS / ".01_Active_Atlas_Profiles"
REGISTRY_PATH = CONTRACTS / "SCHEMA_REGISTRY.json"

MICRO_CORE = [
    TAX / "taxonomy_canonical.json",
    TAX / "taxonomy_master.json",
    TAX / "taxonomy_dictionary.json",
    TAX / "nsfw_normalization_schema_v2.json",
    TAX / "tag_relationship_guide.json",
]
BRIDGE_FILES = [
    CONTRACTS / "act_crosswalk.json",
    CONTRACTS / "image_act_crosswalk_v2.json",
    CONTRACTS / "physical_crosswalk.json",
    CONTRACTS / "tier_level_crosswalk.json",
]
ATLAS_IMAGE_ACT_TAXONOMY = ATLAS / "metadata" / "image-act-taxonomy-v2.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def micro_primary_tags(master: dict) -> set[str]:
    tags: set[str] = set()
    for body in (master.get("categories") or {}).values():
        if not isinstance(body, dict):
            continue
        for t in body.get("tags") or []:
            if isinstance(t, dict) and t.get("tag"):
                tags.add(t["tag"])
            elif isinstance(t, str):
                tags.add(t)
    return tags


def dictionary_tags(dictionary: dict) -> set[str]:
    tags = dictionary.get("tags") or {}
    if isinstance(tags, dict):
        return set(tags.keys())
    if isinstance(tags, list):
        out = set()
        for t in tags:
            if isinstance(t, dict) and t.get("tag"):
                out.add(t["tag"])
            elif isinstance(t, str):
                out.add(t)
        return out
    return set()


def iter_atlas_profiles():
    profile_root = ATLAS_PROFILE_ROOT if ATLAS_PROFILE_ROOT.is_dir() else ATLAS
    if not profile_root.is_dir():
        return
    skip = {".git", ".agents", ".claude", ".vscode", ".pytest_cache", ".playwright-mcp", "__pycache__", "04_OBSERVABILITY"}
    for d in profile_root.iterdir():
        if not d.is_dir() or d.name.startswith((".", "_")) or d.name in skip:
            continue
        f = d / "metadata" / "profile" / "CHARACTER_PROFILE.json"
        if not f.is_file():
            f = d / "CHARACTER_PROFILE.json"
        if not f.exists():
            continue
        try:
            yield d.name, load_json(f)
        except Exception as e:
            yield d.name, {"__error__": str(e)}


def build_registry() -> dict:
    artifacts = []
    artifacts.append(
        {
            "id": "atlas_root",
            "path": str(ATLAS),
            "role": "meta",
            "owner": "Persona_Metadata_Atlas",
            "version": "1.0.0",
            "content_sha256": None,
            "notes": "Directory SoT for personas; hashed per-file profiles not pinned",
        }
    )
    image_taxonomy_version = "unknown"
    try:
        image_taxonomy = load_json(ATLAS_IMAGE_ACT_TAXONOMY)
        image_taxonomy_version = str(image_taxonomy.get("schema_version", "unknown"))
    except Exception:
        pass
    artifacts.append(
        {
            "id": "atlas_image_act_taxonomy",
            "path": str(ATLAS_IMAGE_ACT_TAXONOMY),
            "role": "meta",
            "owner": "Persona_Metadata_Atlas/metadata",
            "version": image_taxonomy_version,
            "content_sha256": sha256_file(ATLAS_IMAGE_ACT_TAXONOMY) if ATLAS_IMAGE_ACT_TAXONOMY.exists() else None,
        }
    )
    for path in MICRO_CORE:
        ver = None
        try:
            data = load_json(path)
            if isinstance(data, dict):
                ver = data.get("taxonomy_version") or data.get("version") or (data.get("metadata") or {}).get("version")
        except Exception:
            ver = None
        artifacts.append(
            {
                "id": path.stem,
                "path": str(path),
                "role": "micro",
                "owner": ".70_NSFW_Pipeline/.01_Taxonomy",
                "version": str(ver) if ver is not None else "unknown",
                "content_sha256": sha256_file(path) if path.exists() else None,
            }
        )
    for path in BRIDGE_FILES:
        ver = None
        try:
            data = load_json(path)
            if isinstance(data, dict):
                ver = data.get("schema_version")
        except Exception:
            ver = None
        artifacts.append(
            {
                "id": path.stem,
                "path": str(path),
                "role": "bridge",
                "owner": ".70_NSFW_Pipeline/.01_Taxonomy/contracts",
                "version": str(ver) if ver is not None else "unknown",
                "content_sha256": sha256_file(path) if path.exists() else None,
            }
        )
    return {
        "schema_version": "1.0.0",
        "aligned_at": date.today().isoformat(),
        "description": "Pinned Meta / Micro / Bridge artifacts. Bump hashes via taxonomy_compat_check.py --write-registry after intentional edits.",
        "ownership": {
            "meta": "D:\\.101_Persona_Metadata_Atlas — personas, physical, face, career acts",
            "micro": "D:\\.000_AI\\.70_NSFW_Pipeline\\.01_Taxonomy — generation tags, tiers, normalizer",
            "bridge": "D:\\.000_AI\\.70_NSFW_Pipeline\\.01_Taxonomy\\contracts — only shared mapping surface",
        },
        "non_authoritative": [
            str(TAX / "_internal"),
            "D:\\.04_Prism\\.agents\\nsfw\\taxonomy (missing — retired SoT claim)",
        ],
        "artifacts": artifacts,
    }


def check(write_registry: bool = False, sample_limit: int | None = None) -> int:
    errors: list[str] = []
    warnings: list[str] = []

    for p in MICRO_CORE + BRIDGE_FILES:
        if not p.exists():
            errors.append(f"missing_file: {p}")

    if errors:
        for e in errors:
            print(f"ERROR {e}")
        return 1

    master = load_json(TAX / "taxonomy_master.json")
    canon = load_json(TAX / "taxonomy_canonical.json")
    dictionary = load_json(TAX / "taxonomy_dictionary.json")
    act_x = load_json(CONTRACTS / "act_crosswalk.json")
    image_act_x = load_json(CONTRACTS / "image_act_crosswalk_v2.json")
    phys_x = load_json(CONTRACTS / "physical_crosswalk.json")
    tier_x = load_json(CONTRACTS / "tier_level_crosswalk.json")
    if not ATLAS_IMAGE_ACT_TAXONOMY.is_file():
        errors.append(f"image_act_taxonomy_missing: {ATLAS_IMAGE_ACT_TAXONOMY}")
        image_act_taxonomy = {"acts": {}}
    else:
        image_act_taxonomy = load_json(ATLAS_IMAGE_ACT_TAXONOMY)

    primary = micro_primary_tags(master)
    dict_tags = dictionary_tags(dictionary)
    resolvable = primary | dict_tags
    canon_tiers = set((canon.get("tiers") or {}).keys())

    # --- bridge internal consistency ---
    acts_map = act_x.get("acts") or {}
    for act_id, entry in acts_map.items():
        status = entry.get("status") or "mapped"
        tags = entry.get("micro_tags") or []
        if status == "pending":
            if tags:
                warnings.append(f"pending_act_has_tags: {act_id} → {tags}")
            continue
        if not tags:
            errors.append(f"mapped_act_empty_tags: {act_id}")
            continue
        for t in tags:
            if t not in resolvable:
                errors.append(f"unresolved_micro_tag: act={act_id} tag={t!r}")

    # Image-visible acts have their own namespace and cannot reuse the
    # profile/career Act crosswalk as evidence. Check the Atlas definitions and
    # visual Bridge mappings against canonical Micro tags as one contract.
    image_acts = image_act_taxonomy.get("acts") or {}
    visual_maps = image_act_x.get("visual_acts") or {}
    if image_act_taxonomy.get("namespace") != "atlas.visual_act":
        errors.append("image_act_taxonomy_namespace_invalid: expected atlas.visual_act")
    if image_act_x.get("career_act_crosswalk_is_not_visual_evidence") is not True:
        errors.append("image_act_crosswalk_missing_career_evidence_boundary")
    for missing in sorted(set(image_acts) - set(visual_maps)):
        errors.append(f"image_act_crosswalk_missing: {missing}")
    for extra in sorted(set(visual_maps) - set(image_acts)):
        errors.append(f"image_act_taxonomy_missing_definition: {extra}")
    canonical_primary = {
        item.get("tag")
        for category in (master.get("categories") or {}).values()
        if isinstance(category, dict)
        for item in (category.get("tags") or [])
        if isinstance(item, dict) and item.get("canonical") is True
    }
    for visual_id, entry in visual_maps.items():
        status = entry.get("status") or "mapped"
        tags = entry.get("micro_tags") or []
        if status == "pending":
            if tags:
                warnings.append(f"pending_image_act_has_tags: {visual_id} → {tags}")
            continue
        if status != "mapped":
            errors.append(f"invalid_image_act_mapping_status: {visual_id} → {status}")
        if not tags:
            errors.append(f"mapped_image_act_empty_tags: {visual_id}")
        for tag in tags:
            if tag not in canonical_primary:
                errors.append(f"unresolved_image_act_micro_tag: visual_act={visual_id} tag={tag!r}")

    for field, body in (phys_x.get("fields") or {}).items():
        for atlas_val, tags in (body.get("map") or {}).items():
            for t in tags or []:
                if t not in resolvable:
                    errors.append(f"unresolved_physical_tag: field={field} value={atlas_val!r} tag={t!r}")

    for tid in (tier_x.get("tiers") or {}):
        if tid not in canon_tiers:
            errors.append(f"tier_crosswalk_unknown_tier: {tid}")
    for lid, body in (tier_x.get("levels") or {}).items():
        primary_t = body.get("t_tier_primary")
        if primary_t and primary_t not in canon_tiers:
            errors.append(f"level_bad_primary_tier: {lid} → {primary_t}")
        primary_membership = [
            tid for tid, tier_body in (tier_x.get("tiers") or {}).items()
            if lid in (tier_body.get("l_tier_primary") or [])
        ]
        if len(primary_membership) != 1 or primary_membership[0] != primary_t:
            errors.append(f"level_primary_membership_mismatch: {lid} declares={primary_t!r} tiers={primary_membership}")
    for tid, tier_body in (tier_x.get("tiers") or {}).items():
        for lid in (tier_body.get("l_tier_primary") or []):
            if lid not in (tier_x.get("levels") or {}):
                errors.append(f"tier_primary_level_undefined: {tid} → {lid}")

    # --- atlas scan ---
    if not ATLAS.is_dir():
        errors.append(f"atlas_missing: {ATLAS}")
    else:
        seen_acts: Counter[str] = Counter()
        bad_tiers: Counter[str] = Counter()
        profile_errors = 0
        n = 0
        for slug, data in iter_atlas_profiles():
            if sample_limit is not None and n >= sample_limit:
                break
            n += 1
            if "__error__" in data:
                profile_errors += 1
                continue
            tier = data.get("nsfw_tier")
            if tier and tier not in canon_tiers:
                bad_tiers[str(tier)] += 1
            acts = ((data.get("content") or {}).get("acts") or {}).get("acts_list") or []
            for a in acts:
                seen_acts[a] += 1
                if a not in acts_map:
                    errors.append(f"unknown_atlas_act: {a} (e.g. slug={slug})")

        # de-dupe unknown act errors
        unknown = sorted({e.split(": ", 1)[1].split(" ", 1)[0] for e in errors if e.startswith("unknown_atlas_act:")})
        errors = [e for e in errors if not e.startswith("unknown_atlas_act:")]
        for a in unknown:
            errors.append(f"unknown_atlas_act: {a} (count={seen_acts[a]})")

        for tier, count in bad_tiers.items():
            errors.append(f"invalid_nsfw_tier: {tier!r} (count={count})")

        crosswalk_only = sorted(set(acts_map) - set(seen_acts))
        for a in crosswalk_only:
            warnings.append(f"crosswalk_act_unused_in_atlas_scan: {a}")

        print(f"atlas_profiles_scanned: {n} parse_errors={profile_errors}")
        print(f"atlas_unique_acts: {len(seen_acts)} crosswalk_acts: {len(acts_map)}")

    # --- registry hashes ---
    fresh = build_registry()
    if write_registry:
        REGISTRY_PATH.write_text(json.dumps(fresh, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {REGISTRY_PATH}")
        registry = fresh
    elif not REGISTRY_PATH.exists():
        errors.append(f"missing_registry: {REGISTRY_PATH} (run with --write-registry)")
        registry = None
    else:
        registry = load_json(REGISTRY_PATH)
        by_id = {a["id"]: a for a in registry.get("artifacts") or []}
        for art in fresh["artifacts"]:
            if art["content_sha256"] is None:
                continue
            pinned = by_id.get(art["id"])
            if not pinned:
                errors.append(f"registry_missing_artifact: {art['id']}")
                continue
            if pinned.get("content_sha256") != art["content_sha256"]:
                errors.append(
                    f"hash_drift: {art['id']} registry={pinned.get('content_sha256')} disk={art['content_sha256']} "
                    "(edit intentional? re-run --write-registry)"
                )

    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")

    if errors:
        print(f"FAIL errors={len(errors)} warnings={len(warnings)}")
        return 1
    print(f"OK warnings={len(warnings)} registry={REGISTRY_PATH.name}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write-registry", action="store_true", help="Recompute SCHEMA_REGISTRY.json hashes")
    ap.add_argument("--sample", type=int, default=None, help="Scan only N Atlas profiles (smoke)")
    args = ap.parse_args()
    return check(write_registry=args.write_registry, sample_limit=args.sample)


if __name__ == "__main__":
    sys.exit(main())
