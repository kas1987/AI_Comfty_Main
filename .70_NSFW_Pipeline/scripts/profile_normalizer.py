"""
profile_normalizer.py — Character profile completeness scanner.

Scans all character folders under SCRAPED_MODELS_ROOT, assesses each
CHARACTER_PROFILE.json against the UNIFIED_CHARACTER_PROFILE_TEMPLATE
_field_meta definitions, and produces a NORMALIZATION_REPORT.json.

Usage:
  python profile_normalizer.py                          # scan all folders
  python profile_normalizer.py --folder alissa_foxy     # single folder (case-insensitive match)
  python profile_normalizer.py --output /path/report.json
"""

import argparse
import json
import logging
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# Configurable constants
# ---------------------------------------------------------------------------
SCRAPED_MODELS_ROOT = Path("E:/scraped_models")
TEMPLATE_PATH = Path("D:/.000_AI/UNIFIED_CHARACTER_PROFILE_TEMPLATE.json")
LOGS_DIR = Path("D:/.000_AI/logs")
DEFAULT_OUTPUT = SCRAPED_MODELS_ROOT / "NORMALIZATION_REPORT.json"
MAX_WORKERS = 16

# Inject local scripts dir so measurement_correlator can be imported if present
sys.path.insert(0, str(Path(__file__).resolve().parent))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Fields that measurement_correlator.py can infer from raw measurements.
# These are listed in the template as computed=True (aurora domain) OR are
# derivable by the correlator from bust/waist/hip data.
# ---------------------------------------------------------------------------
CORRELATOR_INFERRED_FIELDS = frozenset(
    {
        "bpi",
        "whr",
        "bpi_g",
        "bmi",
        "whtr",
        "curve_index",
        "aurora_tier",
        "body_cluster",
        "height_tier",
        "aurora_confidence_grade",
        # data_completeness_score is also computed, handled separately
    }
)


def load_template(template_path: Path) -> dict:
    """Return (_field_meta dict, template_version string)."""
    with open(template_path, encoding="utf-8") as fh:
        tmpl = json.load(fh)
    field_meta = tmpl.get("_field_meta", {})
    version = tmpl.get("_meta", {}).get("template_version", "unknown")
    return field_meta, version


def build_scoreable_fields(field_meta: dict) -> tuple[list[str], list[str]]:
    """
    Return (scoreable_fields, computed_fields).

    scoreable_fields: fields that count toward completeness
      - not computed=True, AND
      - not data_completeness_score (it is computed by this very script)

    computed_fields: fields excluded from missing-count because they are
      derived (computed=True). The correlator can fill these; they become
      inferred_fields in the report.
    """
    computed = []
    scoreable = []
    for field, meta in field_meta.items():
        if meta.get("computed", False) or field == "data_completeness_score":
            computed.append(field)
        else:
            scoreable.append(field)
    return scoreable, computed


# ---------------------------------------------------------------------------
# Flat-field extraction from CHARACTER_PROFILE.json
# ---------------------------------------------------------------------------

# Mapping from template field names → paths inside CHARACTER_PROFILE.json
# Each entry is a callable(profile_dict) -> value | None
def _get(d: dict, *keys):
    """Drill into a nested dict safely."""
    cur = d
    for k in keys:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


