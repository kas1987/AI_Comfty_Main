"""
Reference frame metadata tracker.
Scans act_references/ and Downloads videos, indexes everything into SQLite.
Supports: quick tag lookup, "select best for LoRA", "mark as used".
Wan video linking is retired; see D:\\.000_AI\\Models\\VIDEO.md.

Usage:
  python reference_metadata.py --build          # full index rebuild
  python reference_metadata.py --tag <path> <tags...>  # add tags to a frame
  python reference_metadata.py --best <category>       # print best frames by size
  python reference_metadata.py --stats                  # summary table
"""
import argparse, sqlite3, hashlib, json
from pathlib import Path
from reference_media_paths import ACT_REFERENCES
from training_paths import REFERENCE_FRAMES_DB as _REF_FRAMES_DB

DB_PATH  = _REF_FRAMES_DB  # consolidated 2026-10-13 to .70_NSFW_Pipeline/db
SRC_ROOT = ACT_REFERENCES

DOWNLOADS = Path("C:/Users/kas41/Downloads")
COMFY_IN  = Path("D:/.000_AI/ComfyUI/input")

SCHEMA = """
CREATE TABLE IF NOT EXISTS ref_frames (
    frame_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    path         TEXT UNIQUE NOT NULL,
    filename     TEXT NOT NULL,
    act_category TEXT NOT NULL,
    source_video TEXT,
    timestamp_s  REAL,
    file_size_kb INTEGER,
    width        INTEGER,
    height       INTEGER,
    tags         TEXT DEFAULT '[]',        -- JSON array of string tags
    quality_tier TEXT DEFAULT 'unrated',   -- unrated|low|medium|high|hero
    selected     INTEGER DEFAULT 0,        -- 1 = manually selected as good source
    wan_output   TEXT,                     -- path to WAN video generated from this frame
    notes        TEXT,
    indexed_at   TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_act ON ref_frames(act_category);
CREATE INDEX IF NOT EXISTS idx_quality ON ref_frames(quality_tier);
CREATE INDEX IF NOT EXISTS idx_selected ON ref_frames(selected);

CREATE TABLE IF NOT EXISTS source_videos (
    video_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    path         TEXT UNIQUE NOT NULL,
    filename     TEXT NOT NULL,
    act_category TEXT,
    duration_s   REAL,
    frame_count  INTEGER DEFAULT 0,
    tags         TEXT DEFAULT '[]',
    notes        TEXT
);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.executescript(SCHEMA)
    conn.row_factory = sqlite3.Row
    return conn


def get_image_dims(path: Path) -> tuple[int, int]:
    try:
        import subprocess
        r = subprocess.run(
            ["ffprobe", "-v", "quiet", "-show_entries", "stream=width,height",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True
        )
        parts = r.stdout.strip().split("\n")[0].split(",")
        return int(parts[0]), int(parts[1])
    except Exception:
        return 0, 0


def parse_timestamp(filename: str) -> float | None:
    import re
    m = re.search(r'_t(\d+)', filename)
    return float(m.group(1)) if m else None


def parse_source_video(filename: str, category: str) -> str:
    # Reconstruct approximate source video name from frame filename
    # Frame format: <stem>_t<seconds>.jpg
    import re
    stem = re.sub(r'_t\d+$', '', Path(filename).stem)
    # Map back to original video in Downloads
    for v in DOWNLOADS.glob("*.mp4"):
        clean = re.sub(r'[^\w\-]', '_', v.stem)[:40]
        if stem.startswith(clean[:20]):
            return v.name
    return f"unknown ({category})"


def build_index(conn: sqlite3.Connection, verbose: bool = True):
    cur = conn.cursor()
    inserted = 0
    skipped = 0

    for category_dir in sorted(SRC_ROOT.iterdir()):
        if not category_dir.is_dir():
            continue
        category = category_dir.name

        frames = list(category_dir.glob("*.jpg")) + list(category_dir.glob("*.png"))
        for frame in sorted(frames):
            path_str = str(frame)
            existing = cur.execute("SELECT frame_id FROM ref_frames WHERE path=?", (path_str,)).fetchone()
            if existing:
                skipped += 1
                continue

            size_kb = frame.stat().st_size // 1024
            ts = parse_timestamp(frame.name)
            src_video = parse_source_video(frame.name, category)
            w, h = get_image_dims(frame)

            # Auto quality tier based on file size
            if size_kb >= 800:    tier = "high"
            elif size_kb >= 400:  tier = "medium"
            else:                 tier = "low"

            cur.execute("""
                INSERT OR IGNORE INTO ref_frames
                (path, filename, act_category, source_video, timestamp_s,
                 file_size_kb, width, height, quality_tier)
                VALUES (?,?,?,?,?,?,?,?,?)
            """, (path_str, frame.name, category, src_video, ts,
                  size_kb, w, h, tier))
            inserted += 1

    conn.commit()
    if verbose:
        print(f"Indexed: {inserted} new frames, {skipped} already present")


def add_tags(conn: sqlite3.Connection, path_pattern: str, new_tags: list[str]):
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT frame_id, path, tags FROM ref_frames WHERE path LIKE ?",
        (f"%{path_pattern}%",)
    ).fetchall()
    if not rows:
        print(f"No frames matching: {path_pattern}")
        return
    for row in rows:
        tags = json.loads(row["tags"])
        tags = list(set(tags + new_tags))
        cur.execute("UPDATE ref_frames SET tags=? WHERE frame_id=?",
                    (json.dumps(tags), row["frame_id"]))
        print(f"  Tagged {Path(row['path']).name}: {tags}")
    conn.commit()


def mark_selected(conn: sqlite3.Connection, path_pattern: str, selected: bool = True):
    cur = conn.cursor()
    cur.execute(
        "UPDATE ref_frames SET selected=? WHERE path LIKE ?",
        (1 if selected else 0, f"%{path_pattern}%")
    )
    conn.commit()
    print(f"  Marked {cur.rowcount} frames selected={selected}")


def best_frames(conn: sqlite3.Connection, category: str, limit: int = 10) -> list:
    cur = conn.cursor()
    rows = cur.execute("""
        SELECT filename, act_category, file_size_kb, quality_tier, tags, timestamp_s, path
        FROM ref_frames
        WHERE act_category = ?
        ORDER BY file_size_kb DESC
        LIMIT ?
    """, (category, limit)).fetchall()
    return [dict(r) for r in rows]


def print_stats(conn: sqlite3.Connection):
    cur = conn.cursor()
    print("\n" + "="*70)
    print(f"{'Category':25s} {'Total':>6} {'High':>6} {'Medium':>6} {'Low':>5} {'Selected':>8}")
    print("-"*70)
    for row in cur.execute("""
        SELECT act_category,
               COUNT(*) as total,
               SUM(quality_tier='high') as high,
               SUM(quality_tier='medium') as med,
               SUM(quality_tier='low') as low,
               SUM(selected=1) as sel
        FROM ref_frames
        GROUP BY act_category
        ORDER BY total DESC
    """).fetchall():
        print(f"  {row[0]:23s} {row[1]:6d} {row[2]:6d} {row[3]:6d} {row[4]:5d} {row[5]:8d}")
    total = cur.execute("SELECT COUNT(*) FROM ref_frames").fetchone()[0]
    print(f"\n  {'TOTAL':23s} {total:6d}")
    print("="*70)


def link_wan_output(conn: sqlite3.Connection, frame_path: str, wan_video_path: str):
    from video_retired import refuse_video
    refuse_video()
    conn.execute(
        "UPDATE ref_frames SET wan_output=? WHERE path LIKE ?",
        (wan_video_path, f"%{frame_path}%")
    )
    conn.commit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build",    action="store_true")
    parser.add_argument("--stats",    action="store_true")
    parser.add_argument("--best",     metavar="CATEGORY")
    parser.add_argument("--tag",      nargs="+", metavar=("PATH", "TAG"))
    parser.add_argument("--select",   metavar="PATH")
    args = parser.parse_args()

    conn = connect()

    if args.build or not any([args.stats, args.best, args.tag, args.select]):
        print("Building index...")
        build_index(conn)
        print_stats(conn)

    if args.stats:
        print_stats(conn)

    if args.best:
        frames = best_frames(conn, args.best)
        print(f"\nTop frames for '{args.best}':")
        for f in frames:
            print(f"  {f['file_size_kb']:5d}KB  {f['quality_tier']:6s}  t={f['timestamp_s']:6.0f}s  {f['filename']}")

    if args.tag and len(args.tag) >= 2:
        add_tags(conn, args.tag[0], args.tag[1:])

    if args.select:
        mark_selected(conn, args.select)

    conn.close()


if __name__ == "__main__":
    main()
