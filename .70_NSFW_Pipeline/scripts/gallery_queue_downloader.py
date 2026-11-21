"""
gallery_queue_downloader.py
Download PornPics images for all rows in the galleries table with downloaded=0.

Uses gallery_id (from galleries table) to construct the PornPics gallery URL:
  https://www.pornpics.com/galleries/{gallery_id}/

Downloads images to:
  E:\\scraped_models\\{model_slug}\\pornpics\\

Marks downloaded=1, success=1 on success; downloaded=1, success=0 on failure.

Usage:
    python gallery_queue_downloader.py                   # all pending
    python gallery_queue_downloader.py --dry-run         # print, no writes
    python gallery_queue_downloader.py --slug chloe_vevrier  # single model
    python gallery_queue_downloader.py --limit 20        # first N galleries
    python gallery_queue_downloader.py --source freeones # only freeones-sourced
"""
from __future__ import annotations

import argparse
import logging
import os
import random
import sqlite3
import time
from pathlib import Path

try:
    import cloudscraper
    import requests
    from bs4 import BeautifulSoup
except ImportError as e:
    raise SystemExit(f"Missing dep: {e}. Run: pip install cloudscraper beautifulsoup4 requests") from e

DB_PATH = Path(os.environ.get("MODELS_DB_PATH", r"D:\.000_AI\models.db"))
SCRAPED_ROOT = Path(os.environ.get("SCRAPED_MODELS_ROOT", r"E:\scraped_models"))

PP_BASE = "https://www.pornpics.com"
CDN_PREFIX = "https://cdni.pornpics.com"
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
MIN_SIZE_BYTES = 50 * 1024
RATE_DELAY_MIN = 2.0
RATE_DELAY_MAX = 4.0
REQUEST_TIMEOUT = 25

# User-Agent pool for rotation (best-practice scraping)
_UA_POOL = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:129.0) Gecko/20100101 Firefox/129.0",
]

BASE_HEADERS = {
    "Referer": "https://www.pornpics.com/",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
}


def _headers() -> dict:
    return {**BASE_HEADERS, "User-Agent": random.choice(_UA_POOL)}


HEADERS = {**BASE_HEADERS, "User-Agent": _UA_POOL[0]}  # back-compat (unused after refactor)

