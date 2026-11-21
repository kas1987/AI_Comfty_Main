"""
face_taxonomy_enricher.py
Inject FACE_TAXONOMY.json data into CHARACTER_PROFILE.json for any character
whose face section is absent or empty.

Fields written to CHARACTER_PROFILE.json["face"]:
  face_shape, face_shape_confidence, jaw, cheekbones, nose, lips,
  eyes (shape+spacing), brows, facial_thirds, raw_geometry

Also writes CHARACTER_PROFILE.json["face_generation_tags"] from
FACE_TAXONOMY.json["generation_tags"] (flattened to list of strings).

Usage:
    python face_taxonomy_enricher.py --dry-run     # preview, no writes
    python face_taxonomy_enricher.py               # apply changes
    python face_taxonomy_enricher.py --slug manja_dobrilovic
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import date
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger(__name__)

_HERE = Path(__file__).resolve().parent
SCRAPED_ROOT = Path("E:/scraped_models")
LOG_PATH = Path(f"D:/.000_AI/logs/face-enrich-{date.today()}.json")


def _flatten_generation_tags(gen_tags: dict) -> list[str]:
    """Flatten generation_tags dict values (comma-separated strings) into a list."""
    result: list[str] = []
    for val in gen_tags.values():
        if isinstance(val, str):
            result.extend(t.strip() for t in val.split(",") if t.strip())
        elif isinstance(val, list):
            result.extend(val)
    return result


def _needs_injection(profile: dict) -> bool:
    face = profile.get("face")
    if not face:
        return True
    if not isinstance(face, dict):
        return True
    return not face.get("face_shape")


def _inject(profile: dict, taxonomy: dict) -> tuple[dict, list[str]]:
    import copy
    updated = copy.deepcopy(profile)
    changed: list[str] = []

    # Build face dict from taxonomy
    face_data: dict = {}
    for field in ("face_shape", "face_shape_confidence", "jaw", "cheekbones",
                  "nose", "lips", "brows"):
        val = taxonomy.get(field)
        if val is not None:
            face_data[field] = val

    eyes = taxonomy.get("eyes")
    if isinstance(eyes, dict) and eyes:
        face_data["eyes"] = eyes

    for section in ("facial_thirds", "raw_geometry"):
        val = taxonomy.get(section)
        if isinstance(val, dict) and val:
            face_data[section] = val

    if face_data:
        if not isinstance(updated.get("face"), dict):
            updated["face"] = {}
        updated["face"].update(face_data)
        changed.append("face")

    # face_generation_tags — only write if absent or empty
    gen_tags_raw = taxonomy.get("generation_tags", {})
    if isinstance(gen_tags_raw, dict):
        flat_tags = _flatten_generation_tags(gen_tags_raw)
    else:
        flat_tags = list(gen_tags_raw) if gen_tags_raw else []

    existing_tags = updated.get("face_generation_tags")
    if flat_tags and existing_tags is None:
        updated["face_generation_tags"] = flat_tags
        changed.append("face_generation_tags")

    return updated, changed


def main() -> None:
    parser = argparse.ArgumentParser(description="Inject FACE_TAXONOMY.json into CHARACTER_PROFILE.json")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--slug", help="Process a single folder slug")
    args = parser.parse_args()

    if not SCRAPED_ROOT.exists():
        log.error("Scraped root not found: %s", SCRAPED_ROOT)
        sys.exit(1)

    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    folders = [SCRAPED_ROOT / args.slug] if args.slug else sorted(SCRAPED_ROOT.iterdir())

    results = {
        "date": str(date.today()),
        "dry_run": args.dry_run,
        "injected": [],
        "already_populated": 0,
        "no_face_taxonomy": 0,
        "no_profile": 0,
        "errors": [],
    }

    for folder in folders:
        if not folder.is_dir():
            continue
        slug = folder.name
        if slug.startswith("_") or slug.startswith("."):
            continue

        ft_path = folder / "metadata" / "face" / "FACE_TAXONOMY.json"
        cp_path = folder / "metadata" / "profile" / "CHARACTER_PROFILE.json"
        if not ft_path.is_file():
            ft_path = folder / "metadata" / "face" / "legacy" / "FACE_TAXONOMY.json"
        if not ft_path.is_file():
            ft_path = folder / "FACE_TAXONOMY.json"
        if not cp_path.is_file():
            cp_path = folder / "CHARACTER_PROFILE.json"

        if not ft_path.exists():
            results["no_face_taxonomy"] += 1
            continue

        if not cp_path.exists():
            results["no_profile"] += 1
            continue

        try:
            with open(cp_path, encoding="utf-8") as f:
                profile = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            log.warning("CP read error %s: %s", slug, e)
            results["errors"].append({"slug": slug, "error": str(e)})
            continue

        if not _needs_injection(profile):
            results["already_populated"] += 1
            continue

        try:
            with open(ft_path, encoding="utf-8") as f:
                taxonomy = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            log.warning("FT read error %s: %s", slug, e)
            results["errors"].append({"slug": slug, "error": str(e)})
            continue

        updated, changed = _inject(profile, taxonomy)

        if not changed:
            results["already_populated"] += 1
            continue

        results["injected"].append({"slug": slug, "fields": changed})
        log.info("Inject %s → %s", slug, changed)

        if not args.dry_run:
            try:
                with open(cp_path, "w", encoding="utf-8") as f:
                    json.dump(updated, f, indent=2, ensure_ascii=False)
            except OSError as e:
                log.error("Write error %s: %s", slug, e)
                results["errors"].append({"slug": slug, "error": str(e)})

    label = "[DRY RUN] " if args.dry_run else ""
    log.info(
        "%sInjected: %d | Already populated: %d | No FT: %d | No CP: %d | Errors: %d",
        label, len(results["injected"]), results["already_populated"],
        results["no_face_taxonomy"], results["no_profile"], len(results["errors"]),
    )
    LOG_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("Log written to %s", LOG_PATH)


if __name__ == "__main__":
    main()
