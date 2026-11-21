"""
model_frame_linker.py — Links ref_frame records in scene_taxonomy.db to performer
records in models.db, based on performer name tokens extracted from filenames.

Usage:
    python model_frame_linker.py --run      # perform linking
    python model_frame_linker.py --stats    # show match counts
    python model_frame_linker.py --list "Alina Lopez"  # frames for a performer

Databases:
    scene_taxonomy.db: training_paths.SCENE_TAXONOMY_DB
    models.db:         D:/.000_AI/models.db
"""

import argparse
import logging
import re
import sqlite3
import sys
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths — D: drive literals are intentional; this is a Windows-only pipeline.
# ---------------------------------------------------------------------------
TAXONOMY_DB = SCENE_TAXONOMY_DB
MODELS_DB   = Path("D:/.000_AI/models.db")

# Minimum overlap length for a prefix match to be trusted
MIN_PREFIX_LEN = 8

# Category name for model identity tags in scene_taxonomy.db
MODEL_IDENTITY_CATEGORY = "model_identity"

# ---------------------------------------------------------------------------
# DDL
# ---------------------------------------------------------------------------
CREATE_FRAME_MODEL = """
CREATE TABLE IF NOT EXISTS frame_model (
    frame_id    INTEGER REFERENCES ref_frame(frame_id),
    model_id    INTEGER,
    model_name  TEXT,
    match_type  TEXT,     -- 'exact' | 'partial' | 'manual'
    confidence  REAL,
    PRIMARY KEY (frame_id, model_id)
);
"""

# ---------------------------------------------------------------------------
# Filename parsing
# ---------------------------------------------------------------------------
# EPORNER_COM_-__VIDEOID__TITLE_tTIMESTAMP.jpg
_EPORNER_PAT = re.compile(
    r"^EPORNER_COM_-__([A-Za-z0-9]+)__(.+?)_t\d+\.(jpg|png)$"
)
# XNXX_TITLE_tTIMESTAMP.jpg
_XNXX_PAT = re.compile(r"^XNXX_(.+?)_t\d+\.(jpg|png)$")


def _normalize(s: str) -> str:
    """Lowercase, replace spaces with underscores, strip trailing underscores."""
    return s.lower().replace(" ", "_").rstrip("_")


def extract_candidate_name(filename: str) -> tuple[str | None, str]:
    """
    Return (candidate_name_normalized, source_type).
    source_type: 'eporner' | 'xnxx' | 'unknown'
    candidate_name is None when no performer name can be inferred.
    """
    m = _EPORNER_PAT.match(filename)
    if m:
        raw_title = m.group(2)          # e.g. 'Alina_Lopez_', 'N_V_G__-_Dog'
        # Strip double-underscore artefacts before normalizing
        cleaned = raw_title.replace("__", "_").rstrip("_")
        return _normalize(cleaned), "eporner"

    m = _XNXX_PAT.match(filename)
    if m:
        return _normalize(m.group(1)), "xnxx"

    return None, "unknown"


# ---------------------------------------------------------------------------
# Model index (built once from models.db)
# ---------------------------------------------------------------------------
def build_model_index(models_db: Path) -> dict:
    """
    Returns {normalized_key: (model_id, model_name, key_type)} where
    key_type is 'slug' or 'alias'.
    """
    index: dict = {}
    conn = sqlite3.connect(str(models_db))
    c = conn.cursor()

    c.execute("SELECT model_id, model_name, model_slug FROM models")
    for model_id, model_name, slug in c.fetchall():
        norm_name = _normalize(model_name)
        index[norm_name] = (model_id, model_name, "name")
        if slug:
            norm_slug = slug.lower().rstrip("_")
            index[norm_slug] = (model_id, model_name, "slug")

    c.execute("SELECT model_id, alias_name FROM aliases")
    for model_id, alias_name in c.fetchall():
        # Get canonical name
        c2 = conn.cursor()
        c2.execute("SELECT model_name FROM models WHERE model_id = ?", (model_id,))
        row = c2.fetchone()
        canonical = row[0] if row else alias_name
        norm_alias = _normalize(alias_name)
        index[norm_alias] = (model_id, canonical, "alias")

    conn.close()
    return index


