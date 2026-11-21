"""
babepedia_gallery_scraper.py
Scrape Babepedia profile pages to find PornPics gallery IDs,
then INSERT into the galleries table for the existing download pipeline.

Usage:
    python babepedia_gallery_scraper.py --dry-run          # parse + print, no DB writes
    python babepedia_gallery_scraper.py --slug abigail_mac # single model
    python babepedia_gallery_scraper.py --limit 20         # first 20 models
    python babepedia_gallery_scraper.py                    # all ~1,225 Babepedia models
"""
from __future__ import annotations

import argparse
import itertools
import json
import logging
import os
import random
import sqlite3
import time
from datetime import date
from pathlib import Path
from typing import Iterator
from urllib.parse import urlparse

try:
    import cloudscraper
    from bs4 import BeautifulSoup
except ImportError as e:
    raise SystemExit(f"Missing dependency: {e}. Run: pip install cloudscraper beautifulsoup4") from e

# ---------------------------------------------------------------------------
# Config (override via env vars, no hardcoded drives)
# ---------------------------------------------------------------------------
DB_PATH = Path(os.environ.get("MODELS_DB_PATH", r"D:\.000_AI\models.db"))
LOGS_DIR = Path(os.environ.get("MIGRATION_LOGS_DIR", r"D:\.000_AI\logs"))
IMAGE_PRESENCE_JSON = LOGS_DIR / f"image-presence-{date.today().isoformat()}.json"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
]
RATE_DELAY_MIN = 3.0
RATE_DELAY_MAX = 5.0
REQUEST_TIMEOUT = 15

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# HTML parsing
# ---------------------------------------------------------------------------

def extract_gallery_id(html: str) -> str | None:
    """
    Parse Babepedia HTML and return a PornPics gallery_id, or None if not found.
    Looks for <a href="...pornpics.com/galleries/<id>/..."> links.
    """
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all("a", href=True):
        href: str = tag["href"]
        if "pornpics.com/galleries/" in href:
            path = urlparse(href).path  # e.g. /galleries/abigaile-johnson-8435867/
            parts = [p for p in path.split("/") if p]
            # parts = ["galleries", "<gallery_id>"]
            if len(parts) >= 2 and parts[0] == "galleries":
                return parts[1]
    return None


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def load_targets(conn: sqlite3.Connection, no_image_slugs: set[str]) -> list[tuple[int, str, str]]:
    """
    Return [(model_id, slug, source_url)] for Babepedia no-image models that:
    - are in the no_image_slugs set (not already on disk)
    - do NOT already have a verified=1 gallery (images confirmed by pipeline)
    """
    cur = conn.cursor()
    # Get model_ids that already have verified galleries — skip these
    cur.execute("SELECT DISTINCT model_id FROM galleries WHERE verified = 1")
    verified_model_ids = {r[0] for r in cur.fetchall()}

    cur.execute("""
        SELECT model_id, model_slug, source_url
        FROM models
        WHERE source_url LIKE '%babepedia%'
          AND model_slug IS NOT NULL
    """)
    return [
        (mid, slug, url)
        for mid, slug, url in cur.fetchall()
        if slug in no_image_slugs and mid not in verified_model_ids
    ]


def gallery_id_exists(cur: sqlite3.Cursor, gallery_id: str) -> bool:
    """True if this specific gallery_id is already in the table (PK check)."""
    cur.execute("SELECT 1 FROM galleries WHERE gallery_id = ? LIMIT 1", (gallery_id,))
    return cur.fetchone() is not None


def insert_gallery(cur: sqlite3.Cursor, model_id: int, gallery_id: str) -> None:
    # INSERT OR IGNORE because gallery_id is TEXT PRIMARY KEY — no duplicate rows possible
    cur.execute(
        "INSERT OR IGNORE INTO galleries (gallery_id, model_id, downloaded, success, verified) VALUES (?, ?, 0, 0, 0)",
        (gallery_id, model_id),
    )


