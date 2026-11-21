"""
scene_extract.py — Scene-change aware frame extraction for LORA/training use.

Extracts frames at scene transitions (character/act changes) from training videos.
Designed for 4K compilation sources where naive time-interval sampling misses most content.

Strategy:
  1. Detect scene change timestamps via ffprobe/ffmpeg (fast first pass)
  2. Extract one frame per scene change at target width (1024px for 4K, 768px otherwise)
  3. Apply time-interval fallback (every N seconds) to catch long steady scenes
  4. Deduplicate frames closer than MIN_GAP_S seconds
  5. Re-index all new frames into scene_taxonomy.db

Usage:
    python scene_extract.py --cat goon                    # process all videos in data/training/goon/videos/
    python scene_extract.py --cat cumshot_facial          # same for cumshot_facial
    python scene_extract.py --cat goon --threshold 0.3   # lower = more sensitive scene detection
    python scene_extract.py --all                         # all training categories
    python scene_extract.py --dry-run --cat goon          # preview counts, no extraction
    python scene_extract.py --stats                       # DB frame counts per category
"""

import argparse
import re
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB, TRAINING_ROOT

# ─── Paths ────────────────────────────────────────────────────────────────────

TRAINING  = TRAINING_ROOT
DB_PATH   = SCENE_TAXONOMY_DB

# ─── Tuning ───────────────────────────────────────────────────────────────────
DEFAULT_SCENE_THRESHOLD = 0.35   # scene score 0-1; 0.3 = sensitive, 0.4 = conservative
MIN_GAP_S               = 4.0    # minimum seconds between two extracted frames (dedup)
FALLBACK_INTERVAL_S     = 45.0   # time-interval fallback: extract every N sec even if no scene change
MIN_FILE_KB             = 30     # skip frames smaller than this (transition/black frames)
WIDTH_4K                = 1024   # output width for 4K (2160p / 1440p) sources
WIDTH_HD                = 768    # output width for 1080p and below

# ─── DB Schema (subset — mirrors scene_taxonomy_db.py) ────────────────────────
_DDL = """
CREATE TABLE IF NOT EXISTS ref_frame (
    frame_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    path           TEXT UNIQUE,
    filename       TEXT,
    source_video   TEXT,
    act_category   TEXT,
    timestamp_s    REAL,
    file_size_kb   INTEGER
);
CREATE TABLE IF NOT EXISTS frame_score (
    frame_id    INTEGER PRIMARY KEY REFERENCES ref_frame(frame_id),
    total_score REAL DEFAULT 0.0,
    camera_score REAL DEFAULT 0.0,
    act_score    REAL DEFAULT 0.0
);
"""


def get_video_info(mp4: Path) -> tuple[float, int]:
    """Returns (duration_s, height_px). Returns (0, 0) on failure."""
    r = subprocess.run(
        ["ffprobe", "-v", "quiet",
         "-show_entries", "format=duration:stream=height",
         "-select_streams", "v:0",
         "-of", "csv=p=0", str(mp4)],
        capture_output=True, text=True
    )
    lines = [l.strip() for l in r.stdout.strip().split("\n") if l.strip()]
    height, duration = 0, 0.0
    for l in lines:
        try:
            val = float(l)
            if val > 100:   # height is typically > 100
                if val > 1000:
                    duration = val
                else:
                    height = int(val)
            elif val < 100:
                duration = val
        except ValueError:
            pass
    # Fallback: get duration separately
    if duration <= 0:
        r2 = subprocess.run(
            ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(mp4)],
            capture_output=True, text=True
        )
        try:
            duration = float(r2.stdout.strip().split("\n")[0])
        except Exception:
            pass
    if height <= 0:
        r3 = subprocess.run(
            ["ffprobe", "-v", "quiet", "-select_streams", "v:0",
             "-show_entries", "stream=height", "-of", "csv=p=0", str(mp4)],
            capture_output=True, text=True
        )
        try:
            height = int(r3.stdout.strip().split("\n")[0])
        except Exception:
            pass
    return duration, height


