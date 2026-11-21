"""
freeones_scraper.py
Scrape FreeOnes /bio pages for full model metadata and insert into CHARACTER_PROFILE.json
via non-destructive _set_nested merge. Also captures PornPics gallery links.

Usage:
    python freeones_scraper.py --dry-run                  # parse + print, no writes
    python freeones_scraper.py --slug dee_williams        # single model
    python freeones_scraper.py --limit 10                 # first 10 models
    python freeones_scraper.py                            # all ~719 FreeOnes models
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sqlite3
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError as e:
    raise SystemExit(f"Missing dependency: {e}. Run: pip install requests beautifulsoup4") from e

import sys

# taxonomy_enricher lives at hub `scripts/` (merge path only — parse_bio_page does not need it)
_HUB_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(_HUB_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_HUB_SCRIPTS))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from taxonomy_enricher import _set_nested  # noqa: E402
except ImportError:  # allow parse-only import from atlas_source_probe
    def _set_nested(obj, path, val):  # type: ignore[misc]
        raise RuntimeError("taxonomy_enricher unavailable; merge disabled")

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
DB_PATH = Path(os.environ.get("MODELS_DB_PATH", r"D:\.000_AI\models.db"))
SCRAPED_ROOT = Path(os.environ.get("SCRAPED_MODELS_DIR", r"E:\scraped_models"))
LOGS_DIR = Path(os.environ.get("MIGRATION_LOGS_DIR", r"D:\.000_AI\logs"))
IMAGE_PRESENCE_JSON = LOGS_DIR / f"image-presence-{date.today().isoformat()}.json"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
]
RATE_DELAY = 2.0
REQUEST_TIMEOUT = 20

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

_UA_IDX = 0


def _next_ua() -> str:
    global _UA_IDX
    ua = USER_AGENTS[_UA_IDX % len(USER_AGENTS)]
    _UA_IDX += 1
    return ua


# ---------------------------------------------------------------------------
# Unit conversion helpers
# ---------------------------------------------------------------------------

def ft_in_to_cm(s: str) -> float | None:
    """Convert '5\'7"' or '5ft 7in' to cm. Returns None if unparseable."""
    m = re.search(r"(\d+)['\s]*ft?\s*(\d+)?[\"'\s]*in?", s, re.IGNORECASE)
    if not m:
        m = re.search(r"(\d+)'(\d+)?", s)
    if not m:
        return None
    feet = int(m.group(1))
    inches = int(m.group(2)) if m.group(2) else 0
    return round((feet * 30.48) + (inches * 2.54), 1)


def lbs_to_kg(s: str) -> float | None:
    """Convert '130 lbs' or '130lb' to kg. Returns None if unparseable."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*lb", s, re.IGNORECASE)
    if not m:
        return None
    return round(float(m.group(1)) * 0.453592, 1)