def match_model(candidate: str, index: dict) -> tuple[int | None, str | None, str, float]:
    """
    Returns (model_id, model_name, match_type, confidence).
    match_type: 'exact' | 'partial' | None
    """
    if not candidate or len(candidate) < 4:
        return None, None, "none", 0.0

    # 1. Exact match
    if candidate in index:
        mid, mname, _ = index[candidate]
        return mid, mname, "exact", 1.0

    # 2. Prefix match: candidate starts with a known slug (or slug starts with candidate)
    best_mid, best_name, best_conf = None, None, 0.0
    for key, (mid, mname, ktype) in index.items():
        overlap_len = min(len(candidate), len(key))
        if overlap_len < MIN_PREFIX_LEN:
            continue
        if candidate[:overlap_len] == key[:overlap_len]:
            conf = overlap_len / max(len(candidate), len(key))
            if conf > best_conf:
                best_conf = conf
                best_mid, best_name = mid, mname

    if best_mid is not None:
        return best_mid, best_name, "partial", round(best_conf, 3)

    return None, None, "none", 0.0


# ---------------------------------------------------------------------------
# Taxonomy helpers
# ---------------------------------------------------------------------------
def ensure_model_identity_category(conn: sqlite3.Connection) -> int:
    """Return category_id for 'model_identity', creating if absent."""
    c = conn.cursor()
    c.execute(
        "SELECT category_id FROM taxonomy_category WHERE name = ?",
        (MODEL_IDENTITY_CATEGORY,),
    )
    row = c.fetchone()
    if row:
        return row[0]
    c.execute(
        "INSERT INTO taxonomy_category (name, description) VALUES (?, ?)",
        (
            MODEL_IDENTITY_CATEGORY,
            "Performer identity — links frames to named models in models.db",
        ),
    )
    conn.commit()
    return c.lastrowid  # type: ignore[return-value]


def get_or_create_term(conn: sqlite3.Connection, category_id: int, term: str, description: str) -> int:
    """Return term_id for the given term, creating it if absent."""
    c = conn.cursor()
    c.execute(
        "SELECT term_id FROM taxonomy_term WHERE category_id = ? AND term = ?",
        (category_id, term),
    )
    row = c.fetchone()
    if row:
        return row[0]
    c.execute(
        "INSERT INTO taxonomy_term (category_id, term, description, priority) VALUES (?, ?, ?, ?)",
        (category_id, term, description, 0),
    )
    conn.commit()
    return c.lastrowid  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Per-video-group matching (avoids re-running matching logic per frame)
# ---------------------------------------------------------------------------
def group_frames_by_video(rows: list) -> dict:
    """
    rows: [(frame_id, filename, act_category), ...]
    Returns {(vid_key, candidate_name, source_type): [frame_id, ...]}
    where vid_key is the EPORNER video ID or the XNXX title prefix.
    """
    groups: dict = {}
    for frame_id, filename, act_category in rows:
        candidate, source_type = extract_candidate_name(filename)

        m = _EPORNER_PAT.match(filename)
        if m:
            vid_key = m.group(1)  # the 11-char video ID
        elif _XNXX_PAT.match(filename):
            vid_key = "XNXX"
        else:
            vid_key = "UNKNOWN"

        group_key = (vid_key, candidate, source_type)
        groups.setdefault(group_key, []).append(frame_id)
    return groups