# Build a resolver map: field_name -> extractor(profile) -> value
def _build_extractors() -> dict:
    extractors = {
        # identity
        "slug":                      lambda p: p.get("character_name"),
        "display_name":              lambda p: p.get("character_name"),
        "trigger_word":              lambda p: p.get("trigger_word"),
        "aliases":                   lambda p: p.get("aliases"),
        "confidence":                lambda p: p.get("confidence"),
        "content_level":             lambda p: p.get("content_level"),
        # geo
        "nationality":               lambda p: _get(p, "physical", "nationality"),
        "ethnicity":                 lambda p: _get(p, "physical", "ethnicity"),
        "birthplace":                lambda p: p.get("birthplace"),
        "region":                    lambda p: _get(p, "geo", "region"),
        "continent":                 lambda p: _get(p, "geo", "continent"),
        "subregion":                 lambda p: _get(p, "geo", "subregion"),
        # body
        "hair_color":                lambda p: _get(p, "physical", "hair_color"),
        "eye_color":                 lambda p: _get(p, "physical", "eye_color"),
        "body_type":                 lambda p: _get(p, "physical", "body_type"),
        "boobs_type":                lambda p: _get(p, "physical", "boobs_type") or _get(p, "physical", "boobs"),
        "pubic_hair":                lambda p: _get(p, "physical", "pubic_hair"),
        "sexuality":                 lambda p: _get(p, "physical", "sexuality"),
        "bra_cup":                   lambda p: _get(p, "physical", "bra_cup"),
        "cup_letter":                lambda p: _get(p, "physical", "cup_letter"),
        "cup_size_class":            lambda p: _get(p, "physical", "cup_size_class"),
        "height_cm":                 lambda p: _get(p, "physical", "height_cm"),
        "weight_kg":                 lambda p: _get(p, "physical", "weight_kg"),
        "bust_cm":                   lambda p: _get(p, "physical", "bust") or _get(p, "physical", "bust_cm"),
        "waist_cm":                  lambda p: _get(p, "physical", "waist") or _get(p, "physical", "waist_cm"),
        "hip_cm":                    lambda p: _get(p, "physical", "hips") or _get(p, "physical", "hip_cm"),
        "underbust_cm":              lambda p: _get(p, "physical", "underbust_cm"),
        # aurora_quadrant is NOT computed (computed=false in template)
        "aurora_quadrant":           lambda p: _get(p, "aurora", "aurora_quadrant"),
        # profession
        "profession_primary":        lambda p: _get(p, "profession", "primary") or _get(p, "career", "profession"),
        "profession_tags":           lambda p: _get(p, "profession", "tags"),
        "years_active":              lambda p: _get(p, "personal", "years_active") or _get(p, "profession", "years_active"),
        "years_active_start":        lambda p: _get(p, "personal", "years_active_start") or _get(p, "profession", "years_active_start"),
        "career_debut_age":          lambda p: _get(p, "profession", "career_debut_age"),
        # nsfw / content
        "nsfw_tier":                 lambda p: _get(p, "content", "nsfw_tier"),
        "performance_intensity_level": lambda p: _get(p, "content", "performance_intensity_level"),
        "content_diversity_score":   lambda p: _get(p, "content", "content_diversity_score"),
        "acts":                      lambda p: _get(p, "content", "acts"),
        "specializations":           lambda p: _get(p, "content", "specializations"),
        # prompt
        "identity_tags":             lambda p: p.get("identity_tags"),
        "face_generation_tags":      lambda p: p.get("face_generation_tags"),
        "comfy_prompt_style":        lambda p: _get(p, "prompt", "comfy_prompt_style"),
        # visual taxonomy
        "visual_anchors":            lambda p: p.get("visual_anchors"),
        "ethnicity_folder":          lambda p: _get(p, "visual_taxonomy", "ethnicity_folder"),
        # face
        "face_shape":                lambda p: _get(p, "face", "face_shape"),
        "face_jaw":                  lambda p: _get(p, "face", "jaw"),
        "face_cheekbones":           lambda p: _get(p, "face", "cheekbones"),
        "face_nose":                 lambda p: _get(p, "face", "nose"),
        "face_lips":                 lambda p: _get(p, "face", "lips"),
        "face_brows":                lambda p: _get(p, "face", "brows"),
        "face_eye_shape":            lambda p: _get(p, "face", "eyes", "shape"),
        "face_eye_spacing":          lambda p: _get(p, "face", "eyes", "spacing"),
        "face_shape_confidence":     lambda p: _get(p, "face", "face_shape_confidence"),
        # personality — sourced from _personality_profile.json; resolved separately
        "archetype_primary":         lambda p: _get(p, "personality", "archetype_primary"),
        "archetype_confidence":      lambda p: _get(p, "personality", "archetype_confidence"),
        "intimacy_tier":             lambda p: _get(p, "personality", "intimacy_tier"),
        "warmth_level":              lambda p: _get(p, "personality", "warmth_level"),
        "directness_level":          lambda p: _get(p, "personality", "directness_level"),
        "playfulness_index":         lambda p: _get(p, "personality", "playfulness_index"),
        "arc_key":                   lambda p: _get(p, "personality", "arc_key"),
        "voice_preset":              lambda p: _get(p, "personality", "voice_preset"),
        "emotional_archetype":       lambda p: _get(p, "personality", "emotional_archetype"),
        # provenance
        "source":                    lambda p: p.get("source"),
        "source_image_count":        lambda p: p.get("source_image_count"),
        "scraped_at":                lambda p: p.get("scraped_at") or p.get("generated_at"),
        "bwh_missing":               lambda p: _get(p, "provenance", "bwh_missing"),
        "aurora_needs_review":       lambda p: _get(p, "provenance", "aurora_needs_review"),
    }
    return extractors


