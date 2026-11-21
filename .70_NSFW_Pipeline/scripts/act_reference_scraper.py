"""
Act Reference Scraper — download category reference images from PornPics and
index them into scene_taxonomy.db with pre-defined base tags.

Images go to:  D:/.000_AI_Studio_Lib/media/inbox/pipeline-references/act_references/<category>/
Tagged in DB:  scene_taxonomy.db  frame_tag table (multi-tag, many-to-many)

Rate limit: 10-15s per request, single-threaded (PornPics IP block threshold).

Usage:
  py -3 act_reference_scraper.py --list                     # show categories
  py -3 act_reference_scraper.py --cat cowgirl              # scrape one category
  py -3 act_reference_scraper.py --cat cowgirl --limit 40   # cap images
  py -3 act_reference_scraper.py --all                      # all categories
  py -3 act_reference_scraper.py --index-only               # re-index + re-tag existing files
  py -3 act_reference_scraper.py --stats                    # DB counts by category
"""
from __future__ import annotations

import argparse
import logging
import random
import re
import sqlite3
import time
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB
from reference_media_paths import ACT_REFERENCES

from urllib.parse import urljoin, urlparse

try:
    import cloudscraper
    _HAS_CLOUDSCRAPER = True
except ImportError:
    _HAS_CLOUDSCRAPER = False
    import requests

from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger(__name__)

DB_PATH     = SCENE_TAXONOMY_DB
SRC_ROOT    = ACT_REFERENCES
PP_BASE     = "https://www.pornpics.com"
DELAY_MIN   = 10.0   # PornPics IP block threshold: never go below 10s
DELAY_MAX   = 15.0
TIMEOUT     = 20
IMGS_PER_GALLERY = 3   # download up to N images per gallery before moving on
GALLERY_SKIP     = 4   # skip first N images per gallery (clothed intro/tease shots)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) "
    "Gecko/20100101 Firefox/125.0",
]

# ─────────────────────────────────────────────────────────────────────────────
# ACT CATEGORY DEFINITIONS
# Each entry:
#   pp_slug:     PornPics category URL slug  (pornpics.com/categories/<slug>/)
#   folder:      local subfolder name under act_references/
#   base_tags:   taxonomy terms auto-applied on ingest (multi-tag supported)
#   description: human label for --list
# ─────────────────────────────────────────────────────────────────────────────
ACT_CATEGORIES: dict[str, dict] = {
    "cowgirl": {
        "pp_slug":     "cowgirl",
        "folder":      "cowgirl",
        "base_tags":   ["cowgirl_riding", "studio_pornshoot", "sharp_in_focus"],
        "description": "Woman on top, cowgirl riding position",
    },
    "reverse_cowgirl": {
        "pp_slug":     "reverse-cowgirl",
        "folder":      "reverse_cowgirl",
        "base_tags":   ["reverse_cowgirl", "studio_pornshoot", "sharp_in_focus"],
        "description": "Reverse cowgirl position",
    },
    "blowjob": {
        "pp_slug":     "blowjob",
        "folder":      "blowjob",
        "base_tags":   ["blowjob", "studio_pornshoot", "sharp_in_focus"],
        "description": "Single blowjob / fellatio",
    },
    "anal": {
        "pp_slug":     "anal-sex",
        "folder":      "anal",
        "base_tags":   ["anal_penetration", "studio_pornshoot", "sharp_in_focus"],
        "description": "Anal penetration",
    },
    "double_anal": {
        "pp_slug":     "double-anal",
        "folder":      "double_anal",
        "base_tags":   ["double_anal", "studio_pornshoot", "sharp_in_focus"],
        "description": "Double anal penetration (DAP)",
    },
    "missionary": {
        "pp_slug":     "missionary",
        "folder":      "missionary",
        "base_tags":   ["missionary", "studio_pornshoot", "sharp_in_focus"],
        "description": "Missionary position",
    },
    "piledriver": {
        "pp_slug":     "piledriver",
        "folder":      "piledriver",
        "base_tags":   ["piledriver", "studio_pornshoot", "sharp_in_focus"],
        "description": "Piledriver position",
    },
    "gangbang": {
        "pp_slug":     "gangbang",
        "folder":      "gangbang",
        "base_tags":   ["gangbang_3plus", "studio_pornshoot", "sharp_in_focus"],
        "description": "Gangbang (3+ men)",
    },
    "facial": {
        "pp_slug":     "cum-on-face",
        "folder":      "cumshot_facial",   # merges into existing folder
        "base_tags":   ["facial_cumshot", "cum_on_face", "studio_pornshoot", "sharp_in_focus"],
        "description": "Facial cumshot — supplements existing cumshot_facial folder",
    },
    "blowbang": {
        "pp_slug":     "blowbang",
        "folder":      "blowbang_bukkake",  # merges into existing folder
        "base_tags":   ["blowbang", "blowbang_multi", "facial_incoming", "studio_pornshoot"],
        "description": "Blowbang — supplements existing blowbang_bukkake folder",
    },
    "doggy": {
        "pp_slug":     "doggy-style",
        "folder":      "doggy",  # merges into existing folder
        "base_tags":   ["doggy_style", "studio_pornshoot", "sharp_in_focus"],
        "description": "Doggy style — supplements existing doggy folder",
    },
    "deepthroat": {
        "pp_slug":     "deepthroat",
        "folder":      "deepthroat",
        "base_tags":   ["blowjob", "studio_pornshoot", "sharp_in_focus"],
        "description": "Deepthroat blowjob",
    },
    "cum_walk": {
        "pp_slug":     "public-nudity",    # closest available — filter post-download
        "folder":      "cum_walk",
        "base_tags":   ["cum_walk", "covered_heavy", "cum_on_face", "natural_lighting"],
        "description": "Cum walk / public covered in cum (Artemis Carmona specialty)",
    },
    "double_penetration": {
        "pp_slug":     "double-penetration",
        "folder":      "double_penetration",
        "base_tags":   ["double_penetration", "studio_pornshoot", "sharp_in_focus"],
        "description": "Double penetration (vaginal + anal simultaneously)",
    },
    "double_anal": {
        "pp_slug":     "double-anal-penetration",
        "folder":      "double_anal",
        "base_tags":   ["double_anal", "studio_pornshoot", "sharp_in_focus"],
        "description": "Double anal penetration (DAP) — Alina Lopez specialty",
    },
}