# ---------------------------------------------------------------------------
# Main commands
# ---------------------------------------------------------------------------
def cmd_run() -> None:
    log.info("Opening scene_taxonomy.db: %s", TAXONOMY_DB)
    conn = sqlite3.connect(str(TAXONOMY_DB))
    conn.execute("PRAGMA journal_mode=WAL")

    # Create frame_model table
    conn.execute(CREATE_FRAME_MODEL)
    conn.commit()

    # Check if already populated
    existing = conn.execute("SELECT COUNT(*) FROM frame_model").fetchone()[0]
    if existing > 0:
        log.info("frame_model already has %d rows — truncating before re-run.", existing)
        conn.execute("DELETE FROM frame_model")
        conn.commit()

    # Build model index
    log.info("Building model index from %s", MODELS_DB)
    index = build_model_index(MODELS_DB)
    log.info("Model index size: %d keys (names + slugs + aliases)", len(index))

    # Load all ref_frames
    rows = conn.execute(
        "SELECT frame_id, filename, act_category FROM ref_frame ORDER BY filename"
    ).fetchall()
    log.info("ref_frame count: %d", len(rows))

    # Group by video and match
    groups = group_frames_by_video(rows)
    log.info("Distinct video groups: %d", len(groups))

    # Ensure model_identity category exists
    cat_id = ensure_model_identity_category(conn)

    insertions: list[tuple] = []
    tag_insertions: list[tuple] = []  # (frame_id, term_id, confidence)

    stats: dict = {"exact": 0, "partial": 0, "none": 0}
    matched_performers: dict = {}  # model_name -> frame count

    for (vid_key, candidate, source_type), frame_ids in sorted(groups.items()):
        mid, mname, match_type, conf = match_model(candidate or "", index)

        if match_type != "none":
            log.info(
                "  %s candidate=%r -> %s (model_id=%d, %r, conf=%.3f) [%d frames]",
                source_type,
                candidate,
                match_type,
                mid,
                mname,
                conf,
                len(frame_ids),
            )
            # Get or create taxonomy term for this performer
            term_str = f"model:{mname}"
            term_desc = f"Performer {mname!r} (model_id={mid})"
            term_id = get_or_create_term(conn, cat_id, term_str, term_desc)

            for fid in frame_ids:
                insertions.append((fid, mid, mname, match_type, conf))
                tag_insertions.append((fid, term_id, conf))

            stats[match_type] += len(frame_ids)
            matched_performers[mname] = matched_performers.get(mname, 0) + len(frame_ids)
        else:
            stats["none"] += len(frame_ids)
            log.debug("  %s candidate=%r -> no match", source_type, candidate)

    # Bulk insert frame_model
    conn.executemany(
        "INSERT OR IGNORE INTO frame_model (frame_id, model_id, model_name, match_type, confidence) "
        "VALUES (?, ?, ?, ?, ?)",
        insertions,
    )

    # Bulk insert frame_tag (ignore duplicates)
    conn.executemany(
        "INSERT OR IGNORE INTO frame_tag (frame_id, term_id, confidence, tagger) VALUES (?, ?, ?, 'model_frame_linker')",
        tag_insertions,
    )

    conn.commit()
    conn.close()

    log.info("Done. frame_model rows inserted: %d", len(insertions))
    log.info("  exact:   %d frames", stats["exact"])
    log.info("  partial: %d frames", stats["partial"])
    log.info("  no match: %d frames", stats["none"])
    log.info("Performers matched:")
    for mname, cnt in sorted(matched_performers.items(), key=lambda x: -x[1]):
        log.info("  %-30s  %d frames", mname, cnt)
    log.info("frame_tag rows inserted: %d", len(tag_insertions))