EXTRACTORS = _build_extractors()


def _is_populated(value) -> bool:
    """Return True when the value is considered 'filled'."""
    if value is None:
        return False
    if isinstance(value, (list, dict)):
        return len(value) > 0
    if isinstance(value, str):
        return value.strip() != ""
    # numbers (int/float) including 0 are considered filled
    return True


def classify_slug(slug: str) -> str:
    if re.search(r"[A-Z]", slug):
        return "capitalized"
    if "-" in slug:
        return "hyphenated"
    return "ok"


def merge_personality(profile: dict, personality_path: Path) -> dict:
    """Merge relevant personality fields into the flat profile dict."""
    if not personality_path.exists():
        return profile
    try:
        with open(personality_path, encoding="utf-8") as fh:
            pp = json.load(fh)
    except (json.JSONDecodeError, OSError):
        return profile

    # personality_profile schemas vary; try common locations
    arch = pp.get("personalityArchetype") or pp.get("personality_archetype") or {}
    intimacy = pp.get("intimacyTier") or pp.get("intimacy") or {}
    traits = pp.get("traits") or pp.get("trait_scores") or {}

    personality_block = profile.setdefault("personality", {})
    if arch.get("primary"):
        personality_block["archetype_primary"] = arch["primary"]
    if arch.get("confidence") is not None:
        personality_block["archetype_confidence"] = arch["confidence"]
    if intimacy.get("intimacy_tier") is not None:
        personality_block["intimacy_tier"] = intimacy["intimacy_tier"]
    for key in ("warmth_level", "directness_level", "playfulness_index",
                "arc_key", "voice_preset", "emotional_archetype"):
        val = traits.get(key) or pp.get(key)
        if val is not None:
            personality_block[key] = val

    return profile


def assess_folder(
    folder: Path,
    scoreable_fields: list[str],
    template_version: str,
    images_set: frozenset[str] | None = None,
) -> dict | None:
    """
    Assess a single character folder.
    Returns a result dict or None if CHARACTER_PROFILE.json is missing.
    """
    slug = folder.name
    profile_path = folder / "CHARACTER_PROFILE.json"
    if not profile_path.exists():
        log.warning("Missing CHARACTER_PROFILE.json: %s", folder)
        return None

    try:
        with open(profile_path, encoding="utf-8") as fh:
            profile = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        log.warning("Cannot read %s: %s", profile_path, exc)
        return None

    # Merge personality profile if present
    personality_path = folder / f"{slug}_personality_profile.json"
    has_personality = personality_path.exists()
    if has_personality:
        profile = merge_personality(profile, personality_path)

    has_face_taxonomy = (folder / "FACE_TAXONOMY.json").exists()

    # Determine which aurora/correlator fields are inferrable given available data
    has_bust = _is_populated(EXTRACTORS["bust_cm"](profile))
    has_waist = _is_populated(EXTRACTORS["waist_cm"](profile))
    has_hip = _is_populated(EXTRACTORS["hip_cm"](profile))
    has_height = _is_populated(EXTRACTORS["height_cm"](profile))
    has_weight = _is_populated(EXTRACTORS["weight_kg"](profile))
    has_bra = _is_populated(EXTRACTORS["bra_cup"](profile))

    bwh_complete = has_bust and has_waist and has_hip
    can_infer_aurora = bwh_complete or has_bra or has_height

    # Fields that measurement_correlator can produce for this folder
    inferred_fields: list[str] = []
    if bwh_complete:
        inferred_fields.extend(["bpi", "whr", "bpi_g", "curve_index"])
    if bwh_complete and has_height:
        inferred_fields.extend(["whtr", "body_cluster"])
    if has_height and has_weight:
        inferred_fields.append("bmi")
    if has_height:
        inferred_fields.append("height_tier")
    if can_infer_aurora:
        inferred_fields.extend(["aurora_tier", "aurora_confidence_grade"])

    inferred_set = set(inferred_fields)

    missing_fields: list[str] = []
    filled_count = 0

    for field in scoreable_fields:
        extractor = EXTRACTORS.get(field)
        if extractor is None:
            # Field in template but no extractor defined — treat as missing
            if field not in inferred_set:
                missing_fields.append(field)
            continue

        value = extractor(profile)
        if _is_populated(value):
            filled_count += 1
        elif field in inferred_set:
            # Will be filled by correlator — count as filled, note as inferred
            filled_count += 1
        else:
            missing_fields.append(field)

    total_scoreable = len(scoreable_fields)
    score = round((filled_count / total_scoreable) * 100, 1) if total_scoreable > 0 else 0.0

    slug_status = classify_slug(slug)

    # Check image-presence JSON first; fall back to disk scan for pornpics/ and galleries/
    if images_set is not None and slug in images_set:
        has_images: bool | None = True
    else:
        _IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}
        has_images = False
        for subdir_name in ("pornpics", "galleries", "external_galleries/pornpics_com"):
            subdir = folder / subdir_name
            if subdir.is_dir():
                try:
                    if any(e.is_file() and e.suffix.lower() in _IMG_EXT for e in subdir.iterdir()):
                        has_images = True
                        break
                except OSError:
                    pass
        if not has_images:
            try:
                if any(e.is_file() and e.suffix.lower() in _IMG_EXT for e in folder.iterdir()):
                    has_images = True
            except OSError:
                pass
        # If still False and no JSON was loaded, report as unknown
        if not has_images and images_set is None:
            has_images = None

    return {
        "slug": slug,
        "completeness_score": score,
        "missing_fields": sorted(missing_fields),
        "inferred_fields": sorted(inferred_set),
        "has_personality_profile": has_personality,
        "has_face_taxonomy": has_face_taxonomy,
        "has_images": has_images,
        "slug_status": slug_status,
    }