# Content to exclude (consistent with existing scrapers)
_EXCL_KW = [
    "bbc", "big-black-cock", "blackzilla", "blacked", "interracial",
    "shemale", "tranny", "transsexual", "ts-", "ladyboy", "tgirl",
]


def _session():
    if _HAS_CLOUDSCRAPER:
        s = cloudscraper.create_scraper(
            browser={"browser": "chrome", "platform": "windows", "mobile": False}
        )
    else:
        import requests as _req
        s = _req.Session()
    s.headers.update({
        "User-Agent":      random.choice(USER_AGENTS),
        "Accept":          "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate",
        "DNT":             "1",
        "Connection":      "keep-alive",
    })
    return s


def _sleep():
    t = random.uniform(DELAY_MIN, DELAY_MAX)
    log.debug("sleeping %.1fs", t)
    time.sleep(t)


def _get(session: requests.Session, url: str) -> BeautifulSoup | None:
    try:
        r = session.get(url, timeout=TIMEOUT)
        if r.status_code != 200:
            log.warning("HTTP %s  %s", r.status_code, url)
            return None
        return BeautifulSoup(r.text, "html.parser")
    except Exception as e:
        log.warning("GET failed %s: %s", url, e)
        return None


def _gallery_ids_from_category(session, pp_slug: str,
                                max_galleries: int = 15) -> list[str]:
    """Fetch search results page and extract gallery IDs from thumbnail URLs.

    PornPics renders gallery cards in HTML with thumbnail images at:
      cdni.pornpics.com/460/<x>/<xxx>/<GALLERY_ID>/<GALLERY_ID>_NNN_hash.jpg
    The gallery ID is an 8-digit number embedded in each thumbnail URL.
    """
    url = f"{PP_BASE}/galleries/?q={pp_slug}"
    session.headers.update({"Referer": f"{PP_BASE}/"})
    r = session.get(url, timeout=TIMEOUT)
    if r.status_code != 200:
        log.warning("HTTP %s  %s", r.status_code, url)
        return []
    _sleep()

    # Extract gallery IDs from cdni thumbnail URLs
    # Pattern: cdni.pornpics.com/460/.../GALLERYID/GALLERYID_NNN_hash.jpg
    ids: list[str] = []
    seen: set[str] = set()
    for m in re.finditer(r"cdni\.pornpics\.com/\d+/\d+/\d+/(\d{6,10})/", r.text):
        gid = m.group(1)
        if gid in seen:
            continue
        if any(k in gid.lower() for k in _EXCL_KW):
            continue
        seen.add(gid)
        ids.append(gid)
        if len(ids) >= max_galleries:
            break
    log.info("  Category '%s': %d gallery IDs found", pp_slug, len(ids))
    return ids


