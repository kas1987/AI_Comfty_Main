"""
frame_curate.py — Scene-cluster deduplication and training candidate selection.

Problem: scene_extract.py pulls frames at regular intervals. Adjacent timestamps
from the same video are often the same camera angle/lighting/composition — training
on all of them teaches nothing new and wastes training compute.

Solution: temporal windowing + quality-ranked selection.
  1. Extract video ID from filename to group frames by source video
  2. Within each (video_id, act) group, create N-second windows
  3. Pick top K frames per window by total_score
  4. Mark selected frames as training_candidate=1, rest as 0

After VLM tagging, --diversity checks tag spread across candidates and flags
acts that are over-concentrated on one framing/expression — so you can pull in
targeted replacements before captioning.

Efficiency note: run this BEFORE --tag in future workflows so VLM only runs
on training_candidate=1 frames (~30-40% of total), not all extracted frames.

Usage:
    python frame_curate.py --stats                    # cluster overview, no changes
    python frame_curate.py --dry-run                  # show what would be selected
    python frame_curate.py --apply                    # write training_candidate flags
    python frame_curate.py --apply --act cumshot_facial
    python frame_curate.py --diversity                # tag spread report (needs VLM tags)
    python frame_curate.py --apply --window 45 --keep 3 --min-score 3.0
"""

import argparse
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB


DB_PATH = SCENE_TAXONOMY_DB

# Video ID pattern: extract from EPORNER_COM_-_<ID>_-_ or [<ID>] filenames
_VID_PAT = re.compile(r'(?:_-_|[\[\(])([A-Za-z0-9_\-]{6,15})(?:_-_|[\]\)])')


def extract_video_id(filename: str) -> str:
    """Extract source video ID from filename, or fall back to first 30 chars."""
    m = _VID_PAT.search(filename or "")
    return m.group(1) if m else (filename or "unknown")[:30]


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    # WAL mode: allows concurrent reads while VLM tagger writes
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    return conn


# ─── Clustering ───────────────────────────────────────────────────────────────

def build_clusters(
    conn: sqlite3.Connection,
    acts: list[str] | None,
    window_s: int,
    keep: int,
    min_score: float,
) -> dict[str, list[dict]]:
    """
    Returns per-act dict of cluster decisions.
    Each entry: {frame_id, video_id, timestamp_s, total_score, selected}
    """
    params = []
    where = f"AND fs.total_score >= {min_score}"
    if acts:
        placeholders = ",".join("?" * len(acts))
        where += f" AND f.act_category IN ({placeholders})"
        params = acts

    rows = conn.execute(f"""
        SELECT f.frame_id, f.filename, f.act_category, f.timestamp_s, fs.total_score
        FROM ref_frame f
        JOIN frame_score fs ON f.frame_id = fs.frame_id
        WHERE f.act_category NOT LIKE 'k3nk%'
          AND f.act_category != 'misc'
          {where}
        ORDER BY f.act_category, f.filename, f.timestamp_s
    """, params).fetchall()

    # Group by (act, video_id)
    groups: dict[tuple, list] = defaultdict(list)
    for r in rows:
        vid = extract_video_id(r["filename"])
        groups[(r["act_category"], vid)].append({
            "frame_id":   r["frame_id"],
            "video_id":   vid,
            "act":        r["act_category"],
            "timestamp_s": r["timestamp_s"],
            "total_score": r["total_score"],
            "selected":   False,
        })

    # Within each group: temporal windowing
    decisions: dict[str, list[dict]] = defaultdict(list)
    for (act, vid), frames in groups.items():
        frames.sort(key=lambda f: f["timestamp_s"] or 0)

        # Build windows: each frame gets assigned to a window bucket
        window_selections = []
        bucket: list = []
        bucket_start = frames[0]["timestamp_s"] or 0

        for fr in frames:
            ts = fr["timestamp_s"] or 0
            if ts - bucket_start > window_s and bucket:
                # Close window: pick top K by score
                top = sorted(bucket, key=lambda x: x["total_score"], reverse=True)[:keep]
                for f in top:
                    f["selected"] = True
                window_selections.extend(bucket)
                bucket = [fr]
                bucket_start = ts
            else:
                bucket.append(fr)

        # Close final bucket
        if bucket:
            top = sorted(bucket, key=lambda x: x["total_score"], reverse=True)[:keep]
            for f in top:
                f["selected"] = True
            window_selections.extend(bucket)

        decisions[act].extend(window_selections)

    return decisions