def detect_scene_timestamps(mp4: Path, threshold: float) -> list[float]:
    """
    Detect scene changes using a fast proxy decode (scale=320:-2).
    Scaling to 320px before scene analysis reduces memory/CPU ~50x vs 4K decode.
    Returns sorted list of timestamps in seconds.
    """
    print(f"    Detecting scene changes (threshold={threshold}, proxy=320px) ...", flush=True)
    # scale to 320px wide before scene filter — makes 4K analysis ~10x faster
    r = subprocess.run(
        ["ffmpeg", "-i", str(mp4),
         "-vf", f"scale=320:-2,select='gt(scene,{threshold})',showinfo",
         "-vsync", "vfr",
         "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    timestamps = []
    pat = re.compile(r"pts_time:([\d.]+)")
    for line in r.stderr.split("\n"):
        m = pat.search(line)
        if m:
            timestamps.append(float(m.group(1)))
    print(f"    Found {len(timestamps)} scene-change timestamps", flush=True)
    return sorted(timestamps)


def merge_with_fallback(scene_ts: list[float], duration: float, fallback_s: float) -> list[float]:
    """
    Combine scene-detection timestamps with time-interval fallback.
    Ensures we don't miss a long steady scene (e.g. 90s of same performer).
    """
    all_ts = list(scene_ts)
    t = fallback_s
    while t < duration - 5:
        # Only add if not already covered within MIN_GAP_S
        if not any(abs(t - ts) < MIN_GAP_S for ts in all_ts):
            all_ts.append(t)
        t += fallback_s
    return sorted(all_ts)


def dedup_timestamps(timestamps: list[float]) -> list[float]:
    """Remove timestamps closer than MIN_GAP_S seconds."""
    result = []
    for t in sorted(timestamps):
        if not result or (t - result[-1]) >= MIN_GAP_S:
            result.append(t)
    return result


def make_stem(mp4: Path) -> str:
    """Sanitized filename stem for output frames (matches eporner_ingest.py convention)."""
    stem = re.sub(r"[^\w\-]", "_", mp4.stem)
    # Normalize multiple underscores and truncate
    stem = re.sub(r"_{2,}", "_", stem)
    return stem[:55]


def extract_frame(mp4: Path, t: float, out: Path, width: int) -> bool:
    """Extract a single frame at timestamp t. Returns True on success."""
    r = subprocess.run(
        ["ffmpeg", "-ss", f"{t:.3f}", "-i", str(mp4),
         "-frames:v", "1", "-update", "1",
         "-q:v", "2",
         "-vf", f"scale={width}:-2",
         str(out), "-y"],
        capture_output=True
    )
    return r.returncode == 0 and out.exists() and out.stat().st_size >= MIN_FILE_KB * 1024


def process_video(mp4: Path, refs_dir: Path, threshold: float, dry_run: bool) -> dict:
    """Full pipeline for one video. Returns stats dict."""
    print(f"\n  [{mp4.name[:60]}]", flush=True)

    duration, height = get_video_info(mp4)
    if duration <= 0:
        print(f"    ERROR: could not read duration", flush=True)
        return {"video": mp4.name, "extracted": 0, "skipped": 0, "error": True}

    output_width = WIDTH_4K if height >= 1440 else WIDTH_HD
    print(f"    Duration: {duration:.0f}s  Height: {height}px  Output: {output_width}px", flush=True)

    if dry_run:
        est_scenes = int(duration / 30)  # rough estimate
        print(f"    DRY RUN — estimated ~{est_scenes} scene-change frames", flush=True)
        return {"video": mp4.name, "extracted": 0, "skipped": 0, "dry_run": True}

    # Scene detection pass
    scene_ts = detect_scene_timestamps(mp4, threshold)

    # Merge with fallback interval
    all_ts = merge_with_fallback(scene_ts, duration, FALLBACK_INTERVAL_S)

    # Dedup
    final_ts = dedup_timestamps(all_ts)
    print(f"    Timestamps after merge+dedup: {len(final_ts)}", flush=True)

    stem = make_stem(mp4)
    refs_dir.mkdir(parents=True, exist_ok=True)

    extracted, skipped = 0, 0
    for t in final_ts:
        out = refs_dir / f"{stem}_t{int(t):05d}.jpg"
        if out.exists():
            skipped += 1
            continue
        ok = extract_frame(mp4, t, out, output_width)
        if ok:
            extracted += 1
        # Progress every 25 frames
        if (extracted + skipped) % 25 == 0:
            print(f"    ... {extracted} extracted, {skipped} skipped", flush=True)

    print(f"    Done: {extracted} new frames, {skipped} already existed", flush=True)
    return {"video": mp4.name, "extracted": extracted, "skipped": skipped}


def db_index_frames(refs_dir: Path, category: str) -> int:
    """Index all frames in refs_dir into scene_taxonomy.db. Returns insert count."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.executescript(_DDL)
    cur = conn.cursor()
    inserted = 0
    for frame in sorted(refs_dir.glob("*.jpg")):
        size_kb = frame.stat().st_size // 1024
        if size_kb < MIN_FILE_KB:
            continue  # skip tiny frames even if they slipped through
        ts_match = re.search(r"_t(\d+)", frame.stem)
        ts = float(ts_match.group(1)) if ts_match else None
        cur.execute(
            "INSERT OR IGNORE INTO ref_frame "
            "(path, filename, source_video, act_category, timestamp_s, file_size_kb) "
            "VALUES (?,?,?,?,?,?)",
            (str(frame), frame.name, refs_dir.parent.name, category, ts, size_kb)
        )
        if cur.lastrowid:
            cur.execute(
                "INSERT OR IGNORE INTO frame_score (frame_id) VALUES (?)",
                (cur.lastrowid,)
            )
            inserted += 1
    conn.commit()
    conn.close()
    return inserted


def cmd_stats():
    conn = sqlite3.connect(str(DB_PATH))
    print("\nFrame counts per category in scene_taxonomy.db:\n")
    for row in conn.execute(
        "SELECT act_category, COUNT(*), AVG(file_size_kb) "
        "FROM ref_frame GROUP BY act_category ORDER BY COUNT(*) DESC"
    ):
        print(f"  {row[0]:30}  {row[1]:4d} frames  avg {row[2]:.0f}KB")
    conn.close()


def main():
    p = argparse.ArgumentParser(description="Scene-change aware frame extraction")
    grp = p.add_mutually_exclusive_group(required=True)
    grp.add_argument("--cat",   metavar="CATEGORY", help="Process videos in data/training/<cat>/videos/")
    grp.add_argument("--all",   action="store_true", help="Process all training categories")
    grp.add_argument("--stats", action="store_true", help="Show DB frame counts")
    p.add_argument("--threshold", type=float, default=DEFAULT_SCENE_THRESHOLD,
                   help=f"Scene detection sensitivity 0-1 (default {DEFAULT_SCENE_THRESHOLD})")
    p.add_argument("--dry-run", action="store_true", help="Preview only, no extraction")
    p.add_argument("--workers", type=int, default=1,
                   help="Parallel workers (default 1; 4K videos saturate CPU at 1)")
    args = p.parse_args()

    if args.stats:
        cmd_stats()
        return

    cats = []
    if args.all:
        cats = [d.name for d in sorted(TRAINING.iterdir()) if d.is_dir()]
    else:
        cats = [args.cat]

    total_extracted = 0
    total_indexed   = 0

    for cat in cats:
        vids_dir = TRAINING / cat / "videos"
        refs_dir = TRAINING / cat / "refs"
        if not vids_dir.exists():
            print(f"\n[{cat}] videos/ dir not found, skipping")
            continue

        mp4s = sorted(vids_dir.glob("*.mp4"))
        if not mp4s:
            print(f"\n[{cat}] No .mp4 files found in {vids_dir}")
            continue

        print(f"\n{'='*60}")
        print(f"Category: {cat}  ({len(mp4s)} videos)")
        print(f"{'='*60}")

        for mp4 in mp4s:
            result = process_video(mp4, refs_dir, args.threshold, args.dry_run)
            total_extracted += result.get("extracted", 0)

        if not args.dry_run:
            indexed = db_index_frames(refs_dir, cat)
            total_indexed += indexed
            print(f"\n  DB indexed: {indexed} new frames for [{cat}]")

    print(f"\n{'='*60}")
    print(f"TOTAL extracted: {total_extracted}  DB indexed: {total_indexed}")


if __name__ == "__main__":
    main()
