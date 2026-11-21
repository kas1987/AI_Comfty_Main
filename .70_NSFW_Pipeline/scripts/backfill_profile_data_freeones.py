#!/usr/bin/env python3
"""
backfill_profile_data_freeones.py — fill profile_image AND bio for freeones models.

For each performer with a freeones source_url, visits /{slug}/bio sub-page ONCE
and extracts:
  - og:image (performer profile photo, with slug-match sanity check + 8KB floor)
  - "About {Name}" narrative bio text from section.pt-3.font-size-sm.px-0

Writes image file to disk + updates models.db[profile_image, bio].

Usage:
    python backfill_profile_data_freeones.py --limit 20           # pilot (3w/10s)
    python backfill_profile_data_freeones.py --limit 20 --dry-run
    python backfill_profile_data_freeones.py                      # full cohort
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sqlite3
import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.async_api import async_playwright
import httpx

DB_PATH = Path(r"D:\.000_AI\models.db")
SCRAPED_ROOT = Path(os.environ.get("SCRAPED_MODELS_ROOT", r"E:\scraped_models"))
CONCURRENCY = 3
STAGGER_SEC = 10
NAV_TIMEOUT_MS = 30000
MIN_IMAGE_BYTES = 8000
BIO_SELECTOR = "section.pt-3.font-size-sm.px-0"
BIO_MIN_CHARS = 80

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("backfill_profile_data")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"


def slug_matches_url(slug: str, url: str) -> bool:
    """True if URL is trusted to belong to the performer.
    Why: freeones has two image URL patterns:
      - /photo/{uuid}/...  → performer hero gallery (legit, UUID path is safe)
      - /avatar/{uuid}/... → site-wide featured-user avatar (often wrong person)
    Rule: trust /photo/ outright; for everything else require slug fragment in path.
    """
    path = urlparse(url).path.lower()
    if "/photo/" in path:
        return True
    parts = [p for p in slug.lower().split("_") if len(p) >= 3]
    return any(p in path for p in parts)


def bio_url_for(source_url: str) -> str | None:
    """Given any freeones URL, derive the /{slug}/bio sub-page URL."""
    parts = urlparse(source_url).path.strip("/").split("/")
    if not parts or not parts[0]:
        return None
    return f"https://www.freeones.com/{parts[0]}/bio"


def clean_bio(raw: str) -> str | None:
    """Extract the 'About {Name}' narrative paragraph; drop structured tables."""
    idx = raw.find("About ")
    if idx < 0:
        return None
    body = raw[idx:]
    header, _, rest = body.partition("\n")
    if not rest:
        return None
    body = rest
    for marker in ("\nRead more", "\nPersonal information", "EDIT PROFILE", "Help to complete"):
        i = body.find(marker)
        if i > 0:
            body = body[:i]
            break
    body = "\n".join(line.strip() for line in body.split("\n") if line.strip())
    if len(body) < BIO_MIN_CHARS:
        return None
    return body


def get_targets(limit: int | None) -> list[tuple[str, str]]:
    """Return (slug, freeones_url) pairs — EITHER profile_image OR bio missing."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    q = """
        SELECT model_slug, source_url
        FROM models
        WHERE source_url LIKE '%freeones.com%'
          AND model_slug IS NOT NULL AND model_slug != ''
          AND (
              (profile_image IS NULL OR profile_image = '')
              OR (bio IS NULL OR bio = '')
          )
        ORDER BY rating_score DESC NULLS LAST, votes DESC NULLS LAST
    """
    if limit:
        q += f" LIMIT {limit}"
    rows = conn.execute(q).fetchall()
    conn.close()
    targets = []
    for r in rows:
        slug = r["model_slug"]
        url = r["source_url"]
        if not url or "freeones.com" not in url:
            continue
        targets.append((slug, url))
    return targets


async def extract_profile_and_bio(page, source_url: str) -> tuple[str | None, str | None]:
    """Navigate to home (for og:image) and /bio (for narrative), return (image_url, bio_text).
    Why two pages: /bio's og:image is always a site-wide featured-user avatar; the home
    page's og:image is the performer's actual photo. Bio narrative only exists on /bio.
    """
    parts = urlparse(source_url).path.strip("/").split("/")
    if not parts or not parts[0]:
        return None, None
    slug_path = parts[0]
    home_url = f"https://www.freeones.com/{slug_path}"
    bio_url = f"https://www.freeones.com/{slug_path}/bio"

    # --- Image from HOME page ---
    # Primary selector: img.img-fluid[alt] sourced from /photo/ (performer hero, typically 350x350)
    # og:image was dropped by freeones as of 2026-04-23 so we can't rely on it
    img_url: str | None = None
    try:
        resp = await page.goto(home_url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
        await page.wait_for_timeout(1200)
        title = (await page.title()) or ""
        log.info("loaded %s → status=%s title=%r", home_url, resp.status if resp else "?", title[:80])
        if not any(t in title.lower() for t in ("just a moment", "attention required", "access denied", "cloudflare")):
            for sel in ['img.img-fluid[alt]:not([alt=""])', 'meta[property="og:image"]']:
                el = await page.query_selector(sel)
                if el:
                    src = await (el.get_attribute("src") if "img" in sel else el.get_attribute("content"))
                    if src and "/photo/" in src:
                        img_url = src
                        break
    except Exception as e:
        log.warning("nav home failed %s: %s", home_url, e)

    # --- Bio from /bio sub-page ---
    bio_text: str | None = None
    try:
        resp = await page.goto(bio_url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
        await page.wait_for_timeout(1200)
        log.info("loaded %s → status=%s", bio_url, resp.status if resp else "?")
        bio_el = await page.query_selector(BIO_SELECTOR)
        if bio_el:
            raw = (await bio_el.inner_text()) or ""
            bio_text = clean_bio(raw)
    except Exception as e:
        log.warning("nav bio failed %s: %s", bio_url, e)

    return img_url, bio_text


async def download(client: httpx.AsyncClient, url: str, dest: Path) -> bool:
    try:
        resp = await client.get(url, timeout=15.0, follow_redirects=True)
        if resp.status_code != 200 or len(resp.content) < MIN_IMAGE_BYTES:
            log.warning("download skipped %s: status=%s size=%s", url, resp.status_code, len(resp.content))
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(resp.content)
        return True
    except Exception as e:
        log.warning("download error %s: %s", url, e)
        return False


def db_update(slug: str, local_path: str | None, bio_text: str | None) -> None:
    if not local_path and not bio_text:
        return
    sets, vals = [], []
    if local_path:
        sets.append("profile_image = ?")
        vals.append(local_path)
    if bio_text:
        sets.append("bio = ?")
        vals.append(bio_text)
    vals.append(slug)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(f"UPDATE models SET {', '.join(sets)} WHERE model_slug = ?", vals)
    conn.commit()
    conn.close()


async def worker(worker_id: int, queue: asyncio.Queue, browser, client: httpx.AsyncClient, dry_run: bool, stats: dict):
    context = await browser.new_context(user_agent=UA, viewport={"width": 1280, "height": 800})
    page = await context.new_page()
    while True:
        try:
            slug, url = queue.get_nowait()
        except asyncio.QueueEmpty:
            break
        try:
            log.info("[w%d] %s", worker_id, slug)
            img_url, bio_text = await extract_profile_and_bio(page, url)

            # Bio outcome
            if bio_text:
                stats["bio_found"] += 1
                log.info("[w%d] ✓ bio %s: %dch", worker_id, slug, len(bio_text))
            else:
                stats["bio_empty"] += 1

            # Image outcome
            local_path: str | None = None
            if not img_url:
                stats["no_image_url"] += 1
                log.info("[w%d] %s: no image URL", worker_id, slug)
            elif not slug_matches_url(slug, img_url):
                stats["slug_mismatch"] += 1
                log.info("[w%d] %s: rejected (slug not in URL): %s", worker_id, slug, img_url)
            else:
                dest = SCRAPED_ROOT / slug / f"{slug}_profile.jpg"
                if dry_run:
                    stats["would_download"] += 1
                    log.info("[w%d] %s: DRY-RUN would download %s", worker_id, slug, img_url)
                else:
                    ok = await download(client, img_url, dest)
                    if ok:
                        local_path = str(dest)
                        stats["img_success"] += 1
                        log.info("[w%d] ✓ img %s: %s", worker_id, slug, dest)
                    else:
                        stats["download_failed"] += 1

            if not dry_run:
                db_update(slug, local_path, bio_text)

        except Exception as e:
            stats["errors"] += 1
            log.error("[w%d] %s: %s", worker_id, slug, e)
        finally:
            queue.task_done()
            await page.wait_for_timeout(STAGGER_SEC * 1000)
    await context.close()


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="Max models to process")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not DB_PATH.exists():
        sys.exit(f"DB not found: {DB_PATH}")
    if not SCRAPED_ROOT.exists():
        sys.exit(f"Scraped root not found: {SCRAPED_ROOT}")

    targets = get_targets(args.limit)
    if not targets:
        log.warning("No targets found.")
        return

    log.info("Targets: %d  (concurrency=%d  stagger=%ds  dry_run=%s)",
             len(targets), CONCURRENCY, STAGGER_SEC, args.dry_run)

    q: asyncio.Queue = asyncio.Queue()
    for t in targets:
        q.put_nowait(t)

    stats = {
        "img_success": 0,
        "bio_found": 0,
        "bio_empty": 0,
        "no_image_url": 0,
        "slug_mismatch": 0,
        "download_failed": 0,
        "errors": 0,
        "would_download": 0,
    }

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        async with httpx.AsyncClient(headers={"User-Agent": UA}) as client:
            tasks = [
                asyncio.create_task(worker(i + 1, q, browser, client, args.dry_run, stats))
                for i in range(CONCURRENCY)
            ]
            await asyncio.gather(*tasks)
        await browser.close()

    log.info("=" * 60)
    log.info("DONE: %s", stats)
    log.info("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
