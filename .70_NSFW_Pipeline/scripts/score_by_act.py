"""
score_by_act.py — Assign baseline act-category scores to unscored frames in scene_taxonomy.db.

New frames extracted by scene_extract.py have score=0 because that pipeline does not write
frame_tag rows. This script bridges the gap: it assigns reasonable scores based purely on
act_category + file_size_kb proxy, populating two separate scoring columns:

  total_score    — Character LoRA optimized: camera_intimacy primary (face/identity visible)
  act_lora_score — Sex Act LoRA optimized: act_explicitness primary (act geometry clear)

DATA HIERARCHY (enforced):
  tag_derived > act_baseline
  Frames with frame_tag rows are NEVER overwritten unless --override-tags is explicitly set.
  score_source column tracks which source populated each frame's score.

frame_selector.py uses --mode character|act to select from the appropriate column.

Usage:
    python score_by_act.py                   # score unscored frames (total_score=0)
    python score_by_act.py --force           # re-score untagged frames even if score > 0
    python score_by_act.py --override-tags   # also overwrite tag-derived scores (DANGER)
    python score_by_act.py --acts anal,pov   # specific acts only
    python score_by_act.py --dry-run         # show counts only, no writes
    python score_by_act.py --stats           # show per-act score breakdown and exit
"""

import argparse
import re
import sqlite3
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB


DB_PATH = SCENE_TAXONOMY_DB

# Act baseline scores: (camera_intimacy, act_explicitness, expression_score)
# Camera intimacy: how likely a frame from this act shows face + eye contact
# Act explicitness: how explicit the act is (0-10)
# Expression: typical expression quality in this act type
# IQ comes from file_size_kb proxy below
ACT_BASELINES: dict[str, tuple[float, float, float]] = {
    "cumwalk":         (7.5, 8.0, 7.0),   # walking toward camera, covered, smiling
    "cumshot_facial":  (7.5, 9.0, 7.0),   # high cam contact + peak act
    "blowbang_bukkake":(5.0, 9.0, 5.0),   # variable cam depending on angle
    "pov":             (6.0, 7.0, 5.0),   # POV = toward camera by definition
    "cowgirl":         (5.0, 7.5, 5.0),   # face visible, looking up or at camera
    "blonde_natural":  (5.5, 4.0, 5.0),   # solo/selfie aesthetic
    "blowjob":         (4.5, 7.5, 5.0),   # some camera contact, varies
    "onlyfans":        (4.0, 5.0, 4.0),   # mixed content
    "step_scenario":   (3.5, 6.0, 4.0),   # story-driven, mixed angles
    "gangbang":        (3.5, 8.5, 4.0),   # multi-person, cam often blocked
    "goon":            (4.0, 7.0, 4.0),   # compilation, mixed
    "anal":            (2.5, 8.5, 3.0),   # typically doggy/from behind
    "doggy":           (2.5, 6.5, 2.5),   # rear angle, minimal face
}


_RES_PAT = re.compile(r'(?:_|^)(4[Kk]|2160|1440|1080|720)(?:_|p|\b)')


def resolution_tier(filename: str) -> float:
    """Extract resolution tier from filename tokens: 2160/4K→1.0, 1440→0.9, 1080→0.75, else→0.6."""
    m = _RES_PAT.search(filename or "")
    if not m:
        return 0.6
    tok = m.group(1).upper()
    if tok in ("4K", "2160"):
        return 1.0
    if tok == "1440":
        return 0.9
    if tok == "1080":
        return 0.75
    return 0.6  # 720 or unrecognized


def performer_signal(frame_id: int, conn: sqlite3.Connection) -> float:
    """Confidence signal from frame_model: exact match→1.0, partial→0.85, none→0.7."""
    row = conn.execute(
        "SELECT MAX(confidence) FROM frame_model WHERE frame_id=?", (frame_id,)
    ).fetchone()
    if row is None or row[0] is None:
        return 0.7
    conf = row[0]
    if conf >= 0.9:
        return 1.0
    if conf >= 0.7:
        return 0.85
    return 0.7


def iq_score(size_kb: int | None, filename: str, frame_id: int, conn: sqlite3.Connection) -> float:
    """Three-tier IQ: file size proxy × resolution tier × performer signal."""
    base = iq_from_size(size_kb)
    res  = resolution_tier(filename)
    perf = performer_signal(frame_id, conn)
    return round(base * res * perf, 2)


def iq_from_size(size_kb: int | None) -> float:
    """file_size_kb → image_quality score (larger JPEG = better detail)."""
    if size_kb is None:
        return 5.0
    if size_kb < 50:
        return 3.0
    if size_kb < 100:
        return 4.0
    if size_kb < 200:
        return 5.0
    if size_kb < 400:
        return 6.0
    if size_kb < 700:
        return 7.0
    return 8.0


