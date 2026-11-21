"""
taxonomy_enricher.py
Enrich CHARACTER_PROFILE.json files in E:\\scraped_models with data from models.db.

Fields injected per folder:
  nsfw_tier           — from content_level (L1-L8) crosswalk
  continent           — from model_taxonomy_fact CONTINENT concepts, then derived from
                        physical.nationality via NATIONALITY_TO_CONTINENT lookup
  arc_key             — from models.arc_key
  aurora_tier         — from models.aurora_tier
  aurora_confidence_grade — from models.aurora_confidence_grade
  aurora_needs_review — from models.aurora_needs_review
  aurora_quadrant     — from models.aurora_quadrant
  profession_primary  — from models.profession_primary
  emotional_archetype — from models.emotional_archetype
  acts                — from model_acts.acts_json (parsed list, or null)

Usage:
    python taxonomy_enricher.py --dry-run     # preview changes, no writes
    python taxonomy_enricher.py               # apply changes
    python taxonomy_enricher.py --slug alissa_foxy   # single folder
"""
from __future__ import annotations

import argparse
import json
import logging
import sqlite3
import sys
from datetime import date
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

_HERE = Path(__file__).resolve().parent
DB_PATH = Path("D:/.000_AI/models.db")
SCRAPED_ROOT = Path("E:/scraped_models")
LOG_PATH = Path(f"D:/.000_AI/logs/taxonomy-enrich-{date.today()}.json")

NSFW_TIER_MAP: dict[str, str] = {
    "L1": "T1_NSFW",
    "L2": "T1_NSFW",
    "L3": "T2_Extreme_NSFW",
    "L4": "T2_Extreme_NSFW",
    "L5": "T3_Ultra_Extreme",
    "L6": "T3_Ultra_Extreme",
    "L7": "T4_Extreme_Warning",
    "L8": "T4_Extreme_Warning",
}

CONTINENT_CONCEPT_MAP: dict[str, str] = {
    "CON_GEO_CONTINENT_EUROPE": "Europe",
    "CON_GEO_CONTINENT_NORTH_AMERICA": "North America",
    "CON_GEO_CONTINENT_SOUTH_AMERICA": "South America",
    "CON_GEO_CONTINENT_ASIA": "Asia",
    "CON_GEO_CONTINENT_OCEANIA": "Oceania",
    "CON_GEO_CONTINENT_AFRICA": "Africa",
}

