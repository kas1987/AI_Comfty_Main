"""
pornpics_model_gallery_scraper.py
Scrape PornPics pornstar pages to find gallery IDs for models whose source is Babepedia
(or any source where the original scraper failed to capture valid gallery_ids).

Strategy (mirrors pp_discover_import.py):
  https://www.pornpics.com/pornstars/{slug-hyphenated}/
  → extract all /galleries/<gallery_id>/ hrefs
  → INSERT OR IGNORE into galleries table (downloaded=0, success=0)

Usage:
    python pornpics_model_gallery_scraper.py                   # all Babepedia models with no success
    python pornpics_model_gallery_scraper.py --dry-run         # parse + print, no DB writes
    python pornpics_model_gallery_scraper.py --slug abigail_mac
    python pornpics_model_gallery_scraper.py --limit 20
    python pornpics_model_gallery_scraper.py --source babepedia  # filter by source keyword
"""
from __future__ import annotations

import argparse
import logging
import os
import random
import re
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlparse

try:
    import cloudscraper
    from bs4 import BeautifulSoup
except ImportError as e:
    raise SystemExit(f"Missing dependency: {e}. Run: pip install cloudscraper beautifulsoup4") from e

# Valid model slug: starts with a letter, alphanumeric + underscore/hyphen only
_VALID_SLUG_RE = re.compile(r"^[a-z][a-z0-9_\-]{1,}$", re.IGNORECASE)

DB_PATH = Path(os.environ.get("MODELS_DB_PATH", r"D:\.000_AI\models.db"))

PP_BASE = "https://www.pornpics.com"
REQUEST_TIMEOUT = 20
RATE_DELAY_MIN = 2.0
RATE_DELAY_MAX = 4.0