def compute_character_score(cam: float, act: float, expr: float, iq: float) -> float:
    """Character LoRA: camera intimacy primary — face/identity must be visible."""
    return round((cam * 0.45) + (act * 0.25) + (expr * 0.20) + (iq * 0.10), 2)


def compute_act_lora_score(cam: float, act: float, expr: float, iq: float) -> float:
    """Sex Act LoRA: act explicitness primary — act geometry/clarity is what the model learns."""
    return round((act * 0.50) + (iq * 0.20) + (cam * 0.15) + (expr * 0.15), 2)


def get_tagged_frame_ids(conn: sqlite3.Connection) -> set[int]:
    """Return set of frame_ids that have at least one frame_tag row (tag-derived scores)."""
    rows = conn.execute("SELECT DISTINCT frame_id FROM frame_tag").fetchall()
    return {r[0] for r in rows}


def score_frames(
    conn: sqlite3.Connection,
    filter_acts: set[str] | None,
    force: bool,
    override_tags: bool,
    dry_run: bool,
) -> dict[str, dict]:
    cur = conn.cursor()

    # Build WHERE clause
    where_clauses = []
    if not force:
        where_clauses.append("fs.total_score = 0")
    if filter_acts:
        placeholders = ",".join("?" * len(filter_acts))
        where_clauses.append(f"f.act_category IN ({placeholders})")

    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
    params = list(filter_acts) if filter_acts else []

    rows = cur.execute(f"""
        SELECT f.frame_id, f.act_category, f.file_size_kb, fs.total_score, f.filename
        FROM ref_frame f
        JOIN frame_score fs ON f.frame_id = fs.frame_id
        {where_sql}
        ORDER BY f.act_category, f.frame_id
    """, params).fetchall()

    # Load tagged frame IDs to enforce data hierarchy
    tagged_ids = get_tagged_frame_ids(conn) if not override_tags else set()

    counts: dict[str, dict] = {}
    updates: list[tuple] = []
    skipped_tagged = 0

    for frame_id, act_cat, size_kb, cur_score, filename in rows:
        act_key = act_cat or "unknown"

        # Enforce data hierarchy: tag-derived scores win over act baselines
        if frame_id in tagged_ids:
            skipped_tagged += 1
            counts.setdefault(act_key, {"scored": 0, "skipped_tagged": 0})
            counts[act_key]["skipped_tagged"] = counts[act_key].get("skipped_tagged", 0) + 1
            continue

        baselines = ACT_BASELINES.get(act_cat or "")
        if baselines is None:
            baselines = (3.0, 5.0, 3.0)

        cam, act_ex, expr = baselines
        iq = iq_score(size_kb, filename or "", frame_id, conn)
        char_score = compute_character_score(cam, act_ex, expr, iq)
        act_score  = compute_act_lora_score(cam, act_ex, expr, iq)

        updates.append((cam, act_ex, expr, iq, char_score, act_score, "act_baseline", frame_id))
        counts.setdefault(act_key, {"scored": 0, "skipped_tagged": 0})
        counts[act_key]["scored"] = counts[act_key].get("scored", 0) + 1

    if not dry_run and updates:
        cur.executemany("""
            UPDATE frame_score
            SET camera_intimacy=?, act_explicitness=?, expression_score=?,
                image_quality=?, total_score=?, act_lora_score=?,
                score_source=?, scored_at=datetime('now')
            WHERE frame_id=?
        """, updates)
        conn.commit()

    return counts, skipped_tagged


def cmd_stats(conn: sqlite3.Connection):
    print(f"\n{'Act':28}  {'Frames':>7}  {'Tagged':>7}  {'Source':>12}  "
          f"{'Avg Char':>9}  {'Avg Act':>8}  {'Max Char':>9}  {'Max Act':>8}")
    print("-" * 105)
    for row in conn.execute("""
        SELECT
            f.act_category,
            COUNT(*) total,
            SUM(CASE WHEN EXISTS(SELECT 1 FROM frame_tag ft WHERE ft.frame_id=f.frame_id) THEN 1 ELSE 0 END) tagged,
            fs.score_source,
            ROUND(AVG(CASE WHEN fs.total_score > 0 THEN fs.total_score END), 2) avg_char,
            ROUND(AVG(CASE WHEN fs.act_lora_score > 0 THEN fs.act_lora_score END), 2) avg_act,
            ROUND(MAX(fs.total_score), 2) max_char,
            ROUND(MAX(fs.act_lora_score), 2) max_act
        FROM ref_frame f
        JOIN frame_score fs ON f.frame_id = fs.frame_id
        GROUP BY f.act_category
        ORDER BY total DESC
    """).fetchall():
        act, total, tagged, src, avg_c, avg_a, max_c, max_a = row
        src_label = (src or "mixed")[:12]
        print(f"  {(act or 'unknown'):26}  {total:7d}  {tagged or 0:7d}  {src_label:>12}  "
              f"{avg_c or 0:9.2f}  {avg_a or 0:8.2f}  {max_c or 0:9.2f}  {max_a or 0:8.2f}")