def scan_all(
    root: Path,
    scoreable_fields: list[str],
    template_version: str,
    folder_filter: str | None = None,
    images_set: frozenset[str] | None = None,
) -> list[dict]:
    """Scan folders with ThreadPoolExecutor; return list of result dicts."""
    if folder_filter:
        # Case-insensitive folder name match
        candidates = [
            f for f in root.iterdir()
            if f.is_dir() and f.name.lower() == folder_filter.lower()
        ]
    else:
        candidates = [f for f in root.iterdir() if f.is_dir()]

    results: list[dict] = []
    total = len(candidates)
    completed = 0

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {
            pool.submit(assess_folder, folder, scoreable_fields, template_version, images_set): folder
            for folder in candidates
        }
        for future in as_completed(futures):
            completed += 1
            if completed % 500 == 0 or completed == total:
                log.info("Progress: %d / %d folders scanned", completed, total)
            result = future.result()
            if result is not None:
                results.append(result)

    # Sort by slug for deterministic output
    results.sort(key=lambda r: r["slug"].lower())
    return results


def build_summary(results: list[dict], total_folders: int) -> dict:
    if not results:
        return {
            "avg_completeness": 0.0,
            "fully_complete": 0,
            "missing_aurora": 0,
            "missing_personality_profile": 0,
            "non_standard_slug": 0,
        }

    scores = [r["completeness_score"] for r in results]
    avg = round(sum(scores) / len(scores), 1)
    fully_complete = sum(1 for s in scores if s >= 100.0)
    missing_aurora = sum(
        1 for r in results
        if "aurora_tier" in r["missing_fields"]
    )
    missing_personality = sum(
        1 for r in results if not r["has_personality_profile"]
    )
    non_standard = sum(
        1 for r in results if r["slug_status"] != "ok"
    )
    no_images = sum(
        1 for r in results if r.get("has_images") is False
    )
    return {
        "avg_completeness": avg,
        "fully_complete": fully_complete,
        "missing_aurora": missing_aurora,
        "missing_personality_profile": missing_personality,
        "non_standard_slug": non_standard,
        "no_images": no_images,
    }


