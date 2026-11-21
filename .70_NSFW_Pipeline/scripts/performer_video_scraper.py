"""
performer_video_scraper.py — Scrape Eporner for all videos per performer.

Uses Eporner's public search API to index every video for a performer,
classify potential training use cases (Character LORA, Act LORA, etc.),
and write a download queue for yt-dlp.

Targets:
  Primary  — performers already linked in scene_taxonomy.db (frame data exists)
  Secondary — top performers by votes/priority_score from models.db

Output:
  .agents/results/performer_video_index/<slug>.json   — full video list
  .agents/results/performer_video_index/summary.csv   — cross-performer overview
  .agents/results/performer_video_index/download_queue.txt  — yt-dlp ready URLs

Usage:
    python performer_video_scraper.py --list           # show target performers
    python performer_video_scraper.py --top 10         # top 10 by priority_score
    python performer_video_scraper.py --name "Artemis Carmona"
    python performer_video_scraper.py --all-linked     # all frame-linked performers
    python performer_video_scraper.py --all-linked --download-queue
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB
from reference_media_paths import PIPELINE_RESULTS_ROOT


try:
    import cloudscraper
    _scraper = cloudscraper.create_scraper()
    def _get(url, **kw):
        return _scraper.get(url, **kw)
except ImportError:
    import requests
    def _get(url, **kw):
        return requests.get(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        }, **kw)

# ─── Paths ────────────────────────────────────────────────────────────────────
MODELS_DB   = Path("D:/.000_AI/models.db")
TAXONOMY_DB = SCENE_TAXONOMY_DB
OUT_DIR     = PIPELINE_RESULTS_ROOT / "performer_video_index"

# ─── Eporner API ──────────────────────────────────────────────────────────────
EP_API     = "https://www.eporner.com/api/v2/video/search/"
EP_BASE    = "https://www.eporner.com"
PER_PAGE   = 50
RATE_S     = 1.5   # seconds between API pages

# ─── Act classification — map Eporner video tags → our category taxonomy ─────
# Ordered by specificity: more specific matches take priority.
ACT_TAG_MAP: list[tuple[str, list[str]]] = [
    ("blowbang_bukkake", ["blowbang", "gangbang facial", "multi facial", "bukake", "bukkake"]),
    ("cumwalk",          ["cum walk", "cumwalk", "public cum", "public facial"]),
    ("cumshot_facial",   ["facial", "cum on face", "facial cumshot", "cum facial"]),
    ("pov",              ["pov", "point of view", "pov blowjob"]),
    ("cowgirl",          ["cowgirl", "reverse cowgirl", "riding"]),
    ("doggy",            ["doggy", "doggy style", "doggystyle"]),
    ("anal",             ["anal", "anal sex", "anal creampie"]),
    ("blowjob",          ["blowjob", "oral", "deepthroat", "bj"]),
    ("onlyfans",         ["solo", "masturbation", "solo girl", "fingering"]),
    ("gangbang",         ["gangbang", "group sex", "orgy"]),
    ("step_scenario",    ["step", "taboo", "roleplay", "family roleplay"]),
    ("blonde_natural",   ["natural tits", "natural boobs", "blonde"]),
]

# Predicted use cases per detected act category
USE_CASE_MAP = {
    "blowbang_bukkake": ["act_lora:blowbang_bukkake", "checkpoint_data", "i2v_reference"],
    "cumwalk":          ["act_lora:cumwalk", "i2v_reference", "checkpoint_data"],
    "cumshot_facial":   ["act_lora:cumshot_facial", "i2v_reference"],
    "pov":              ["act_lora:pov", "checkpoint_data"],
    "cowgirl":          ["act_lora:cowgirl", "checkpoint_data"],
    "doggy":            ["act_lora:doggy"],
    "anal":             ["act_lora:anal"],
    "blowjob":          ["act_lora:blowjob", "checkpoint_data"],
    "onlyfans":         ["character_lora", "act_lora:onlyfans"],
    "gangbang":         ["act_lora:blowbang_bukkake", "checkpoint_data"],
    "step_scenario":    ["act_lora:step_scenario"],
    "blonde_natural":   ["act_lora:blonde_natural", "character_lora"],
}
CHARACTER_LORA_TAGS = {"facial", "solo", "pov", "blowjob", "masturbation", "natural tits", "big tits"}


def classify_video(tags: list[str], title: str) -> tuple[list[str], list[str]]:
    """Return (detected_acts, use_cases) from video tag list + title."""
    tag_str = " ".join(t.lower() for t in tags) + " " + title.lower()
    acts = []
    for act, keywords in ACT_TAG_MAP:
        if any(kw in tag_str for kw in keywords):
            acts.append(act)
    # Always include character_lora if any character-relevant tags present
    use_cases: set[str] = set()
    for act in acts:
        use_cases.update(USE_CASE_MAP.get(act, []))
    if any(kw in tag_str for kw in CHARACTER_LORA_TAGS):
        use_cases.add("character_lora")
    return acts, sorted(use_cases)


# ─── Eporner API calls ────────────────────────────────────────────────────────

def search_performer_videos(name: str, max_pages: int = 40) -> list[dict]:
    """Fetch all videos for a performer via Eporner API. Returns list of video dicts."""
    results = []
    page = 1
    print(f"  Searching Eporner for: {name!r}", flush=True)

    while page <= max_pages:
        params = {
            "query":     name,
            "per_page":  PER_PAGE,
            "page":      page,
            "format":    "json",
            "thumbsize": "big",
        }
        try:
            r = _get(EP_API, params=params, timeout=20)
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            print(f"    ERROR page {page}: {e}", flush=True)
            break

        videos = data.get("videos", [])
        if not videos:
            break

        total = data.get("count", "?")
        print(f"    Page {page}: {len(videos)} videos  (total reported: {total})", flush=True)

        for v in videos:
            kw_raw = v.get("keywords", "")
            tags = [t.strip() for t in kw_raw.split(",") if t.strip()] if isinstance(kw_raw, str) else [t.get("tag", "") for t in kw_raw]
            title = v.get("title", "")
            acts, use_cases = classify_video(tags, title)
            raw_url = v.get("url", "")
            vid_url = raw_url if raw_url.startswith("http") else EP_BASE + raw_url
            results.append({
                "id":         v.get("id", ""),
                "title":      title,
                "url":        vid_url,
                "embed":      v.get("embed", ""),
                "length_s":   v.get("length_sec", 0),
                "views":      v.get("views", 0),
                "rating":     v.get("rate", 0),
                "added":      v.get("added", ""),
                "tags":       tags,
                "acts":       acts,
                "use_cases":  use_cases,
            })

        # Stop if we got fewer than per_page (last page)
        if len(videos) < PER_PAGE:
            break

        page += 1
        time.sleep(RATE_S)

    print(f"  → {len(results)} total videos found for {name!r}", flush=True)
    return results


# ─── DB queries ───────────────────────────────────────────────────────────────

def get_linked_performers() -> list[dict]:
    """Performers already frame-linked in scene_taxonomy.db — primary targets."""
    conn = sqlite3.connect(str(TAXONOMY_DB))
    rows = conn.execute("""
        SELECT fm.model_name, COUNT(*) frame_count
        FROM frame_model fm
        GROUP BY fm.model_name
        ORDER BY frame_count DESC
    """).fetchall()
    conn.close()

    linked = []
    mconn = sqlite3.connect(str(MODELS_DB))
    for name, count in rows:
        r = mconn.execute(
            "SELECT model_slug, votes, priority_score FROM models WHERE lower(model_name) = lower(?) LIMIT 1",
            (name,)
        ).fetchone()
        slug = r[0] if r else re.sub(r"[^\w]", "_", name.lower())
        linked.append({"name": name, "slug": slug, "frame_count": count,
                        "votes": r[1] if r else None, "priority": r[2] if r else None})
    mconn.close()
    return linked


def get_top_performers(n: int) -> list[dict]:
    """Top-N performers by priority_score from models.db."""
    conn = sqlite3.connect(str(MODELS_DB))
    rows = conn.execute("""
        SELECT model_name, model_slug, votes, favorited, priority_score
        FROM models
        WHERE priority_score IS NOT NULL AND priority_score > 0
        ORDER BY priority_score DESC
        LIMIT ?
    """, (n,)).fetchall()
    conn.close()
    return [{"name": r[0], "slug": r[1], "frame_count": 0,
             "votes": r[2], "priority": r[4]} for r in rows]


# ─── Output writers ───────────────────────────────────────────────────────────

def save_performer_index(slug: str, name: str, videos: list[dict]) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{slug}.json"
    payload = {
        "performer":    name,
        "slug":         slug,
        "scraped_at":   datetime.now().isoformat(),
        "total_videos": len(videos),
        "videos":       videos,
    }
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def save_summary_csv(all_results: list[dict]):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "summary.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[
            "performer", "total_videos", "character_lora_candidates",
            "top_act", "top_act_count", "avg_views", "scraped_at"
        ])
        w.writeheader()
        for r in all_results:
            w.writerow(r)
    return out


_4K_KEYWORDS = re.compile(r'\b(4k|4K|2160p|1440p|2k|2K|uhd|UHD|QHD)\b')

def is_high_res(v: dict) -> bool:
    """True if video title or tags suggest 2K+ resolution."""
    return bool(_4K_KEYWORDS.search(v.get("title", "") + " " + " ".join(v.get("tags", []))))


def save_download_queue(all_performers_videos: list[tuple[str, list[dict]]]):
    """Write yt-dlp ready URL file — top-10 2K+ videos per performer."""
    out = OUT_DIR / "download_queue.txt"
    lines = [
        "# yt-dlp download queue — 2K/4K videos only",
        "# Run: yt-dlp --batch-file download_queue.txt -f 'bestvideo[height>=1440]+bestaudio/best' -o '%(uploader)s__%(title)s.%(ext)s'",
        "",
    ]
    total_queued = 0
    for name, videos in all_performers_videos:
        # Strict 2K+ filter — no fallback
        hires = [v for v in videos if is_high_res(v)]
        if not hires:
            lines.append(f"# {name}  ({len(videos)} total | 0 2K+ | SKIPPED — no 2K+ videos found)")
            lines.append("")
            continue
        top = sorted(hires, key=lambda v: v.get("views", 0), reverse=True)[:10]
        lines.append(f"# {name}  ({len(videos)} total | {len(hires)} 2K+ | queuing top {len(top)})")
        for v in top:
            lines.append(f"{v['url']}")
            lines.append(f"# title={v['title'][:80]}  views={v.get('views',0)}  acts={v['acts']}")
        lines.append("")
        total_queued += len(top)
    lines.append(f"# Total queued: {total_queued} videos")
    out.write_text("\n".join(lines), encoding="utf-8")
    return out, total_queued


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="Scrape Eporner video index per performer")
    p.add_argument("--list",         action="store_true", help="List target performers and exit")
    p.add_argument("--name",         metavar="NAME",      help="Single performer by name")
    p.add_argument("--all-linked",   action="store_true", help="All performers linked in scene_taxonomy.db")
    p.add_argument("--top",          type=int, metavar="N", help="Top-N performers by priority_score from models.db")
    p.add_argument("--max-pages",    type=int, default=40, help="Max API pages per performer (50 videos/page)")
    p.add_argument("--names",         metavar="NAME,...",  help="Comma-separated list of performer names")
    p.add_argument("--download-queue", action="store_true", help="Write yt-dlp download queue file")
    p.add_argument("--dry-run",      action="store_true", help="List targets only, no API calls")
    args = p.parse_args()

    # Determine target list
    targets: list[dict] = []
    if args.name:
        slug = re.sub(r"[^\w]", "_", args.name.lower()).strip("_")
        targets = [{"name": args.name, "slug": slug, "frame_count": 0, "votes": None, "priority": None}]
    elif args.names:
        for n in [x.strip() for x in args.names.split(",") if x.strip()]:
            slug = re.sub(r"[^\w]", "_", n.lower()).strip("_")
            targets.append({"name": n, "slug": slug, "frame_count": 0, "votes": None, "priority": None})
    elif args.all_linked:
        targets = get_linked_performers()
    elif args.top:
        targets = get_top_performers(args.top)
    else:
        # Default: linked performers + top 5 by priority
        seen = {t["name"] for t in get_linked_performers()}
        targets = get_linked_performers()
        for t in get_top_performers(10):
            if t["name"] not in seen:
                targets.append(t)
                seen.add(t["name"])

    if args.list or args.dry_run:
        print(f"\n{'Performer':30}  {'Slug':25}  {'Frames':>7}  {'Votes':>6}  {'Priority':>8}")
        print("-" * 85)
        for t in targets:
            print(f"  {t['name']:30}  {t['slug']:25}  {t['frame_count']:7}  "
                  f"{str(t['votes'] or '-'):>6}  {str(t['priority'] or '-'):>8}")
        print(f"\n  {len(targets)} performers targeted")
        if args.dry_run:
            return

    print(f"\nScraping {len(targets)} performers (max {args.max_pages * PER_PAGE} videos each)\n")

    summary_rows = []
    all_performers_videos: list[tuple[str, list[dict]]] = []

    for t in targets:
        name, slug = t["name"], t["slug"]
        print(f"\n[{name}]")

        # Skip if already indexed recently
        existing = OUT_DIR / f"{slug}.json"
        if existing.exists():
            age_h = (datetime.now().timestamp() - existing.stat().st_mtime) / 3600
            if age_h < 24:
                print(f"  Already scraped {age_h:.0f}h ago — loading from cache")
                data = json.loads(existing.read_text(encoding="utf-8"))
                videos = data.get("videos", [])
            else:
                videos = search_performer_videos(name, args.max_pages)
                save_performer_index(slug, name, videos)
        else:
            videos = search_performer_videos(name, args.max_pages)
            save_performer_index(slug, name, videos)

        if not videos:
            continue

        all_performers_videos.append((name, videos))

        # Summary stats
        char_lora = sum(1 for v in videos if "character_lora" in v.get("use_cases", []))
        act_counts: dict[str, int] = {}
        for v in videos:
            for act in v.get("acts", []):
                act_counts[act] = act_counts.get(act, 0) + 1
        top_act = max(act_counts, key=act_counts.get) if act_counts else "unknown"
        avg_views = sum(v.get("views", 0) for v in videos) / len(videos)

        summary_rows.append({
            "performer":              name,
            "total_videos":           len(videos),
            "character_lora_candidates": char_lora,
            "top_act":                top_act,
            "top_act_count":          act_counts.get(top_act, 0),
            "avg_views":              f"{avg_views:.0f}",
            "scraped_at":             datetime.now().isoformat(),
        })

        print(f"  Acts found: {dict(sorted(act_counts.items(), key=lambda x: -x[1]))}")
        print(f"  Character LORA candidates: {char_lora}")

    if summary_rows:
        csv_out = save_summary_csv(summary_rows)
        print(f"\nSummary CSV → {csv_out}")

    if args.download_queue and all_performers_videos:
        q_out, total_q = save_download_queue(all_performers_videos)
        print(f"Download queue → {q_out}  ({total_q} videos queued)")
        print(f"  Run: yt-dlp --batch-file \"{q_out}\" -f 'bestvideo[height>=1440]+bestaudio/best' -o '%(uploader)s__%(title)s.%(ext)s'")

    print(f"\nDone. Index files → {OUT_DIR}")


if __name__ == "__main__":
    main()
