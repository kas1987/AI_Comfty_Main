"""
freeones_social_repass.py
Re-extract social links for profiles that received a false FreeOnes twitter URL.

The original scraper's `merge_into_profile` is non-destructive, so we must
directly overwrite social.twitter_url rather than going through the normal merge.

Usage:
    python freeones_social_repass.py --dry-run      # show what would change
    python freeones_social_repass.py                 # fix all 232 affected profiles
    python freeones_social_repass.py --limit 10      # fix first 10
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sqlite3
import time
from pathlib import Path

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError as e:
    raise SystemExit(f"Missing dependency: {e}. Run: pip install requests beautifulsoup4") from e

DB_PATH = Path(r"D:\.000_AI\models.db")
SCRAPED_ROOT = Path(r"E:\scraped_models")
BAD_TWITTER = "https://twitter.com/FreeOnes"
RATE_DELAY = 2.0
REQUEST_TIMEOUT = 20

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
]
_UA_IDX = 0

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger(__name__)


def _next_ua() -> str:
    global _UA_IDX
    ua = USER_AGENTS[_UA_IDX % len(USER_AGENTS)]
    _UA_IDX += 1
    return ua


def extract_social_links(html: str) -> dict[str, str | None]:
    """Extract twitter/onlyfans/instagram using the fixed js-teaser-scoped logic."""
    soup = BeautifulSoup(html, "html.parser")

    def _social_link(pat: str) -> str | None:
        compiled = re.compile(pat, re.IGNORECASE)
        for container in soup.find_all(class_=re.compile(r"js-teaser")):
            a = container.find("a", href=compiled)
            if a:
                return a["href"]
        for a in soup.find_all("a", href=compiled):
            if "freeones" not in a.get_text(strip=True).lower():
                return a["href"]
        return None

    return {
        "twitter_url": _social_link(r"twitter\.com|x\.com"),
        "onlyfans_url": _social_link(r"onlyfans\.com"),
        "instagram_url": _social_link(r"instagram\.com"),
    }


def find_affected() -> list[tuple[str, str]]:
    """Return [(slug, source_url)] for profiles with false FreeOnes twitter URL."""
    bad_slugs: list[str] = []
    for prof in SCRAPED_ROOT.rglob("CHARACTER_PROFILE.json"):
        try:
            data = json.loads(prof.read_text(encoding="utf-8"))
            if (data.get("social") or {}).get("twitter_url") == BAD_TWITTER:
                bad_slugs.append(prof.parent.name)
        except Exception:
            pass

    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()
    result: list[tuple[str, str]] = []
    for slug in sorted(bad_slugs):
        cur.execute("SELECT source_url FROM models WHERE model_slug = ?", (slug,))
        row = cur.fetchone()
        if row:
            result.append((slug, row[0]))
        else:
            log.warning("No DB row for slug: %s", slug)
    conn.close()
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Fix false FreeOnes twitter URLs in profiles")
    parser.add_argument("--dry-run", action="store_true", help="Print changes without writing")
    parser.add_argument("--limit", type=int, default=0, help="Max models to process (0 = all)")
    args = parser.parse_args()

    affected = find_affected()
    log.info("Found %d profiles with false twitter URL", len(affected))
    if args.limit:
        affected = affected[: args.limit]

    session = requests.Session()
    cleared = corrected = errors = 0

    for i, (slug, source_url) in enumerate(affected, 1):
        bio_url = source_url.rstrip("/") + "/bio"
        session.headers["User-Agent"] = _next_ua()

        try:
            resp = session.get(bio_url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except requests.RequestException as e:
            log.warning("[%d/%d] %s — fetch failed: %s", i, len(affected), slug, e)
            errors += 1
            time.sleep(RATE_DELAY)
            continue

        links = extract_social_links(resp.text)
        new_tw = links["twitter_url"]

        if args.dry_run:
            action = f"→ {new_tw}" if new_tw else "→ None (cleared)"
            log.info("[%d/%d] %s: twitter %s", i, len(affected), slug, action)
            time.sleep(RATE_DELAY)
            continue

        prof_path = SCRAPED_ROOT / slug / "CHARACTER_PROFILE.json"
        data = json.loads(prof_path.read_text(encoding="utf-8"))
        if "social" not in data:
            data["social"] = {}

        data["social"]["twitter_url"] = new_tw  # None clears it; real URL replaces it
        for key in ("onlyfans_url", "instagram_url"):
            if not data["social"].get(key) and links.get(key):
                data["social"][key] = links[key]

        prof_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

        if new_tw:
            log.info("[%d/%d] %s — twitter corrected: %s", i, len(affected), slug, new_tw)
            corrected += 1
        else:
            log.debug("[%d/%d] %s — twitter cleared (no link found)", i, len(affected), slug)
            cleared += 1

        time.sleep(RATE_DELAY)

    if not args.dry_run:
        log.info("Done — corrected: %d | cleared: %d | errors: %d", corrected, cleared, errors)
    else:
        log.info("[DRY RUN] Would process %d profiles", len(affected))


if __name__ == "__main__":
    main()