# ─── Commands ─────────────────────────────────────────────────────────────────

def cmd_stats(conn: sqlite3.Connection, acts: list[str] | None, window_s: int, keep: int, min_score: float):
    decisions = build_clusters(conn, acts, window_s, keep, min_score)

    print(f"\nCluster stats  window={window_s}s  keep={keep}/window  min_score={min_score}")
    print(f"\n{'Act':28}  {'Total':>6}  {'Selected':>9}  {'Excluded':>8}  {'Ratio':>6}  {'Videos':>7}")
    print("-" * 70)

    grand_total = grand_sel = 0
    for act in sorted(decisions):
        frames = decisions[act]
        total = len(frames)
        selected = sum(1 for f in frames if f["selected"])
        videos = len(set(f["video_id"] for f in frames))
        ratio = f"{selected/total*100:.0f}%" if total else "-"
        print(f"  {act:26}  {total:6d}  {selected:9d}  {total-selected:8d}  {ratio:>6}  {videos:7d}")
        grand_total += total
        grand_sel += selected

    ratio = f"{grand_sel/grand_total*100:.0f}%" if grand_total else "-"
    print(f"\n  {'TOTAL':26}  {grand_total:6d}  {grand_sel:9d}  {grand_total-grand_sel:8d}  {ratio:>6}")
    print(f"\n  VLM inference savings: tag {grand_sel} instead of {grand_total} = "
          f"{(grand_total-grand_sel)/grand_total*100:.0f}% fewer inference calls")


def cmd_dry_run(conn: sqlite3.Connection, acts: list[str] | None, window_s: int, keep: int, min_score: float):
    decisions = build_clusters(conn, acts, window_s, keep, min_score)
    for act in sorted(decisions):
        frames = decisions[act]
        selected = [f for f in frames if f["selected"]]
        print(f"\n[{act}] {len(selected)}/{len(frames)} selected")
        for f in selected[:5]:
            print(f"  frame_id={f['frame_id']}  ts={f['timestamp_s']:7.1f}s  score={f['total_score']:.2f}  vid={f['video_id']}")
        if len(selected) > 5:
            print(f"  ... and {len(selected)-5} more")


def cmd_apply(conn: sqlite3.Connection, acts: list[str] | None, window_s: int, keep: int, min_score: float, dry_run: bool):
    decisions = build_clusters(conn, acts, window_s, keep, min_score)

    all_frames = []
    for frames in decisions.values():
        all_frames.extend(frames)

    if dry_run:
        sel = sum(1 for f in all_frames if f["selected"])
        print(f"DRY RUN: would mark {sel} as training_candidate=1, "
              f"{len(all_frames)-sel} as training_candidate=0")
        return

    # First ensure training_candidate column exists
    cols = [c[1] for c in conn.execute("PRAGMA table_info(frame_score)").fetchall()]
    if "training_candidate" not in cols:
        conn.execute("ALTER TABLE frame_score ADD COLUMN training_candidate INTEGER DEFAULT NULL")
        conn.commit()
        print("  Added training_candidate column to frame_score")

    # Reset existing flags for affected acts (avoid stale 1s from prior run)
    if acts:
        for act in acts:
            conn.execute("""
                UPDATE frame_score SET training_candidate=NULL
                WHERE frame_id IN (SELECT frame_id FROM ref_frame WHERE act_category=?)
            """, (act,))
    else:
        conn.execute("UPDATE frame_score SET training_candidate=NULL "
                     "WHERE frame_id IN (SELECT frame_id FROM ref_frame "
                     "WHERE act_category NOT LIKE 'k3nk%' AND act_category != 'misc')")

    # Write new flags
    for f in all_frames:
        conn.execute(
            "UPDATE frame_score SET training_candidate=? WHERE frame_id=?",
            (1 if f["selected"] else 0, f["frame_id"]),
        )

    conn.commit()

    sel = sum(1 for f in all_frames if f["selected"])
    print(f"\nApplied: {sel} frames → training_candidate=1  |  "
          f"{len(all_frames)-sel} frames → training_candidate=0")
    print("  Verify with --stats or: python frame_curate.py --diversity")