# Exclude galleries whose slug contains these keywords (content policy)
_EXCL_KW = [
    "bbc", "big-black-cock", "black-cock", "blackzilla", "blacked",
    "interracial", "mandingo", "lexington", "lex-steele", "rico-strong",
    "black-bull", "nubian",
    "shemale", "tranny", "transsexual", "ts-", "-ts-", "ladyboy",
    "tgirl", "transexual",
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


def to_pp_slug(model_slug: str) -> str:
    """Convert DB underscore slug → hyphenated PornPics slug."""
    return model_slug.lower().replace("_", "-")


def is_excluded(gallery_id: str) -> bool:
    gid = gallery_id.lower()
    return any(k in gid for k in _EXCL_KW)


def load_targets(
    conn: sqlite3.Connection,
    slug_filter: str | None,
    source_filter: str | None,
    limit: int,
) -> list[tuple[int, str]]:
    """
    Return [(model_id, model_slug)] for models that need fresh gallery_ids.
    A model qualifies if it has no gallery row with success=1.
    """
    cur = conn.cursor()
    if source_filter:
        cur.execute(
            """
            SELECT m.model_id, m.model_slug
            FROM models m
            WHERE m.source_url LIKE ?
              AND m.model_slug IS NOT NULL
              AND (m.excluded IS NULL OR m.excluded = 0)
              AND NOT EXISTS (
                SELECT 1 FROM galleries g
                WHERE g.model_id = m.model_id AND g.success = 1
              )
            ORDER BY m.model_slug
            """,
            (f"%{source_filter}%",),
        )
    else:
        cur.execute(
            """
            SELECT m.model_id, m.model_slug
            FROM models m
            WHERE m.model_slug IS NOT NULL
              AND (m.excluded IS NULL OR m.excluded = 0)
              AND NOT EXISTS (
                SELECT 1 FROM galleries g
                WHERE g.model_id = m.model_id AND g.success = 1
              )
            ORDER BY m.model_slug
            """
        )
    rows = cur.fetchall()

    # Exclude system/hidden folder entries (slugs starting with . or containing spaces)
    rows = [(mid, slug) for mid, slug in rows if _VALID_SLUG_RE.match(slug)]

    if slug_filter:
        rows = [(mid, slug) for mid, slug in rows if slug == slug_filter]

    if limit:
        rows = rows[:limit]

    return rows


def fetch_gallery_ids(
    scraper: cloudscraper.CloudScraper,
    model_slug: str,
) -> list[str]:
    """
    Fetch PornPics pornstar page and return a list of gallery_ids (slugs).
    Uses the same URL pattern that pp_discover_import.py uses successfully.
    """
    pp_slug = to_pp_slug(model_slug)
    url = f"{PP_BASE}/pornstars/{pp_slug}/"

    try:
        resp = scraper.get(url, timeout=REQUEST_TIMEOUT)
    except Exception as exc:
        log.warning("  %s — fetch error: %s", model_slug, exc)
        return []

    if resp.status_code == 404:
        log.debug("  %s — 404 (not on PornPics)", model_slug)
        return []
    if resp.status_code != 200:
        log.warning("  %s — HTTP %d", model_slug, resp.status_code)
        return []

    # Verify the response URL still points to a pornstar page (not a redirect to homepage)
    final_url = resp.url if hasattr(resp, "url") else url
    if f"/pornstars/{pp_slug}" not in final_url.lower():
        log.debug("  %s — redirected away from pornstar page (%s)", model_slug, final_url)
        return []

    soup = BeautifulSoup(resp.text, "html.parser")

    seen: set[str] = set()
    gallery_ids: list[str] = []
    for a in soup.find_all("a", href=True):
        href: str = a["href"]
        # Match /galleries/<slug>/ or full URL
        if "/galleries/" in href:
            parsed = urlparse(href)
            parts = [p for p in parsed.path.split("/") if p]
            # parts = ["galleries", "<gallery_id>"] or ["pornstars", slug, "galleries", ...]
            try:
                gal_idx = parts.index("galleries")
                if gal_idx + 1 < len(parts):
                    gallery_id = parts[gal_idx + 1]
                    if gallery_id and gallery_id not in seen:
                        seen.add(gallery_id)
                        gallery_ids.append(gallery_id)
            except ValueError:
                pass

    return gallery_ids


def insert_galleries(
    conn: sqlite3.Connection,
    model_id: int,
    gallery_ids: list[str],
    dry_run: bool,
) -> tuple[int, int]:
    """Insert gallery_ids. Returns (inserted, excluded)."""
    inserted = excluded = 0
    for gid in gallery_ids:
        if is_excluded(gid):
            excluded += 1
            continue
        if not dry_run:
            conn.execute(
                "INSERT OR IGNORE INTO galleries (gallery_id, model_id, downloaded, success, verified)"
                " VALUES (?, ?, 0, 0, 0)",
                (gid, model_id),
            )
        inserted += 1
    if not dry_run:
        conn.commit()
    return inserted, excluded


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Scrape PornPics pornstar pages to populate galleries queue"
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--slug", help="Single model slug")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument(
        "--source",
        default="babepedia",
        help="Filter by source_url keyword (default: babepedia)",
    )
    args = parser.parse_args()

    conn = sqlite3.connect(str(DB_PATH))
    targets = load_targets(conn, slug_filter=args.slug, source_filter=args.source, limit=args.limit)
    log.info("Targets: %d models to scrape", len(targets))

    if not targets:
        log.info("Nothing to do.")
        conn.close()
        return

    scraper = cloudscraper.create_scraper(
        browser={"browser": "chrome", "platform": "windows", "mobile": False}
    )
    scraper.headers.update({"Accept-Language": "en-US,en;q=0.9"})

    stats = {"found": 0, "not_found": 0, "error": 0, "inserted": 0, "excluded": 0}

    for idx, (model_id, slug) in enumerate(targets, 1):
        label = f"[{idx}/{len(targets)}] {slug}"
        gallery_ids = fetch_gallery_ids(scraper, slug)

        if not gallery_ids:
            log.info("%s — no galleries found", label)
            stats["not_found"] += 1
        else:
            inserted, excluded = insert_galleries(conn, model_id, gallery_ids, args.dry_run)
            stats["found"] += 1
            stats["inserted"] += inserted
            stats["excluded"] += excluded
            prefix = "[DRY] " if args.dry_run else ""
            log.info(
                "%s%s — %d galleries found, %d inserted, %d excluded",
                prefix, label, len(gallery_ids), inserted, excluded,
            )

        if idx < len(targets):
            time.sleep(random.uniform(RATE_DELAY_MIN, RATE_DELAY_MAX))

    conn.close()
    prefix = "[DRY RUN] " if args.dry_run else ""
    log.info(
        "%sDone — found:%d not_found:%d errors:%d inserted:%d excluded:%d",
        prefix,
        stats["found"],
        stats["not_found"],
        stats["error"],
        stats["inserted"],
        stats["excluded"],
    )


if __name__ == "__main__":
    main()