# nationality (lowercased) → continent fallback when taxonomy_fact has no CONTINENT concept
NATIONALITY_TO_CONTINENT: dict[str, str] = {
    # North America
    "united states": "North America", "american": "North America",
    "canada": "North America", "mexico": "North America",
    "cuba": "North America", "puerto rico": "North America",
    "dominican republic": "North America", "jamaica": "North America",
    "haiti": "North America", "panama": "North America",
    "bahamas": "North America", "guatemalan": "North America",
    "trinidad and tobago": "North America", "guam": "Oceania",
    "american samoa": "Oceania",
    # South America
    "brazil": "South America", "brazilian": "South America",
    "colombia": "South America", "colombian": "South America",
    "argentina": "South America", "venezuela": "South America",
    "peru": "South America", "chile": "South America",
    "uruguay": "South America",
    # Europe
    "czech republic": "Europe", "czech": "Europe", "moravian": "Europe",
    "russia": "Europe", "russian": "Europe",
    "united kingdom": "Europe", "english": "Europe", "british": "Europe",
    "ukraine": "Europe", "ukrainian": "Europe",
    "hungary": "Europe", "hungarian": "Europe",
    "switzerland": "Europe", "swiss": "Europe",
    "spain": "Europe", "spanish": "Europe",
    "france": "Europe", "french": "Europe",
    "italy": "Europe", "italian": "Europe",
    "germany": "Europe", "german": "Europe",
    "romania": "Europe", "romanian": "Europe",
    "poland": "Europe", "polish": "Europe",
    "slovakia": "Europe", "slovak": "Europe",
    "netherlands": "Europe", "dutch": "Europe",
    "netherlands antilles": "North America",
    "sweden": "Europe", "swedish": "Europe",
    "latvia": "Europe", "latvian": "Europe",
    "belarus": "Europe", "belarusian": "Europe",
    "portugal": "Europe", "portuguese": "Europe",
    "austria": "Europe", "austrian": "Europe",
    "denmark": "Europe", "danish": "Europe",
    "bulgaria": "Europe", "bulgarian": "Europe",
    "serbia": "Europe", "serbian": "Europe",
    "belgium": "Europe", "belgian": "Europe",
    "norway": "Europe", "norwegian": "Europe",
    "croatia": "Europe", "croatian": "Europe",
    "estonia": "Europe", "estonian": "Europe",
    "lithuania": "Europe", "lithuanian": "Europe",
    "greece": "Europe", "greek": "Europe",
    "iceland": "Europe", "icelandic": "Europe",
    "albania": "Europe", "albanian": "Europe",
    "ireland": "Europe", "irish": "Europe",
    "finland": "Europe", "finnish": "Europe",
    "slovenia": "Europe", "slovenian": "Europe",
    "gibraltar": "Europe",
    "moldova": "Europe", "moldovan": "Europe",
    "kazakhstan": "Asia",
    # Asia
    "japan": "Asia", "japanese": "Asia",
    "south korea": "Asia", "korean": "Asia",
    "china": "Asia", "chinese": "Asia",
    "philippines": "Asia", "filipino": "Asia",
    "indonesia": "Asia", "indonesian": "Asia",
    "iran": "Asia", "iranian": "Asia",
    "turkey": "Asia", "turkish": "Asia",
    "india": "Asia", "indian": "Asia",
    "vietnam": "Asia", "vietnamese": "Asia",
    "thailand": "Asia", "thai": "Asia",
    "jordan": "Asia", "jordanian": "Asia",
    "iraq": "Asia", "iraqi": "Asia",
    "israel": "Asia", "israeli": "Asia",
    "lebanon": "Asia", "lebanese": "Asia",
    "taiwan": "Asia", "taiwanese": "Asia",
    "singapore": "Asia", "singaporean": "Asia",
    "pakistan": "Asia", "pakistani": "Asia",
    "cambodia": "Asia", "cambodian": "Asia",
    "palestine": "Asia", "palestinian": "Asia",
    # Africa
    "morocco": "Africa", "moroccan": "Africa",
    "south africa": "Africa", "south african": "Africa",
    "kenya": "Africa", "kenyan": "Africa",
    "nigeria": "Africa", "nigerian": "Africa",
    "ghana": "Africa", "ghanaian": "Africa",
    "tanzania": "Africa", "tanzanian": "Africa",
    "algeria": "Africa", "algerian": "Africa",
    "senegal": "Africa", "senegalese": "Africa",
    "sierra leone": "Africa",
    "cameroon": "Africa", "cameroonian": "Africa",
    "congo": "Africa",
    "cape verde": "Africa",
    "guinea": "Africa",
    "ethiopia": "Africa",
    # Oceania
    "australia": "Oceania", "australian": "Oceania",
    "fiji": "Oceania", "fijian": "Oceania",
    "new zealand": "Oceania",
}


# ---------------------------------------------------------------------------
# DB query helpers
# ---------------------------------------------------------------------------