def cmd_stats() -> None:
    conn = sqlite3.connect(str(TAXONOMY_DB))

    # Check frame_model exists
    tbl = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='frame_model'"
    ).fetchone()
    if not tbl:
        print("frame_model table does not exist. Run --run first.")
        conn.close()
        return

    total = conn.execute("SELECT COUNT(*) FROM ref_frame").fetchone()[0]
    matched = conn.execute("SELECT COUNT(DISTINCT frame_id) FROM frame_model").fetchone()[0]
    print(f"\nTotal ref_frames : {total}")
    print(f"Matched frames   : {matched}")
    print(f"Unmatched frames : {total - matched}")
    print(f"Match rate       : {matched / total * 100:.1f}%")

    print("\n--- By match_type ---")
    for row in conn.execute(
        "SELECT match_type, COUNT(*) FROM frame_model GROUP BY match_type ORDER BY COUNT(*) DESC"
    ):
        print(f"  {row[0]:10}  {row[1]} frames")

    print("\n--- By performer ---")
    for row in conn.execute(
        "SELECT model_name, match_type, COUNT(*) FROM frame_model "
        "GROUP BY model_name, match_type ORDER BY COUNT(*) DESC"
    ):
        print(f"  {row[0]:30}  {row[1]:8}  {row[2]} frames")

    print("\n--- Matched frames by act_category ---")
    for row in conn.execute(
        "SELECT rf.act_category, fm.model_name, COUNT(*) "
        "FROM frame_model fm JOIN ref_frame rf USING (frame_id) "
        "GROUP BY rf.act_category, fm.model_name ORDER BY rf.act_category, COUNT(*) DESC"
    ):
        print(f"  {row[0]:25}  {row[1]:30}  {row[2]} frames")

    print("\n--- Name extraction failures (sample) ---")
    no_match = conn.execute(
        "SELECT filename, act_category FROM ref_frame "
        "WHERE frame_id NOT IN (SELECT DISTINCT frame_id FROM frame_model) "
        "AND (filename LIKE 'EPORNER%' OR filename LIKE 'XNXX%') "
        "GROUP BY substr(filename, 1, 40) LIMIT 20"
    ).fetchall()
    for row in no_match:
        print(f"  {row[0]:50}  [{row[1]}]")

    conn.close()


def cmd_list(model_name: str) -> None:
    conn = sqlite3.connect(str(TAXONOMY_DB))

    tbl = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='frame_model'"
    ).fetchone()
    if not tbl:
        print("frame_model table does not exist. Run --run first.")
        conn.close()
        return

    # Case-insensitive search
    rows = conn.execute(
        "SELECT fm.frame_id, fm.model_name, fm.match_type, fm.confidence, "
        "       rf.filename, rf.act_category, rf.path "
        "FROM frame_model fm JOIN ref_frame rf USING (frame_id) "
        "WHERE lower(fm.model_name) LIKE lower(?) "
        "ORDER BY rf.act_category, rf.filename",
        (f"%{model_name}%",),
    ).fetchall()

    if not rows:
        print(f"No frames found for model matching {model_name!r}")
        conn.close()
        return

    print(f"\nFrames for '{model_name}' ({len(rows)} total):\n")
    for frame_id, mname, match_type, conf, filename, act_cat, path in rows:
        print(f"  [{frame_id:5d}] {act_cat:20} {match_type:8} {conf:.2f}  {filename}")

    conn.close()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="Link ref_frame records to models.db performer records.")
    grp = parser.add_mutually_exclusive_group(required=True)
    grp.add_argument("--run",   action="store_true",  help="Run the linking pass")
    grp.add_argument("--stats", action="store_true",  help="Show match statistics")
    grp.add_argument("--list",  metavar="MODEL_NAME", help="List all frames for a performer")
    args = parser.parse_args()

    if not TAXONOMY_DB.exists():
        log.error("scene_taxonomy.db not found at %s", TAXONOMY_DB)
        sys.exit(1)
    if not MODELS_DB.exists():
        log.error("models.db not found at %s", MODELS_DB)
        sys.exit(1)

    if args.run:
        cmd_run()
    elif args.stats:
        cmd_stats()
    elif args.list:
        cmd_list(args.list)


if __name__ == "__main__":
    main()