def main():
    p = argparse.ArgumentParser(description="Assign act-baseline scores to unscored scene_taxonomy.db frames")
    p.add_argument("--force",         action="store_true", help="Re-score untagged frames even if score > 0")
    p.add_argument("--override-tags", action="store_true", help="DANGER: also overwrite tag-derived scores")
    p.add_argument("--acts",          metavar="ACT,...",   help="Comma-separated act categories to process")
    p.add_argument("--dry-run",       action="store_true", help="Show counts only, no DB writes")
    p.add_argument("--stats",         action="store_true", help="Show per-act scoring breakdown and exit")
    p.add_argument("--db",            metavar="PATH",      default=str(DB_PATH))
    args = p.parse_args()

    db = Path(args.db)
    if not db.exists():
        print(f"ERROR: DB not found: {db}")
        return

    conn = sqlite3.connect(str(db))

    if args.stats:
        cmd_stats(conn)
        conn.close()
        return

    filter_acts = {a.strip() for a in args.acts.split(",")} if args.acts else None

    mode_parts = []
    if args.dry_run:       mode_parts.append("DRY RUN")
    if args.force:         mode_parts.append("force")
    if args.override_tags: mode_parts.append("OVERRIDE-TAGS")
    if not mode_parts:     mode_parts.append("unscored only")
    mode = " | ".join(mode_parts)

    print(f"\nscore_by_act  [{mode}]  db={db.name}")
    if filter_acts:
        print(f"  Acts filter: {sorted(filter_acts)}")
    if args.override_tags:
        print("  WARNING: --override-tags will overwrite tag-derived scores")

    counts, skipped_tagged = score_frames(conn, filter_acts, args.force, args.override_tags, args.dry_run)
    conn.close()

    if not counts and skipped_tagged == 0:
        print("  No frames matched criteria.")
        return

    total_scored   = sum(v.get("scored", 0) for v in counts.values())
    total_skipped  = sum(v.get("skipped_tagged", 0) for v in counts.values())

    print(f"\n  {'Act':26}  {'Scored':>7}  {'Skipped(tagged)':>16}")
    print(f"  {'-'*53}")
    for act in sorted(counts):
        s = counts[act].get("scored", 0)
        sk = counts[act].get("skipped_tagged", 0)
        print(f"  {act:26}  {s:7d}  {sk:16d}")
    print(f"\n  {'TOTAL':26}  {total_scored:7d}  {total_skipped:16d}")
    print(f"\n  {'would be ' if args.dry_run else ''}scored: {total_scored}  "
          f"protected (tagged): {total_skipped}")

    if args.dry_run:
        print("\n  Run without --dry-run to apply.")
    else:
        print("\n  Done. Verify with --stats.")

    if not args.dry_run and not args.override_tags and total_skipped > 0:
        print(f"\n  NOTE: {total_skipped} tagged frames kept their tag-derived scores (data hierarchy enforced).")
        print("  Use --override-tags to overwrite them (not recommended).")

    # Score range preview for processed acts
    acted = sorted(set(a for a in counts if counts[a].get("scored", 0) > 0) & set(ACT_BASELINES.keys()))
    if acted:
        print("\n  Act baseline scores applied:")
        print(f"  {'Act':26}  {'Cam':>5}  {'ActEx':>6}  {'Expr':>5}  CharScore(est)  ActScore(est)")
        for act in acted:
            cam, aex, expr = ACT_BASELINES[act]
            iq_lo = iq_from_size(100)
            iq_hi = iq_from_size(500)
            char_lo = compute_character_score(cam, aex, expr, iq_lo)
            char_hi = compute_character_score(cam, aex, expr, iq_hi)
            act_lo  = compute_act_lora_score(cam, aex, expr, iq_lo)
            act_hi  = compute_act_lora_score(cam, aex, expr, iq_hi)
            print(f"  {act:26}  {cam:5.1f}  {aex:6.1f}  {expr:5.1f}  "
                  f"{char_lo:.2f}–{char_hi:.2f}       {act_lo:.2f}–{act_hi:.2f}")


if __name__ == "__main__":
    main()