def _load_enrichment(conn: sqlite3.Connection) -> dict[str, dict]:
    """
    Returns {model_slug: enrichment_dict} for all models.
    Continent pulled from model_taxonomy_fact; all other fields from models table.
    """
    cur = conn.cursor()

    # --- Base model fields ---
    cur.execute("""
        SELECT model_slug, content_level, arc_key, aurora_tier,
               aurora_confidence_grade, aurora_needs_review, aurora_quadrant,
               profession_primary, emotional_archetype
        FROM models
    """)
    enrichment: dict[str, dict] = {}
    for row in cur.fetchall():
        slug, cl, arc_key, aurora_tier, aurora_cg, aurora_nr, aurora_q, prof, emo = row
        if not slug:
            continue
        nsfw_tier = NSFW_TIER_MAP.get(cl) if cl else None
        enrichment[slug] = {
            "nsfw_tier": nsfw_tier,
            "arc_key": arc_key,
            "aurora_tier": aurora_tier,
            "aurora_confidence_grade": aurora_cg,
            "aurora_needs_review": bool(aurora_nr) if aurora_nr is not None else None,
            "aurora_quadrant": aurora_q,
            "profession_primary": prof,
            "emotional_archetype": emo,
            "continent": None,  # filled below
            "acts": None,       # filled below
        }

    # --- Continent from taxonomy_fact (highest-confidence CONTINENT concept) ---
    cur.execute("""
        SELECT m.model_slug, tf.concept_id, tf.confidence
        FROM model_taxonomy_fact tf
        JOIN models m ON tf.model_id = m.model_id
        WHERE tf.domain_id = 'DOM_GEO'
          AND tf.concept_id LIKE 'CON_GEO_CONTINENT_%'
        ORDER BY tf.confidence DESC
    """)
    seen_slugs: set[str] = set()
    for slug, concept_id, _ in cur.fetchall():
        if slug not in seen_slugs and slug in enrichment:
            continent = CONTINENT_CONCEPT_MAP.get(concept_id)
            if continent:
                enrichment[slug]["continent"] = continent
                seen_slugs.add(slug)

    # --- Acts from model_acts ---
    cur.execute("""
        SELECT m.model_slug, a.acts_json, a.acts_summary, a.total_scenes
        FROM model_acts a
        JOIN models m ON a.model_id = m.model_id
        WHERE a.not_found = 0 OR a.not_found IS NULL
    """)
    for slug, acts_json_raw, acts_summary, total_scenes in cur.fetchall():
        if slug not in enrichment:
            continue
        acts_list: list = []
        acts_counts: dict = {}
        if acts_json_raw:
            try:
                parsed = json.loads(acts_json_raw)
                if isinstance(parsed, dict) and parsed:
                    # acts_json stores {act_name: scene_count} — extract ordered by count
                    acts_counts = parsed
                    acts_list = sorted(parsed.keys(), key=lambda k: parsed[k], reverse=True)
                elif isinstance(parsed, list) and parsed:
                    acts_list = parsed
            except (json.JSONDecodeError, ValueError):
                pass
        if acts_list or acts_summary or acts_counts:
            enrichment[slug]["acts"] = {
                "acts_list": acts_list,
                "acts_counts": acts_counts,
                "acts_summary": acts_summary,
                "total_scenes": total_scenes,
            }

    return enrichment


# ---------------------------------------------------------------------------
# Per-folder enrichment
# ---------------------------------------------------------------------------

def _set_nested(d: dict, keys: list[str], value) -> bool:
    """
    Set d[k1][k2]...[kN] = value, creating dicts as needed.
    Returns True if the key was empty/absent and was set.
    """
    for k in keys[:-1]:
        if not isinstance(d.get(k), dict):
            d[k] = {}
        d = d[k]
    leaf = keys[-1]
    existing = d.get(leaf)
    if existing is None or existing == "" or existing == [] or existing == {}:
        d[leaf] = value
        return True
    return False