def _image_urls_from_gallery(session, gallery_id: str) -> list[str]:
    """Fetch gallery page and return full-size image URLs.

    PornPics thumbnail CDN:  cdni.pornpics.com/460/.../GALLERYID/GALLERYID_NNN_hash.jpg
    Full-size CDN:           cdni.pornpics.com/1280/.../GALLERYID/GALLERYID_NNN_hash.jpg
    """
    url = f"{PP_BASE}/galleries/{gallery_id}/"
    r = session.get(url, timeout=TIMEOUT)
    if r.status_code != 200:
        log.warning("HTTP %s  %s", r.status_code, url)
        return []
    _sleep()

    urls: list[str] = []
    seen: set[str] = set()
    # Extract thumbnail URLs from the gallery page, then upscale to /1280/
    for m in re.finditer(
        r"cdni\.pornpics\.com/(\d+)/(\d+)/(\d+)/(" + gallery_id + r")/([^\"'\s>]+\.jpg)",
        r.text
    ):
        fname = m.group(5)
        if any(k in fname.lower() for k in _EXCL_KW):
            continue
        # Build full-size URL: replace resolution with 1280
        full = f"https://cdni.pornpics.com/1280/{m.group(2)}/{m.group(3)}/{gallery_id}/{fname}"
        if full not in seen:
            seen.add(full)
            urls.append(full)
    return urls


def _download_image(session: requests.Session, url: str, dest: Path) -> bool:
    if dest.exists():
        return True  # already have it
    try:
        r = session.get(url, timeout=TIMEOUT, stream=True)
        if r.status_code != 200:
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)
        size = dest.stat().st_size
        if size < 8192:          # < 8KB = likely error page or thumbnail
            dest.unlink()
            return False
        return True
    except Exception as e:
        log.warning("Download failed %s: %s", url, e)
        if dest.exists():
            dest.unlink()
        return False


# ─────────────────────────────────────────────────────────────────────────────
# DB helpers
# ─────────────────────────────────────────────────────────────────────────────

def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_term(conn: sqlite3.Connection, term: str) -> int | None:
    row = conn.execute("SELECT term_id FROM taxonomy_term WHERE term=?", (term,)).fetchone()
    if row:
        return row[0]
    log.warning("Unknown taxonomy term: '%s' — skipped", term)
    return None


def _index_and_tag(conn: sqlite3.Connection, img_path: Path,
                   act_category: str, base_tags: list[str]):
    """Insert frame into ref_frame + apply base_tags (multi-tag)."""
    size_kb = img_path.stat().st_size // 1024
    cur = conn.cursor()

    cur.execute(
        "INSERT OR IGNORE INTO ref_frame (path, filename, act_category, file_size_kb) VALUES (?,?,?,?)",
        (str(img_path), img_path.name, act_category, size_kb)
    )
    frame_id = cur.lastrowid
    if not frame_id:
        # Already exists — fetch id
        row = conn.execute("SELECT frame_id FROM ref_frame WHERE path=?", (str(img_path),)).fetchone()
        if not row:
            return
        frame_id = row[0]

    # Initialize score row
    cur.execute("INSERT OR IGNORE INTO frame_score (frame_id) VALUES (?)", (frame_id,))

    # Apply base tags (multi-tag — each image can carry many terms)
    for term in base_tags:
        tid = _ensure_term(conn, term)
        if tid:
            cur.execute(
                "INSERT OR REPLACE INTO frame_tag (frame_id, term_id, tagger) VALUES (?,?,'scraper')",
                (frame_id, tid)
            )
    conn.commit()


def index_existing(cat_name: str | None = None):
    """Re-index + re-tag all existing images in act_references."""
    conn = _connect()
    cats = {cat_name: ACT_CATEGORIES[cat_name]} if cat_name else ACT_CATEGORIES
    total = 0
    for cname, cdef in cats.items():
        folder = SRC_ROOT / cdef["folder"]
        if not folder.exists():
            continue
        for img in sorted(folder.glob("*.jpg")) + sorted(folder.glob("*.png")) + sorted(folder.glob("*.webp")):
            _index_and_tag(conn, img, cdef["folder"], cdef["base_tags"])
            total += 1
    log.info("Re-indexed %d images", total)
    conn.close()