# Gallery URL exclusion (content policy)
_EXCL_KW = [
    "bbc", "big-black-cock", "black-cock", "blackzilla", "blacked",
    "interracial", "mandingo", "lexington", "lex-steele", "rico-strong",
    "shemale", "tranny", "transsexual", "ts-", "ladyboy", "tgirl",
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


def is_excluded(gallery_id: str) -> bool:
    gid = gallery_id.lower()
    return any(k in gid for k in _EXCL_KW)


def load_queue(
    conn: sqlite3.Connection,
    slug_filter: str | None,
    source_filter: str | None,
    limit: int,
) -> list[tuple[str, int, str]]:
    """Return [(gallery_id, model_id, model_slug)] for pending galleries."""
    cur = conn.cursor()
    cur.execute("""
        SELECT g.gallery_id, g.model_id, m.model_slug
        FROM galleries g
        JOIN models m ON g.model_id = m.model_id
        WHERE g.downloaded = 0
          AND g.gallery_id IS NOT NULL
          AND g.gallery_id != ''
        ORDER BY g.model_id
    """)
    rows = cur.fetchall()

    if slug_filter:
        rows = [(gid, mid, slug) for gid, mid, slug in rows if slug == slug_filter]

    if source_filter:
        cur.execute("SELECT model_id, source_url FROM models")
        source_map = {r[0]: (r[1] or "").lower() for r in cur.fetchall()}
        rows = [
            (gid, mid, slug) for gid, mid, slug in rows
            if source_filter.lower() in source_map.get(mid, "")
        ]

    if limit:
        rows = rows[:limit]

    return rows


def mark_gallery(conn: sqlite3.Connection, gallery_id: str, success: bool) -> None:
    conn.execute(
        "UPDATE galleries SET downloaded=1, success=? WHERE gallery_id=?",
        (1 if success else 0, gallery_id),
    )
    conn.commit()


class TransientFetchError(Exception):
    """Raised when fetch fails due to network / server-block issues. Caller should NOT mark as failed."""


def get_gallery_images(scraper: cloudscraper.CloudScraper, gallery_id: str) -> list[str]:
    """
    Returns image URLs for a gallery.
    - Empty list + no exception → 404 or genuinely empty gallery (caller marks failed).
    - Raises TransientFetchError → network/block issue (caller should skip, leave in queue).
    """
    url = f"{PP_BASE}/galleries/{gallery_id}/"
    backoffs = [3, 10, 30]  # seconds between retries on transient error
    last_err: Exception | None = None
    resp = None

    for attempt, wait_s in enumerate(backoffs + [0]):  # extra None-attempt for final fail
        try:
            resp = scraper.get(url, headers=_headers(), timeout=REQUEST_TIMEOUT)
            if resp.status_code == 404:
                log.warning("  Gallery %s → 404", gallery_id)
                return []
            if resp.status_code == 200:
                break
            # Other HTTP codes: retry if 5xx or 429, else give up
            if resp.status_code in (429, 500, 502, 503, 504):
                last_err = Exception(f"HTTP {resp.status_code}")
                log.warning("  Gallery %s → HTTP %d (attempt %d)", gallery_id, resp.status_code, attempt + 1)
            else:
                log.warning("  Gallery %s → HTTP %d (non-retryable)", gallery_id, resp.status_code)
                return []
        except Exception as exc:
            last_err = exc
            log.warning("  Gallery %s fetch error (attempt %d): %s", gallery_id, attempt + 1, str(exc)[:120])
        if wait_s > 0:
            time.sleep(wait_s + random.uniform(0, 2))
    else:
        # all retries exhausted without a 200 response
        raise TransientFetchError(f"{gallery_id}: {last_err}") from last_err

    if resp is None or resp.status_code != 200:
        raise TransientFetchError(f"{gallery_id}: no successful response")

    soup = BeautifulSoup(resp.text, "html.parser")

    seen: set[str] = set()
    imgs: list[str] = []
    for a in soup.find_all("a", href=True):
        href: str = a["href"]
        if href.startswith(CDN_PREFIX) and any(href.lower().endswith(ext) for ext in IMAGE_EXT):
            if href not in seen:
                seen.add(href)
                imgs.append(href)

    # Also pick up <img> tags pointing to CDN (some layouts omit anchors)
    if not imgs:
        for img in soup.find_all("img"):
            src = img.get("src") or img.get("data-src") or ""
            if src.startswith(CDN_PREFIX) and any(src.lower().endswith(ext) for ext in IMAGE_EXT):
                if src not in seen:
                    seen.add(src)
                    imgs.append(src)

    return imgs


def download_image(url: str, dest: Path) -> int | None:
    """Download url to dest. Returns file size or None on failure."""
    try:
        r = requests.get(url, headers=_headers(), timeout=30)
        r.raise_for_status()
        if len(r.content) < MIN_SIZE_BYTES:
            return None  # thumbnail / placeholder
        dest.write_bytes(r.content)
        return len(r.content)
    except Exception:
        return None


def find_model_dir(slug: str) -> Path | None:
    """Find E:\scraped_models\{folder} for a given model_slug (case-insensitive)."""
    direct = SCRAPED_ROOT / slug
    if direct.exists():
        return direct
    slug_lower = slug.lower()
    for d in SCRAPED_ROOT.iterdir():
        if d.is_dir() and d.name.lower() == slug_lower:
            return d
    return None


def process_gallery(
    scraper: cloudscraper.CloudScraper,
    conn: sqlite3.Connection,
    gallery_id: str,
    model_id: int,
    slug: str,
    dry_run: bool,
    idx: int,
    total: int,
) -> dict:
    label = f"[{idx}/{total}] {slug} / {gallery_id[:40]}"

    if is_excluded(gallery_id):
        log.info("%s — SKIPPED (exclusion policy)", label)
        if not dry_run:
            mark_gallery(conn, gallery_id, success=False)
        return {"status": "excluded"}

    model_dir = find_model_dir(slug)
    if model_dir is None:
        log.warning("%s — model dir not found in %s", label, SCRAPED_ROOT)
        if not dry_run:
            mark_gallery(conn, gallery_id, success=False)
        return {"status": "no_dir"}

    dest_dir = model_dir / "pornpics"
    if not dry_run:
        dest_dir.mkdir(parents=True, exist_ok=True)

    try:
        imgs = get_gallery_images(scraper, gallery_id)
    except TransientFetchError as exc:
        log.warning("%s — TRANSIENT, leaving in queue: %s", label, exc)
        # Do NOT mark as failed — caller can retry next run
        return {"status": "transient"}

    if not imgs:
        log.info("%s — no images found", label)
        if not dry_run:
            mark_gallery(conn, gallery_id, success=False)
        return {"status": "no_images"}

    log.info("%s — %d images found", label, len(imgs))

    if dry_run:
        return {"status": "dry_run", "count": len(imgs)}

    downloaded = 0
    for url in imgs:
        fname = url.rsplit("/", 1)[-1]
        dest = dest_dir / fname
        if dest.exists():
            downloaded += 1
            continue
        size = download_image(url, dest)
        if size:
            downloaded += 1
        time.sleep(0.1)

    mark_gallery(conn, gallery_id, success=downloaded > 0)
    log.info("%s — saved %d/%d images", label, downloaded, len(imgs))
    return {"status": "ok", "downloaded": downloaded, "total": len(imgs)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Download PornPics galleries from queue")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--slug", help="Single model slug")
    parser.add_argument("--limit", type=int, default=0, help="Max galleries (0=all)")
    parser.add_argument("--source", help="Filter by source site keyword (e.g. freeones, babepedia)")
    parser.add_argument("--shard", help="Shard spec 'i/n' (worker i of n, 0-indexed). Splits queue by model_id %% n.")
    parser.add_argument("--rate-min", type=float, default=RATE_DELAY_MIN, help="Min delay between galleries (sec)")
    parser.add_argument("--rate-max", type=float, default=RATE_DELAY_MAX, help="Max delay between galleries (sec)")
    parser.add_argument("--worker-id", default="", help="Label prefix for log lines (e.g. W1)")
    args = parser.parse_args()

    shard_i: int | None = None
    shard_n: int | None = None
    if args.shard:
        try:
            i_str, n_str = args.shard.split("/")
            shard_i, shard_n = int(i_str), int(n_str)
            assert 0 <= shard_i < shard_n, "shard i must be in [0, n)"
        except (ValueError, AssertionError) as exc:
            raise SystemExit(f"Invalid --shard '{args.shard}': {exc}. Use 'i/n' (e.g. 0/3).")

    wlabel = f"[{args.worker_id}] " if args.worker_id else ""

    conn = sqlite3.connect(str(DB_PATH))
    # Longer SQLite busy-timeout so parallel workers don't fail on UPDATE contention
    conn.execute("PRAGMA busy_timeout = 30000")
    queue = load_queue(conn, slug_filter=args.slug, source_filter=args.source, limit=args.limit)

    if shard_n is not None:
        queue = [row for row in queue if (row[1] % shard_n) == shard_i]
        log.info("%sShard %d/%d — %d galleries assigned", wlabel, shard_i, shard_n, len(queue))
    else:
        log.info("%sQueue: %d galleries to download (downloaded=0)", wlabel, len(queue))

    if not queue:
        log.info("Nothing to do.")
        conn.close()
        return

    scraper = cloudscraper.create_scraper(
        browser={"browser": "chrome", "platform": "windows", "mobile": False}
    )
    scraper.headers.update({"Accept-Language": "en-US,en;q=0.9"})

    stats: dict[str, int] = {"ok": 0, "excluded": 0, "no_dir": 0, "no_images": 0, "dry_run": 0}

    for i, (gallery_id, model_id, slug) in enumerate(queue, 1):
        result = process_gallery(scraper, conn, gallery_id, model_id, slug, args.dry_run, i, len(queue))
        stats[result["status"]] = stats.get(result["status"], 0) + 1
        if i < len(queue):
            time.sleep(random.uniform(args.rate_min, args.rate_max))

    conn.close()
    prefix = "[DRY RUN] " if args.dry_run else ""
    log.info(
        "%sDone — ok:%d excluded:%d no_dir:%d no_images:%d",
        prefix,
        stats.get("ok", 0),
        stats.get("excluded", 0),
        stats.get("no_dir", 0),
        stats.get("no_images", 0),
    )


if __name__ == "__main__":
    main()