def parse_cm(s: str) -> float | None:
    """Extract numeric cm value from '170 cm' or '170'. Returns None if unparseable."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*cm", s, re.IGNORECASE)
    if m:
        return float(m.group(1))
    m = re.search(r"^\s*(\d{2,3}(?:\.\d+)?)\s*$", s.strip())
    if m:
        return float(m.group(1))
    return None


def parse_measurements(s: str) -> dict:
    """
    Parse '34B-24-36' or '34-24-36' into {bust_in, waist_in, hip_in, bra_cup}.
    Returns partial dict — omits keys that can't be parsed.
    Converts inches to cm (1 in = 2.54 cm).
    """
    result: dict = {}
    m = re.match(r"(\d+)([A-Za-z]{1,3})?-(\d+)-(\d+)", s.strip())
    if not m:
        return result
    bust_in = int(m.group(1))
    cup = m.group(2)
    waist_in = int(m.group(3))
    hip_in = int(m.group(4))
    result["bust_cm"] = round(bust_in * 2.54, 1)
    result["waist_cm"] = round(waist_in * 2.54, 1)
    result["hip_cm"] = round(hip_in * 2.54, 1)
    if cup:
        result["bra_cup"] = cup.upper()
    return result


# ---------------------------------------------------------------------------
# HTML parsing — FreeOnes bio page
# ---------------------------------------------------------------------------

def _bio_row(soup: BeautifulSoup, label: str) -> str | None:
    """Find a bio table row by label text and return the value cell text."""
    for el in soup.find_all(string=re.compile(label, re.IGNORECASE)):
        parent = el.find_parent(["dt", "th", "td", "li", "span", "div"])
        if parent:
            sib = parent.find_next_sibling()
            if sib:
                return sib.get_text(strip=True) or None
            # Try parent's next sibling
            pp = parent.find_parent(["tr", "li", "dl", "div"])
            if pp:
                sib2 = pp.find_next_sibling()
                if sib2:
                    return sib2.get_text(strip=True) or None
    return None


def parse_bio_page(html: str, source_url: str) -> dict:
    """
    Parse FreeOnes /bio page HTML.
    Returns a flat dict of extracted fields (keys match CHARACTER_PROFILE nested paths).
    """
    soup = BeautifulSoup(html, "html.parser")
    data: dict = {}

    # --- Height ---
    raw_h = _bio_row(soup, r"Height")
    if raw_h:
        cm = parse_cm(raw_h)
        if cm is None and ("'" in raw_h or "ft" in raw_h.lower()):
            cm = ft_in_to_cm(raw_h)
        if cm:
            data["height_cm"] = cm

    # --- Weight ---
    raw_w = _bio_row(soup, r"Weight")
    if raw_w:
        # Prefer explicit kg when both units appear (e.g. "123 lbs (56 kg)")
        kg_val: float | None = None
        m_kg = re.search(r"(\d+(?:\.\d+)?)\s*kg", raw_w, re.I)
        if m_kg:
            kg_val = float(m_kg.group(1))
        elif "lb" in raw_w.lower():
            kg_val = lbs_to_kg(raw_w)
        if kg_val:
            data["weight_kg"] = kg_val

    # --- Measurements ---
    raw_m = _bio_row(soup, r"Measurement")
    if raw_m:
        meas = parse_measurements(raw_m)
        data.update(meas)

    # --- Other physical ---
    for label, key in [
        (r"Eye Colo", "eye_color"),
        (r"Hair Colo", "hair_color"),
        (r"Ethni", "ethnicity"),
        (r"Nationalit", "nationality"),
    ]:
        val = _bio_row(soup, label)
        if val:
            data[key] = val

    # --- Birth date ---
    raw_bd = _bio_row(soup, r"Date of Birth|Born")
    if raw_bd:
        # Try to extract YYYY-MM-DD or YYYY
        m_iso = re.search(r"\d{4}-\d{2}-\d{2}", raw_bd)
        m_year = re.search(r"\b(19|20)\d{2}\b", raw_bd)
        if m_iso:
            data["birth_date"] = m_iso.group(0)
        elif m_year:
            data["birth_date"] = m_year.group(0)

    # --- Career ---
    raw_cs = _bio_row(soup, r"Career Start|Active Since")
    if raw_cs:
        m = re.search(r"\b(19|20)\d{2}\b", raw_cs)
        if m:
            data["career_start"] = int(m.group(0))

    raw_ce = _bio_row(soup, r"Career End|Retired")
    if raw_ce:
        m = re.search(r"\b(19|20)\d{2}\b", raw_ce)
        if m:
            data["career_end"] = int(m.group(0))

    # --- Aliases ---
    raw_aka = _bio_row(soup, r"Also Known As|Aliases")
    if raw_aka:
        aliases = [a.strip() for a in re.split(r"[,;]", raw_aka) if a.strip()]
        if aliases:
            data["aliases"] = aliases

    # --- Social links ---
    # Scope to model's own teaser cards (class contains "js-teaser") to avoid
    # picking up site-level links (e.g. "FreeOnes on Twitter" in the footer).
    def _social_link(pat: str) -> str | None:
        compiled = re.compile(pat, re.IGNORECASE)
        for container in soup.find_all(class_=re.compile(r"js-teaser")):
            a = container.find("a", href=compiled)
            if a:
                return a["href"]
        # Fallback: any matching link, skip site-owned accounts by text
        for a in soup.find_all("a", href=compiled):
            if "freeones" not in a.get_text(strip=True).lower():
                return a["href"]
        return None

    for platform, pattern in [
        ("onlyfans_url", r"onlyfans\.com"),
        ("twitter_url", r"twitter\.com|x\.com"),
        ("instagram_url", r"instagram\.com"),
    ]:
        val = _social_link(pattern)
        if val:
            data[platform] = val

    # --- PornPics gallery link ---
    for tag in soup.find_all("a", href=True):
        if "pornpics.com/galleries/" in tag["href"]:
            path = urlparse(tag["href"]).path
            parts = [p for p in path.split("/") if p]
            if len(parts) >= 2 and parts[0] == "galleries":
                data["gallery_id"] = parts[1]
                break

    # Store provenance URL
    data["freeones_url"] = source_url
    return data


# ---------------------------------------------------------------------------
# Profile merge
# ---------------------------------------------------------------------------

# Maps extracted keys → CHARACTER_PROFILE nested paths
FIELD_MAP: list[tuple[str, list[str]]] = [
    ("height_cm",       ["physical", "height_cm"]),
    ("weight_kg",       ["physical", "weight_kg"]),
    ("bust_cm",         ["physical", "bust_cm"]),
    ("waist_cm",        ["physical", "waist_cm"]),
    ("hip_cm",          ["physical", "hip_cm"]),
    ("bra_cup",         ["physical", "bra_cup"]),
    ("eye_color",       ["physical", "eye_color"]),
    ("hair_color",      ["physical", "hair_color"]),
    ("ethnicity",       ["physical", "ethnicity"]),
    ("nationality",     ["physical", "nationality"]),
    ("birth_date",      ["physical", "birth_date"]),
    ("aliases",         ["bio", "aliases"]),
    ("career_start",    ["career", "career_start"]),
    ("career_end",      ["career", "career_end"]),
    ("freeones_url",    ["provenance", "freeones_url"]),
    ("onlyfans_url",    ["social", "onlyfans_url"]),
    ("twitter_url",     ["social", "twitter_url"]),
    ("instagram_url",   ["social", "instagram_url"]),
]


def merge_into_profile(profile: dict, extracted: dict) -> tuple[dict, list[str]]:
    """Non-destructive merge of extracted fields into profile. Returns (updated, changed_keys)."""
    import copy
    updated = copy.deepcopy(profile)
    changed: list[str] = []
    for key, path in FIELD_MAP:
        val = extracted.get(key)
        if val is None:
            continue
        if _set_nested(updated, path, val):
            changed.append(key)
    return updated, changed


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def load_targets(
    conn: sqlite3.Connection,
    no_image_slugs: set[str],
) -> list[tuple[int, str, str]]:
    """
    Return FreeOnes no-image models excluding those with verified=1 galleries
    (images already confirmed by download pipeline — no rescrape needed).
    """
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT model_id FROM galleries WHERE verified = 1")
    verified_model_ids = {r[0] for r in cur.fetchall()}

    cur.execute("""
        SELECT model_id, model_slug, source_url
        FROM models
        WHERE source_url LIKE '%freeones%'
          AND model_slug IS NOT NULL
    """)
    return [
        (mid, slug, url)
        for mid, slug, url in cur.fetchall()
        if (not no_image_slugs or slug in no_image_slugs) and mid not in verified_model_ids
    ]


def insert_gallery(cur: sqlite3.Cursor, model_id: int, gallery_id: str) -> None:
    cur.execute(
        "INSERT OR IGNORE INTO galleries (gallery_id, model_id, downloaded, success, verified) VALUES (?, ?, 0, 0, 0)",
        (gallery_id, model_id),
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Scrape FreeOnes bio pages for model metadata")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--slug", help="Single model slug")
    parser.add_argument("--limit", type=int, default=0, help="Max models (0 = all)")
    args = parser.parse_args()

    no_image_slugs: set[str] = set()
    if IMAGE_PRESENCE_JSON.exists():
        data = json.loads(IMAGE_PRESENCE_JSON.read_text(encoding="utf-8"))
        no_image_slugs = set(data.get("without_images", []))
        log.info("No-image slugs loaded: %d", len(no_image_slugs))

    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()

    # When --slug is explicit, bypass the no_image_slugs filter so any FreeOnes model can be forced
    effective_no_image = set() if args.slug else no_image_slugs
    targets = load_targets(conn, effective_no_image)
    if args.slug:
        targets = [(mid, slug, url) for mid, slug, url in targets if slug == args.slug]
    if args.limit:
        targets = targets[: args.limit]

    log.info("Targets: %d FreeOnes models to scrape", len(targets))

    session = requests.Session()
    results = {
        "enriched": [],
        "no_changes": [],
        "fetch_error": [],
        "no_profile": [],
        "gallery_found": [],
    }

    for i, (model_id, slug, source_url) in enumerate(targets, 1):
        bio_url = source_url.rstrip("/") + "/bio"
        session.headers["User-Agent"] = _next_ua()

        try:
            resp = session.get(bio_url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            html = resp.text
        except requests.RequestException as e:
            log.warning("[%d/%d] Fetch failed %s: %s", i, len(targets), slug, e)
            results["fetch_error"].append(slug)
            time.sleep(RATE_DELAY)
            continue

        extracted = parse_bio_page(html, source_url)
        gallery_id = extracted.pop("gallery_id", None)

        cp_path = SCRAPED_ROOT / slug / "CHARACTER_PROFILE.json"
        if not cp_path.exists():
            log.debug("[%d/%d] No profile: %s", i, len(targets), slug)
            results["no_profile"].append(slug)
        else:
            profile = json.loads(cp_path.read_text(encoding="utf-8"))
            updated, changed = merge_into_profile(profile, extracted)

            if changed:
                log.info("[%d/%d] %s — fields added: %s", i, len(targets), slug, changed)
                results["enriched"].append({"slug": slug, "fields": changed})
                if not args.dry_run:
                    cp_path.write_text(json.dumps(updated, indent=2, ensure_ascii=False), encoding="utf-8")
            else:
                results["no_changes"].append(slug)

        if gallery_id:
            results["gallery_found"].append({"slug": slug, "gallery_id": gallery_id})
            log.info("[%d/%d] %s → gallery_id=%s", i, len(targets), slug, gallery_id)
            if not args.dry_run:
                insert_gallery(cur, model_id, gallery_id)
                conn.commit()

        time.sleep(RATE_DELAY)

    conn.close()
    label = "[DRY RUN] " if args.dry_run else ""
    log.info(
        "%sEnriched: %d | No changes: %d | No profile: %d | Errors: %d | Galleries: %d",
        label,
        len(results["enriched"]),
        len(results["no_changes"]),
        len(results["no_profile"]),
        len(results["fetch_error"]),
        len(results["gallery_found"]),
    )

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOGS_DIR / f"freeones-scraper-{date.today().isoformat()}.json"
    log_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("Log written to %s", log_path)


if __name__ == "__main__":
    main()