# ---------------------------------------------------------------------------
# HTTP session
# ---------------------------------------------------------------------------

def _ua_cycle() -> Iterator[str]:
    return itertools.cycle(USER_AGENTS)


def build_session() -> cloudscraper.CloudScraper:
    """Create a cloudscraper session that handles Cloudflare JS challenges automatically."""
    session = cloudscraper.create_scraper(
        browser={"browser": "chrome", "platform": "windows", "mobile": False}
    )
    session.headers.update({"Accept-Language": "en-US,en;q=0.9"})
    return session


def fetch_page(session: cloudscraper.CloudScraper, url: str, ua: str) -> str | None:
    """GET url with given UA. Returns HTML string or None on failure."""
    session.headers["User-Agent"] = ua
    try:
        resp = session.get(url, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        log.warning("Fetch failed %s: %s", url, e)
        return None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Scrape Babepedia for PornPics gallery IDs")
    parser.add_argument("--dry-run", action="store_true", help="Parse + print, no DB writes")
    parser.add_argument("--slug", help="Process a single slug only")
    parser.add_argument("--limit", type=int, default=0, help="Max models to process (0 = all)")
    args = parser.parse_args()

    # Load no-image slugs
    no_image_slugs: set[str] = set()
    if IMAGE_PRESENCE_JSON.exists():
        data = json.loads(IMAGE_PRESENCE_JSON.read_text(encoding="utf-8"))
        no_image_slugs = set(data.get("without_images", []))
        log.info("No-image slugs loaded: %d", len(no_image_slugs))
    else:
        log.warning("Image-presence file not found: %s — processing all Babepedia models", IMAGE_PRESENCE_JSON)

    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()

    # When --slug is explicit, bypass the no_image_slugs filter so any Babepedia model can be forced
    effective_no_image = set() if args.slug else (no_image_slugs or {"__all__"})
    targets = load_targets(conn, effective_no_image)
    if args.slug:
        targets = [(mid, slug, url) for mid, slug, url in targets if slug == args.slug]
    if args.limit:
        targets = targets[: args.limit]

    log.info("Targets: %d Babepedia models to scrape", len(targets))

    session = build_session()
    ua_cycle = _ua_cycle()

    results = {"found": [], "not_found": [], "fetch_error": [], "skipped_existing": []}
    processed = 0

    for model_id, slug, source_url in targets:
        processed += 1
        # gallery_id dedup handled by INSERT OR IGNORE (PK); model-level skip
        # already applied in load_targets (verified=1 check)

        ua = next(ua_cycle)
        html = fetch_page(session, source_url, ua)
        if html is None:
            results["fetch_error"].append(slug)
            time.sleep(random.uniform(RATE_DELAY_MIN, RATE_DELAY_MAX))
            continue

        gallery_id = extract_gallery_id(html)
        if gallery_id:
            log.info("[%d/%d] %s → gallery_id=%s", processed, len(targets), slug, gallery_id)
            results["found"].append({"slug": slug, "gallery_id": gallery_id})
            if not args.dry_run:
                insert_gallery(cur, model_id, gallery_id)
                conn.commit()
        else:
            log.debug("[%d/%d] %s — no PornPics link found", processed, len(targets), slug)
            results["not_found"].append(slug)

        time.sleep(random.uniform(RATE_DELAY_MIN, RATE_DELAY_MAX))

    conn.close()

    label = "[DRY RUN] " if args.dry_run else ""
    log.info(
        "%sFound: %d | Not found: %d | Errors: %d | Skipped existing: %d",
        label,
        len(results["found"]),
        len(results["not_found"]),
        len(results["fetch_error"]),
        len(results["skipped_existing"]),
    )

    log_path = LOGS_DIR / f"babepedia-gallery-scraper-{date.today().isoformat()}.json"
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("Log written to %s", log_path)


if __name__ == "__main__":
    main()