def write_report(output_path: Path, report: dict) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
    log.info("Report written to: %s", output_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Profile completeness scanner")
    parser.add_argument("--folder", help="Scan a single folder (slug name)", default=None)
    parser.add_argument("--output", help="Output path for report JSON", default=None)
    parser.add_argument("--template", help="Path to UNIFIED_CHARACTER_PROFILE_TEMPLATE.json", default=None)
    args = parser.parse_args()

    output_path = Path(args.output) if args.output else DEFAULT_OUTPUT
    template_path = Path(args.template) if args.template else TEMPLATE_PATH

    log.info("Loading template from: %s", template_path)
    field_meta, template_version = load_template(template_path)
    scoreable_fields, computed_fields = build_scoreable_fields(field_meta)
    log.info(
        "Template v%s: %d total fields, %d scoreable, %d computed (excluded from score)",
        template_version,
        len(field_meta),
        len(scoreable_fields),
        len(computed_fields),
    )

    # Load image-presence set (most recent image-presence-*.json in logs dir or scraped root)
    images_set: frozenset[str] | None = None
    presence_files = sorted(
        list(LOGS_DIR.glob("image-presence-*.json")) + list(SCRAPED_MODELS_ROOT.glob("image-presence-*.json")),
        key=lambda p: p.name, reverse=True,
    )
    if presence_files:
        try:
            presence = json.loads(presence_files[0].read_text(encoding="utf-8"))
            with_images = set(presence.get("with_images", []))
            images_set = frozenset(with_images)
            log.info("Image-presence loaded from %s: %d slugs with images", presence_files[0].name, len(images_set))
        except Exception as e:
            log.warning("Could not load image-presence file: %s", e)

    log.info("Scanning root: %s", SCRAPED_MODELS_ROOT)
    results = scan_all(
        root=SCRAPED_MODELS_ROOT,
        scoreable_fields=scoreable_fields,
        template_version=template_version,
        folder_filter=args.folder,
        images_set=images_set,
    )

    # Count actual directories for total_folders (not just assessed)
    if args.folder:
        total_folders = len(results)
    else:
        total_folders = sum(1 for f in SCRAPED_MODELS_ROOT.iterdir() if f.is_dir())

    summary = build_summary(results, total_folders)

    # Trend tracking + archive prior report.
    # Skip when scanning a single folder (partial result would produce misleading deltas).
    if not args.folder and output_path.exists():
        try:
            prior = json.loads(output_path.read_text(encoding="utf-8"))
            prior_summary = prior.get("summary", {})

            # Archive prior report before overwriting
            history_dir = output_path.parent / "NORMALIZATION_REPORT_HISTORY"
            history_dir.mkdir(exist_ok=True)
            prior_ts = prior.get("generated_at", datetime.now(timezone.utc).isoformat())
            # Filesystem-safe filename: YYYYMMDD-HHMMSS.json
            try:
                dt = datetime.fromisoformat(prior_ts.replace("Z", "+00:00"))
                archive_name = dt.strftime("%Y%m%d-%H%M%S") + ".json"
            except (ValueError, AttributeError):
                archive_name = "prior-" + str(int(output_path.stat().st_mtime)) + ".json"
            archive_path = history_dir / archive_name
            if not archive_path.exists():
                archive_path.write_text(output_path.read_text(encoding="utf-8"), encoding="utf-8")
                log.info("Archived prior report to %s", archive_path.name)

            # Compute delta + pct change
            delta: dict[str, dict[str, float | int | None]] = {}
            for key, cur_val in summary.items():
                prev_val = prior_summary.get(key)
                if isinstance(cur_val, (int, float)) and isinstance(prev_val, (int, float)):
                    abs_diff = round(cur_val - prev_val, 2) if isinstance(cur_val, float) else cur_val - prev_val
                    pct_diff: float | None
                    if prev_val == 0:
                        pct_diff = None  # Can't compute % change from zero
                    else:
                        pct_diff = round(100.0 * (cur_val - prev_val) / abs(prev_val), 1)
                    delta[key] = {"abs": abs_diff, "pct": pct_diff, "prev": prev_val}
            summary["_trend"] = {
                "vs_prior_generated_at": prior.get("generated_at"),
                "archived_to": f"NORMALIZATION_REPORT_HISTORY/{archive_name}",
                "delta": delta,
            }
        except Exception as e:
            log.warning("Could not read prior report for trend: %s", e)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "template_version": template_version,
        "scraped_models_root": str(SCRAPED_MODELS_ROOT),
        "total_folders": total_folders,
        "summary": summary,
        "folders": results,
    }

    write_report(output_path, report)

    log.info(
        "Done. %d folders assessed. Avg completeness: %.1f%%",
        len(results),
        summary["avg_completeness"],
    )


if __name__ == "__main__":
    main()
    sys.exit(0)