def cmd_diversity(conn: sqlite3.Connection, acts: list[str] | None):
    """
    After VLM tagging: report tag spread across training_candidate=1 frames per act.
    Flags acts where any single tag dominates >60% of candidates — low prompt diversity.
    """
    params = []
    where = "AND fs.training_candidate = 1"
    if acts:
        placeholders = ",".join("?" * len(acts))
        where += f" AND f.act_category IN ({placeholders})"
        params = acts

    # Get VLM tags for all candidates
    rows = conn.execute(f"""
        SELECT f.act_category, tc.name as cat_name, tt.term, COUNT(*) as cnt,
               COUNT(*) * 1.0 / SUM(COUNT(*)) OVER (PARTITION BY f.act_category, tc.name) as pct
        FROM ref_frame f
        JOIN frame_score fs ON f.frame_id = fs.frame_id
        JOIN frame_tag ft ON f.frame_id = ft.frame_id
        JOIN taxonomy_term tt ON ft.term_id = tt.term_id
        JOIN taxonomy_category tc ON tt.category_id = tc.category_id
        WHERE ft.tagger = 'ollama_vlm'
          AND tc.name IN ('act_type','camera_interaction','expression','framing')
          {where}
        GROUP BY f.act_category, tc.name, tt.term
        ORDER BY f.act_category, tc.name, cnt DESC
    """, params).fetchall()

    if not rows:
        print("No VLM tags found on training candidates. Run --tag first, then --apply.")
        return

    current_act = current_cat = None
    warnings = []

    print(f"\nTag diversity report (training_candidate=1 frames only)\n")
    for r in rows:
        act, cat, term, cnt, pct = r["act_category"], r["cat_name"], r["term"], r["cnt"], r["pct"]
        if act != current_act:
            current_act = act
            current_cat = None
            print(f"\n[{act}]")
        if cat != current_cat:
            current_cat = cat
            print(f"  {cat}:")
        flag = " ⚠ LOW DIVERSITY" if pct > 0.60 else ""
        print(f"    {term:30}  {cnt:4d}  ({pct*100:4.0f}%){flag}")
        if pct > 0.60:
            warnings.append(f"{act}/{cat}/{term} = {pct*100:.0f}%")

    if warnings:
        print(f"\n⚠  Diversity warnings ({len(warnings)}):")
        for w in warnings:
            print(f"   {w}")
        print("\n  Recommendation: use frame_selector --tag-filter to pull in under-represented frames")
    else:
        print("\n  No diversity issues detected.")


# ─── Entry point ──────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="Scene-cluster deduplication and training candidate selection")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--stats",     action="store_true", help="Show cluster overview (no writes)")
    mode.add_argument("--dry-run",   action="store_true", help="Show selections without writing")
    mode.add_argument("--apply",     action="store_true", help="Write training_candidate flags to DB")
    mode.add_argument("--diversity", action="store_true", help="Tag spread report across candidates (needs VLM tags)")

    p.add_argument("--act",       metavar="ACT[,ACT]", help="Filter to specific act(s)")
    p.add_argument("--window",    type=int,   default=60,  help="Temporal window size in seconds (default: 60)")
    p.add_argument("--keep",      type=int,   default=2,   help="Max frames to keep per window (default: 2)")
    p.add_argument("--min-score", type=float, default=2.0, help="Minimum total_score to be a candidate (default: 2.0)")
    args = p.parse_args()

    if not DB_PATH.exists():
        print(f"ERROR: DB not found: {DB_PATH}", file=sys.stderr)
        sys.exit(1)

    conn = connect()
    acts = [a.strip() for a in args.act.split(",")] if args.act else None

    if args.stats:
        cmd_stats(conn, acts, args.window, args.keep, args.min_score)
    elif args.dry_run:
        cmd_dry_run(conn, acts, args.window, args.keep, args.min_score)
    elif args.apply:
        cmd_apply(conn, acts, args.window, args.keep, args.min_score, dry_run=False)
    elif args.diversity:
        cmd_diversity(conn, acts)

    conn.close()


if __name__ == "__main__":
    main()
