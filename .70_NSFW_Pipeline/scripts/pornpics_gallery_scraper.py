"""
pornpics_gallery_scraper.py
Scrape PornPics pornstar pages to find gallery_ids for FreeOnes models,
then INSERT into the galleries table for the existing download pipeline.

FreeOnes source_url slug (hyphenated) maps 1:1 to PornPics pornstar slug.
e.g. https://www.freeones.com/ariella-ferrera
  →  https://www.pornpics.com/pornstars/ariella-ferrera/

Falls back to PornPics search if the pornstar page returns 404.

Usage:
    python pornpics_gallery_scraper.py --dry-run          # parse + print, no DB writes
    python pornpics_gallery_scraper.py --slug ariella_ferrera  # single model
    python pornpics_gallery_scraper.py --limit 20         # first 20 models
    python pornpics_gallery_scraper.py                     # all no-gallery FreeOnes models
"""
from __future__ import annotations

import argparse
import itertools
import json
import logging
import os
import random
import re
import sqlite3
import time
from datetime import date
from pathlib import Path
from urllib.parse import quote_plus, urlparse

try:
    import cloudscraper
    from bs4 import BeautifulSoup
except ImportError as e:
    raise SystemExit(f"Missing dependency: {e}. Run: pip install cloudscraper beautifulsoup4") from e

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
DB_PATH = Path(os.environ.get("MODELS_DB_PATH", r"D:\.000_AI\models.db"))
LOGS_DIR = Path(os.environ.get("MIGRATION_LOGS_DIR", r"D:\.000_AI\logs"))

PORNPICS_BASE = "https://www.pornpics.com"
RATE_DELAY_MIN = 2.0
RATE_DELAY_MAX = 4.0
REQUEST_TIMEOUT = 20
MAX_GALLERIES_PER_MODEL = 3  # insert up to N gallery_ids per model (most recent)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# HTML parsing
# ---------------------------------------------------------------------------

def extract_gallery_ids(html: str) -> list[str]:
    """
    Parse PornPics HTML and return all unique gallery_ids found.
    Looks for <a href="/galleries/<id>/"> links.
    """
    soup = BeautifulSoup(html, "html.parser")
    seen: set[str] = set()
    result: list[str] = []
    for tag in soup.find_all("a", href=True):
        href: str = tag["href"]
        # Match relative /galleries/... or absolute pornpics.com/galleries/...
        if "/galleries/" in href:
            path = urlparse(href).path
            parts = [p for p in path.split("/") if p]
            if len(parts) >= 2 and parts[0] == "galleries":
                gid = parts[1]
                if gid not in seen:
                    seen.add(gid)
                    result.append(gid)
    return result


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def load_targets(conn: sqlite3.Connection, slug_filter: str | None = None) -> list[tuple[int, str, str]]:
    """
    Return [(model_id, model_slug, source_url)] for FreeOnes models that have
    no gallery row in the galleries table yet.
    """
    cur = conn.cursor()
    cur.execute("""
        SELECT m.model_id, m.model_slug, m.source_url
        FROM models m
        WHERE m.source_url LIKE '%freeones%'
          AND m.model_slug IS NOT NULL
          AND NOT EXISTS (
              SELECT 1 FROM galleries g WHERE g.model_id = m.model_id
          )
        ORDER BY m.model_id
    """)
    rows = cur.fetchall()
    if slug_filter:
        rows = [(mid, slug, url) for mid, slug, url in rows if slug == slug_filter]
    return rows


def insert_gallery(cur: sqlite3.Cursor, model_id: int, gallery_id: str) -> bool:
    """INSERT OR IGNORE. Returns True if row was inserted (not duplicate)."""
    cur.execute(
        "INSERT OR IGNORE INTO galleries (gallery_id, model_id, downloaded, success, verified) VALUES (?, ?, 0, 0, 0)",
        (gallery_id, model_id),
    )
    return cur.rowcount > 0