def _enrich_profile(profile: dict, data: dict) -> tuple[dict, list[str]]:
    """
    Apply enrichment data to a CHARACTER_PROFILE dict.
    Writes to the nested paths that profile_normalizer.py expects.
    Returns (updated_profile, list_of_changed_keys).
    Only writes when value is non-None and target key is absent or null.
    """
    import copy
    updated = copy.deepcopy(profile)
    changed: list[str] = []

    # Each entry: (enrichment_key, nested_path_in_profile)
    WRITE_PLAN: list[tuple[str, list[str]]] = [
        ("continent",           ["geo", "continent"]),
        ("nsfw_tier",           ["content", "nsfw_tier"]),
        ("acts",                ["content", "acts"]),
        ("profession_primary",  ["profession", "primary"]),
        ("arc_key",             ["personality", "arc_key"]),
        ("emotional_archetype", ["personality", "emotional_archetype"]),
        ("aurora_quadrant",     ["aurora", "aurora_quadrant"]),
        # bwh_missing is computed by measurement_correlator.py, not by this enricher
        ("aurora_needs_review", ["provenance", "aurora_needs_review"]),
        # aurora_tier kept top-level for MetaChromatic consumption
        ("aurora_tier",         ["aurora", "tier"]),
        ("aurora_confidence_grade", ["aurora", "confidence_grade"]),
    ]

    for key, path in WRITE_PLAN:
        val = data.get(key)
        if val is None:
            continue
        if _set_nested(updated, path, val):
            changed.append(key)

    # Fallback: derive continent from physical.nationality when taxonomy_fact had no CONTINENT
    existing_continent = updated.get("geo", {}).get("continent")
    if not existing_continent:
        raw_nat = (profile.get("physical") or {}).get("nationality", "")
        if raw_nat and raw_nat.lower() != "none":
            derived = NATIONALITY_TO_CONTINENT.get(raw_nat.strip().lower())
            if derived and _set_nested(updated, ["geo", "continent"], derived):
                changed.append("continent_from_nationality")

    return updated, changed


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Enrich CHARACTER_PROFILE.json files from models.db")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes, do not write")
    parser.add_argument("--slug", help="Process a single folder slug only")
    args = parser.parse_args()

    if not DB_PATH.exists():
        log.error("DB not found: %s", DB_PATH)
        sys.exit(1)
    if not SCRAPED_ROOT.exists():
        log.error("Scraped root not found: %s", SCRAPED_ROOT)
        sys.exit(1)

    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(DB_PATH))
    log.info("Loading enrichment data from DB...")
    enrichment = _load_enrichment(conn)
    conn.close()
    log.info("Loaded %d model records", len(enrichment))

    # Determine folders to process
    if args.slug:
        folders = [SCRAPED_ROOT / args.slug]
    else:
        folders = sorted(SCRAPED_ROOT.iterdir())

    results = {
        "date": str(date.today()),
        "dry_run": args.dry_run,
        "enriched": [],
        "skipped_no_profile": [],
        "skipped_no_db_match": [],
        "no_changes": [],
        "errors": [],
    }

    processed = 0
    enriched_count = 0

    for folder in folders:
        if not folder.is_dir():
            continue
        slug = folder.name
        # Skip system/tool dirs
        if slug.startswith("_") or slug.startswith("."):
            continue

        cp_path = folder / "CHARACTER_PROFILE.json"
        if not cp_path.exists():
            results["skipped_no_profile"].append(slug)
            continue

        if slug not in enrichment:
            results["skipped_no_db_match"].append(slug)
            continue

        try:
            with open(cp_path, "r", encoding="utf-8") as f:
                profile = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            log.warning("Read error %s: %s", slug, e)
            results["errors"].append({"slug": slug, "error": str(e)})
            continue

        updated, changed = _enrich_profile(profile, enrichment[slug])

        if not changed:
            results["no_changes"].append(slug)
            processed += 1
            continue

        results["enriched"].append({"slug": slug, "fields_added": changed})
        enriched_count += 1
        processed += 1

        if not args.dry_run:
            try:
                with open(cp_path, "w", encoding="utf-8") as f:
                    json.dump(updated, f, indent=2, ensure_ascii=False)
            except OSError as e:
                log.error("Write error %s: %s", slug, e)
                results["errors"].append({"slug": slug, "error": str(e)})

    label = "[DRY RUN] " if args.dry_run else ""
    log.info("%sProcessed %d folders. Enriched: %d | No changes: %d | No profile: %d | No DB match: %d | Errors: %d",
             label, processed, enriched_count,
             len(results["no_changes"]),
             len(results["skipped_no_profile"]),
             len(results["skipped_no_db_match"]),
             len(results["errors"]))

    LOG_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("Log written to %s", LOG_PATH)

    if args.dry_run:
        log.info("Run without --dry-run to apply %d enrichments.", enriched_count)


if __name__ == "__main__":
    main()