def scrape_category(cat_name: str, limit: int = 100, dry_run: bool = False):
    cdef = ACT_CATEGORIES[cat_name]
    folder = SRC_ROOT / cdef["folder"]
    folder.mkdir(parents=True, exist_ok=True)

    existing = len(list(folder.glob("*.jpg")) + list(folder.glob("*.png")) + list(folder.glob("*.webp")))
    log.info("Category '%s' → %s  (%d existing, want %d total)",
             cat_name, folder, existing, limit)

    session  = _session()
    gallery_ids = _gallery_ids_from_category(session, cdef["pp_slug"], max_galleries=30)
    if not gallery_ids:
        log.warning("No galleries found for '%s'", cat_name)
        return

    conn  = _connect() if not dry_run else None
    saved = 0

    for gid in gallery_ids:
        if saved >= limit:
            break
        img_urls = _image_urls_from_gallery(session, gid)
        if not img_urls:
            continue

        for i, url in enumerate(img_urls[GALLERY_SKIP:GALLERY_SKIP + IMGS_PER_GALLERY]):
            if saved >= limit:
                break
            ext   = Path(urlparse(url).path).suffix or ".jpg"
            fname = f"{cat_name}_{gid}_{i:02d}{ext}"
            dest  = folder / fname

            if dry_run:
                log.info("  [DRY] Would download %s → %s", url, fname)
                saved += 1
                continue

            ok = _download_image(session, url, dest)
            if ok:
                _index_and_tag(conn, dest, cdef["folder"], cdef["base_tags"])
                saved += 1
                log.info("  [%d/%d] %s", saved, limit, fname)
            _sleep()

    if conn:
        conn.close()
    log.info("Saved %d images for '%s'", saved, cat_name)


def print_stats():
    conn = _connect()
    rows = conn.execute("""
        SELECT rf.act_category,
               COUNT(*) total,
               SUM(CASE WHEN fp.frame_id IS NOT NULL THEN 1 ELSE 0 END) posed,
               ROUND(AVG(fs.total_score), 2) avg_score
        FROM ref_frame rf
        LEFT JOIN frame_score fs ON rf.frame_id = fs.frame_id
        LEFT JOIN frame_pose   fp ON rf.frame_id = fp.frame_id
        GROUP BY rf.act_category
        ORDER BY total DESC
    """).fetchall()
    print(f"\n{'Act Category':25s} {'Frames':>7} {'Posed':>6} {'AvgScore':>9}")
    print("-" * 55)
    for r in rows:
        print(f"  {(r[0] or '?'):23s} {r[1]:7d} {(r[2] or 0):6d} {(r[3] or 0.0):9.2f}")
    print()
    conn.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list",       action="store_true", help="List available categories")
    ap.add_argument("--cat",        metavar="NAME",      help="Scrape one category")
    ap.add_argument("--all",        action="store_true", help="Scrape all categories")
    ap.add_argument("--limit",      type=int, default=60, help="Max images per category (default 60)")
    ap.add_argument("--dry-run",    action="store_true", help="Preview without downloading")
    ap.add_argument("--index-only", action="store_true", help="Re-index + re-tag existing files only")
    ap.add_argument("--stats",      action="store_true", help="Show DB stats")
    args = ap.parse_args()

    if args.list:
        print(f"\n{'Key':20s} {'Folder':22s} {'PornPics slug':20s}  Description")
        print("-" * 90)
        for k, v in ACT_CATEGORIES.items():
            print(f"  {k:18s} {v['folder']:22s} {v['pp_slug']:20s}  {v['description']}")
        print()
        return

    if args.stats:
        print_stats()
        return

    if args.index_only:
        index_existing(args.cat)
        return

    if args.cat:
        if args.cat not in ACT_CATEGORIES:
            ap.error(f"Unknown category '{args.cat}'. Use --list to see options.")
        scrape_category(args.cat, limit=args.limit, dry_run=args.dry_run)
        print_stats()
        return

    if args.all:
        for cat_name in ACT_CATEGORIES:
            scrape_category(cat_name, limit=args.limit, dry_run=args.dry_run)
        print_stats()
        return

    ap.print_help()


if __name__ == "__main__":
    main()