# ---------------------------------------------------------------------------
# HTTP session
# ---------------------------------------------------------------------------

def build_session() -> cloudscraper.CloudScraper:
    session = cloudscraper.create_scraper(
        browser={"browser": "chrome", "platform": "windows", "mobile": False}
    )
    session.headers.update({"Accept-Language": "en-US,en;q=0.9"})
    return session


def _ua_cycle() -> itertools.cycle:
    return itertools.cycle(USER_AGENTS)


def fetch(session: cloudscraper.CloudScraper, url: str, ua: str) -> str | None:
    """GET url. Returns HTML or None on failure."""
    session.headers["User-Agent"] = ua
    try:
        resp = session.get(url, timeout=REQUEST_TIMEOUT)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        log.warning("Fetch failed %s: %s", url, e)
        return None


def pp_slug_from_source(source_url: str) -> str:
    """Extract hyphenated slug from FreeOnes URL for PornPics lookup.
    'https://www.freeones.com/ariella-ferrera' → 'ariella-ferrera'
    """
    path = urlparse(source_url).path
    return path.strip("/")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Scrape PornPics for gallery IDs")
    parser.add_argument("--dry-run", action="store_true", help="Parse + print, no DB writes")
    parser.add_argument("--slug", help="Process a single model slug only")
    parser.add_argument("--limit", type=int, default=0, help="Max models (0 = all)")
    args = parser.parse_args()

    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()

    targets = load_targets(conn, slug_filter=args.slug)
    if args.limit:
        targets = targets[: args.limit]
    log.info("Targets: %d FreeOnes models without gallery entries", len(targets))

    session = build_session()
    ua_cycle = _ua_cycle()

    results: dict[str, list] = {
        "found": [],
        "not_found": [],
        "fetch_error": [],
        "search_fallback": [],
    }

    for i, (model_id, slug, source_url) in enumerate(targets, 1):
        ua = next(ua_cycle)
        pp_slug = pp_slug_from_source(source_url)
        pornstar_url = f"{PORNPICS_BASE}/pornstars/{pp_slug}/"

        # --- Try pornstar page first ---
        html = fetch(session, pornstar_url, ua)
        gallery_ids: list[str] = []

        if html:
            gallery_ids = extract_gallery_ids(html)[:MAX_GALLERIES_PER_MODEL]

        # --- Fallback: search by display name ---
        if not gallery_ids:
            display_name = pp_slug.replace("-", " ").title()
            search_url = f"{PORNPICS_BASE}/?q={quote_plus(display_name)}"
            log.debug("[%d/%d] %s — pornstar page empty, trying search: %s", i, len(targets), slug, search_url)
            search_html = fetch(session, search_url, ua)
            if search_html:
                gallery_ids = extract_gallery_ids(search_html)[:MAX_GALLERIES_PER_MODEL]
                if gallery_ids:
                    results["search_fallback"].append(slug)

        if gallery_ids:
            log.info("[%d/%d] %s → %d galleries: %s", i, len(targets), slug, len(gallery_ids), gallery_ids)
            results["found"].append({"slug": slug, "gallery_ids": gallery_ids})
            if not args.dry_run:
                for gid in gallery_ids:
                    insert_gallery(cur, model_id, gid)
                conn.commit()
        else:
            log.debug("[%d/%d] %s — no galleries found", i, len(targets), slug)
            results["not_found"].append(slug)

        time.sleep(random.uniform(RATE_DELAY_MIN, RATE_DELAY_MAX))

    conn.close()

    label = "[DRY RUN] " if args.dry_run else ""
    log.info(
        "%sFound: %d | Not found: %d | Errors: %d | Search fallbacks: %d",
        label,
        len(results["found"]),
        len(results["not_found"]),
        len(results["fetch_error"]),
        len(results["search_fallback"]),
    )

    log_path = LOGS_DIR / f"pornpics-gallery-scraper-{date.today().isoformat()}.json"
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("Log written to %s", log_path)


if __name__ == "__main__":
    main()
