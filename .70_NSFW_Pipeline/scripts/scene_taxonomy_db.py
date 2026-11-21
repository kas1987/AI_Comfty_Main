"""
Scene Taxonomy Database — scene_taxonomy.db
Primary axis: camera intimacy score (direct eye contact + intimate act)
Run: python scene_taxonomy_db.py --build     # index all frames
     python scene_taxonomy_db.py --stats     # summary
     python scene_taxonomy_db.py --top <n>   # top N by camera_intimacy
     python scene_taxonomy_db.py --tag <path_fragment> <term> [<term>...]
     python scene_taxonomy_db.py --score <path_fragment> --camera <0-10> --act <0-10> --quality <0-10>
"""
import argparse, sqlite3, json
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB
from reference_media_paths import ACT_REFERENCES, K3NK_REFERENCES


DB_PATH   = SCENE_TAXONOMY_DB
SRC_ROOT  = ACT_REFERENCES
K3NK_ROOT = K3NK_REFERENCES

# ─────────────────────────────────────────────────────────────────────────────
# TAXONOMY DEFINITION
# ─────────────────────────────────────────────────────────────────────────────

TAXONOMY = {
    "camera_interaction": {
        "description": "How the subject relates to the camera lens",
        "terms": [
            ("direct_eye_contact",     "Subject's eyes locked on camera lens",                  10),
            ("looking_at_camera",      "Face oriented toward camera, not direct lock",           7),
            ("cum_face_camera_look",   "Cum on face while looking at/toward camera",             9),
            ("laughing_at_camera",     "Laughing/smiling directly at camera",                    8),
            ("pov_implied",            "POV angle — camera is the viewer",                       6),
            ("looking_away",           "Subject not facing camera",                              1),
            ("eyes_closed",            "Eyes closed (orgasm/pleasure moment)",                   4),
            ("face_not_visible",       "Camera angle hides face",                               0),
        ]
    },
    "act_type": {
        "description": "Primary sexual act visible in the frame",
        "terms": [
            ("cowgirl_riding",         "Woman on top, riding cock, penetration visible",         8),
            ("reverse_cowgirl",        "Reverse cowgirl, penetration from behind visible",       7),
            ("blowjob",                "Blowjob / fellatio",                                     7),
            ("facial_cumshot",         "Cum on face, mid-shot or after",                         9),
            ("facial_incoming",        "Cocks aimed at face, cum about to land",                10),
            ("blowbang",               "Multiple cocks aimed at face/mouth",                    10),
            ("doggy_style",            "Doggy position, penetration from behind",                7),
            ("missionary",             "Missionary, penetration visible",                        7),
            ("anal_penetration",       "Anal penetration visible",                               8),
            ("double_penetration",     "Double penetration (vaginal + anal)",                   9),
            ("double_anal",            "Two cocks in anus simultaneously",                       9),
            ("piledriver",             "Piledriver position",                                    8),
            ("nude_posed",             "Nude but no visible act",                                3),
            ("clothed",                "Clothed/implied content only",                           1),
        ]
    },
    "expression": {
        "description": "Subject's facial expression/mood",
        "terms": [
            ("laughing_joyful",        "Laughing, clearly enjoying",                            9),
            ("smiling_happy",          "Smiling, positive expression",                           8),
            ("moaning_pleasure",       "Mouth open, moaning expression",                         7),
            ("orgasm_face",            "Intense pleasure/orgasm expression",                     9),
            ("surprised_shocked",      "Surprised/shocked expression",                           6),
            ("neutral",                "Neutral expression",                                     3),
            ("sultry_seductive",       "Seductive/bedroom eyes",                                 7),
        ]
    },
    "framing": {
        "description": "Shot composition and framing",
        "terms": [
            ("close_up_face",          "Face fills most of frame",                               8),
            ("medium_shot_waist_up",   "Waist-up framing",                                       6),
            ("full_body",              "Full body visible",                                      4),
            ("pov_angle",              "Camera positioned as viewer/participant",                 7),
            ("overhead_angle",         "Camera looking down at subject",                         5),
            ("side_angle",             "Profile/side view",                                      4),
        ]
    },
    "scene_context": {
        "description": "Scene setting and participant count",
        "terms": [
            ("solo_woman",             "Woman alone",                                            3),
            ("one_on_one",             "Single man and woman",                                   5),
            ("gangbang_3plus",         "3+ men with one woman",                                  8),
            ("blowbang_multi",         "Multiple men, oral focus",                               9),
            ("studio_pornshoot",       "Professional studio lighting/setting",                   6),
            ("natural_lighting",       "Natural or ambient lighting",                            5),
            ("dark_low_light",         "Dark/underlit scene",                                    1),
            ("porn_studio_shoot",      "Full production porn studio: crew, set, lighting",        7),
            ("beach_outdoor_shoot",    "Beach or outdoor natural-light shoot",                    6),
            ("public_bukakke",         "Public/semi-public setting, multi-man ejaculation",       9),
            ("cum_walk",               "Subject walking in public while visibly covered in cum",  10),
            ("large_group_20plus",     "20 or more men — cumshot competition scale",               9),
            ("cum_competition",        "Structured cumshot competition — she grades the shooters",  9),
        ]
    },
    "cum_geometry": {
        "description": "Ejaculate state, trajectory, and landing zone",
        "terms": [
            # Trajectory / in-flight
            ("cum_in_air",             "Visible cum arc/stream mid-flight, not yet landed",      10),
            ("cum_spray_wide",         "Spray pattern, wide distribution across face/chest",      8),
            ("cum_stream_thick",       "Thick continuous stream in flight or landing",             9),
            ("cock_aimed_face",        "Cock(s) aimed directly at face, pre-ejaculation",         8),
            ("multi_load_simultaneous","Two or more simultaneous ejaculations",                   10),
            # Impact / landing
            ("cum_landing",            "Cum visibly hitting/landing on skin, impact moment",      9),
            ("cum_on_face",            "Cum landed on face: cheeks, forehead, nose",              9),
            ("cum_in_mouth",           "Cum inside open mouth or mouth-catch",                    9),
            ("cum_on_chin",            "Cum dripping from chin / under-chin",                     8),
            ("cum_on_breasts",         "Cum on chest or breasts",                                 7),
            ("cum_on_hair",            "Cum in or on hair",                                       6),
            ("cum_on_tongue",          "Cum visibly on extended tongue",                          9),
            # Aftermath / state
            ("cum_drip",               "Cum dripping or running down skin",                       8),
            ("cum_pooled",             "Cum accumulated/pooled on surface (aftermath)",            7),
            ("cum_smeared",            "Cum smeared or spread across skin",                       6),
            ("covered_heavy",          "Heavily covered — face/body with large volume",           9),
        ]
    },
    "image_quality": {
        "description": "Technical quality of the frame",
        "terms": [
            ("sharp_in_focus",         "Sharp, in-focus frame",                                  9),
            ("slight_motion_blur",     "Minor motion blur but usable",                           6),
            ("heavy_motion_blur",      "Heavy motion blur, unclear",                             2),
            ("low_resolution",         "Low resolution or artifact-heavy",                       1),
            ("high_resolution",        "High resolution, clean",                                10),
            ("mid_transition",         "Caught between scenes (transition frame)",               1),
        ]
    },
}

# Camera intimacy score formula weights
CAMERA_INTIMACY_WEIGHTS = {
    # camera_interaction terms → weight in 0-10 score
    "direct_eye_contact":    1.0,
    "cum_face_camera_look":  0.9,
    "laughing_at_camera":    0.8,
    "looking_at_camera":     0.7,
    "pov_implied":           0.6,
    "eyes_closed":           0.4,
    "pov_angle":             0.5,
    "close_up_face":         0.3,
    "facial_incoming":       0.3,
    "facial_cumshot":        0.2,
    "laughing_joyful":       0.2,
    "smiling_happy":         0.2,
    "orgasm_face":           0.2,
    # cum_geometry high-signal terms
    "cum_in_air":            0.4,
    "multi_load_simultaneous": 0.5,
    "cum_landing":           0.35,
    "cum_on_face":           0.3,
    "cum_in_mouth":          0.35,
    "cum_on_tongue":         0.35,
    "cock_aimed_face":       0.3,
    "cum_stream_thick":      0.25,
    "covered_heavy":         0.3,
    "cum_drip":              0.15,
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS taxonomy_category (
    category_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT UNIQUE NOT NULL,
    description   TEXT
);

CREATE TABLE IF NOT EXISTS taxonomy_term (
    term_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id   INTEGER NOT NULL REFERENCES taxonomy_category(category_id),
    term          TEXT NOT NULL,
    description   TEXT,
    priority      INTEGER DEFAULT 0,
    UNIQUE(category_id, term)
);

CREATE TABLE IF NOT EXISTS ref_frame (
    frame_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    path          TEXT UNIQUE NOT NULL,
    filename      TEXT NOT NULL,
    source_video  TEXT,
    act_category  TEXT,
    timestamp_s   REAL,
    file_size_kb  INTEGER,
    width         INTEGER,
    height        INTEGER,
    indexed_at    TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS frame_tag (
    frame_id      INTEGER NOT NULL REFERENCES ref_frame(frame_id),
    term_id       INTEGER NOT NULL REFERENCES taxonomy_term(term_id),
    confidence    REAL    DEFAULT 1.0,
    tagger        TEXT    DEFAULT 'manual',
    tagged_at     TEXT    DEFAULT (datetime('now')),
    PRIMARY KEY (frame_id, term_id)
);

CREATE TABLE IF NOT EXISTS frame_score (
    frame_id          INTEGER PRIMARY KEY REFERENCES ref_frame(frame_id),
    camera_intimacy   REAL DEFAULT 0,   -- PRIMARY: 0-10, eye contact + intimate act
    act_explicitness  REAL DEFAULT 0,   -- how explicit the act is
    expression_score  REAL DEFAULT 0,   -- quality of expression
    image_quality     REAL DEFAULT 0,   -- technical quality
    total_score       REAL DEFAULT 0,   -- weighted composite
    scored_at         TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS training_job (
    job_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    job_name    TEXT UNIQUE NOT NULL,
    act         TEXT,
    performer   TEXT,
    model_type  TEXT,
    lora_mode   TEXT,
    frame_count INTEGER,
    created_at  TEXT DEFAULT (datetime('now')),
    job_dir     TEXT
);

CREATE TABLE IF NOT EXISTS job_frame (
    job_id    INTEGER NOT NULL REFERENCES training_job(job_id),
    frame_id  INTEGER NOT NULL REFERENCES ref_frame(frame_id),
    PRIMARY KEY (job_id, frame_id)
);

CREATE INDEX IF NOT EXISTS idx_frame_act       ON ref_frame(act_category);
CREATE INDEX IF NOT EXISTS idx_tag_frame       ON frame_tag(frame_id);
CREATE INDEX IF NOT EXISTS idx_tag_term        ON frame_tag(term_id);
CREATE INDEX IF NOT EXISTS idx_score_cam       ON frame_score(camera_intimacy DESC);
CREATE INDEX IF NOT EXISTS idx_score_tot       ON frame_score(total_score DESC);
CREATE INDEX IF NOT EXISTS idx_job_frame_frame ON job_frame(frame_id);

CREATE TABLE IF NOT EXISTS frame_caption (
    frame_id    INTEGER PRIMARY KEY REFERENCES ref_frame(frame_id),
    caption     TEXT NOT NULL,
    caption_src TEXT DEFAULT 'ollama_vlm',
    model       TEXT,
    created_at  TEXT DEFAULT (datetime('now'))
);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def seed_taxonomy(conn: sqlite3.Connection):
    cur = conn.cursor()
    for cat_name, cat_data in TAXONOMY.items():
        cur.execute(
            "INSERT OR IGNORE INTO taxonomy_category (name, description) VALUES (?,?)",
            (cat_name, cat_data["description"])
        )
        cat_id = cur.execute(
            "SELECT category_id FROM taxonomy_category WHERE name=?", (cat_name,)
        ).fetchone()[0]
        for term, desc, priority in cat_data["terms"]:
            cur.execute(
                "INSERT OR IGNORE INTO taxonomy_term (category_id, term, description, priority) VALUES (?,?,?,?)",
                (cat_id, term, desc, priority)
            )
    conn.commit()


def index_frames(conn: sqlite3.Connection):
    cur = conn.cursor()
    inserted = 0

    sources = [
        (SRC_ROOT, "downloads"),
        (K3NK_ROOT, "k3nk"),
    ]

    for root, source_type in sources:
        if not root.exists():
            continue
        for category_dir in sorted(root.iterdir()):
            if not category_dir.is_dir():
                continue
            category = f"{source_type}_{category_dir.name}" if source_type == "k3nk" else category_dir.name
            for frame in sorted(category_dir.glob("*.jpg")) + sorted(category_dir.glob("*.png")):
                size_kb = frame.stat().st_size // 1024
                import re
                ts_match = re.search(r'_t(\d+)', frame.stem)
                ts = float(ts_match.group(1)) if ts_match else None
                try:
                    cur.execute(
                        "INSERT OR IGNORE INTO ref_frame (path, filename, source_video, act_category, timestamp_s, file_size_kb) VALUES (?,?,?,?,?,?)",
                        (str(frame), frame.name, category_dir.name, category, ts, size_kb)
                    )
                    fid = cur.lastrowid
                    if fid:
                        # Initialize empty score row
                        cur.execute("INSERT OR IGNORE INTO frame_score (frame_id) VALUES (?)", (fid,))
                        inserted += 1
                except Exception:
                    pass

    conn.commit()
    print(f"  Indexed {inserted} new frames")


def get_term_id(conn, term_name: str) -> int | None:
    row = conn.execute("SELECT term_id FROM taxonomy_term WHERE term=?", (term_name,)).fetchone()
    return row[0] if row else None


def tag_frame(conn: sqlite3.Connection, path_fragment: str, terms: list[str], tagger: str = "manual"):
    cur = conn.cursor()
    frames = cur.execute(
        "SELECT frame_id, path FROM ref_frame WHERE path LIKE ?",
        (f"%{path_fragment}%",)
    ).fetchall()
    if not frames:
        print(f"  No frames matching: {path_fragment}")
        return

    for frame in frames:
        fid = frame["frame_id"]
        for term in terms:
            tid = get_term_id(conn, term)
            if not tid:
                print(f"  Unknown term: {term}")
                continue
            cur.execute(
                "INSERT OR REPLACE INTO frame_tag (frame_id, term_id, tagger) VALUES (?,?,?)",
                (fid, tid, tagger)
            )
        # Recompute score
        recompute_score(conn, fid)
        print(f"  Tagged {Path(frame['path']).name}: {terms}")

    conn.commit()


def recompute_score(conn: sqlite3.Connection, frame_id: int):
    """Compute camera_intimacy and other scores from current tags."""
    cur = conn.cursor()
    tags = [r[0] for r in cur.execute("""
        SELECT tt.term FROM frame_tag ft
        JOIN taxonomy_term tt ON ft.term_id = tt.term_id
        WHERE ft.frame_id = ?
    """, (frame_id,)).fetchall()]

    camera_score = sum(CAMERA_INTIMACY_WEIGHTS.get(t, 0) for t in tags) * 2
    camera_score = min(camera_score, 10.0)

    def term_priority_map(cat: str) -> dict:
        return {t: p for t, _, p in TAXONOMY[cat]["terms"]}

    act_map  = term_priority_map("act_type")
    cum_map  = term_priority_map("cum_geometry")
    expr_map = term_priority_map("expression")
    iq_map   = term_priority_map("image_quality")

    act_terms  = {t for t in tags if t in act_map}
    cum_terms  = {t for t in tags if t in cum_map}
    expr_terms = {t for t in tags if t in expr_map}
    iq_terms   = {t for t in tags if t in iq_map}

    act_score_base = max((act_map[t] for t in act_terms), default=0)
    cum_bonus      = min(sum(cum_map[t] for t in cum_terms) / 3, 10)  # avg top-3 cum terms
    act_score      = min((act_score_base + cum_bonus) / 2, 10)
    expr_score     = max((expr_map[t] for t in expr_terms), default=0)
    iq_score       = max((iq_map[t]   for t in iq_terms),   default=5)

    # Weighted total: camera intimacy is primary
    total = (camera_score * 0.45) + (act_score * 0.25) + (expr_score * 0.20) + (iq_score * 0.10)

    # UPDATE preserves act_lora_score / score_source added by score_by_act.py
    updated = cur.execute("""
        UPDATE frame_score
        SET camera_intimacy=?, act_explicitness=?, expression_score=?, image_quality=?, total_score=?
        WHERE frame_id=?
    """, (round(camera_score, 2), round(act_score, 2),
          round(expr_score, 2), round(iq_score, 2), round(total, 2), frame_id)).rowcount
    if not updated:
        cur.execute("""
            INSERT INTO frame_score
            (frame_id, camera_intimacy, act_explicitness, expression_score, image_quality, total_score)
            VALUES (?,?,?,?,?,?)
        """, (frame_id, round(camera_score, 2), round(act_score, 2),
              round(expr_score, 2), round(iq_score, 2), round(total, 2)))


def print_stats(conn: sqlite3.Connection):
    print("\n" + "="*75)
    print(f"{'Category':30s} {'Frames':>7} {'Tagged':>7} {'Avg Score':>10} {'Top Score':>10}")
    print("-"*75)
    for row in conn.execute("""
        SELECT f.act_category,
               COUNT(DISTINCT f.frame_id) total,
               COUNT(DISTINCT ft.frame_id) tagged,
               ROUND(AVG(fs.total_score),1) avg_score,
               ROUND(MAX(fs.total_score),1) top_score
        FROM ref_frame f
        LEFT JOIN frame_tag ft ON f.frame_id = ft.frame_id
        LEFT JOIN frame_score fs ON f.frame_id = fs.frame_id
        GROUP BY f.act_category
        ORDER BY total DESC
    """).fetchall():
        print(f"  {(row[0] or 'unknown'):28s} {row[1]:7d} {row[2] or 0:7d} {row[3] or 0:10.1f} {row[4] or 0:10.1f}")
    total = conn.execute("SELECT COUNT(*) FROM ref_frame").fetchone()[0]
    tagged = conn.execute("SELECT COUNT(DISTINCT frame_id) FROM frame_tag").fetchone()[0]
    print(f"\n  {'TOTAL':28s} {total:7d} {tagged:7d}")
    print("="*75)

    # Show top terms used
    print("\nTop taxonomy terms in use:")
    for row in conn.execute("""
        SELECT tt.term, tc.name, COUNT(*) n
        FROM frame_tag ft
        JOIN taxonomy_term tt ON ft.term_id = tt.term_id
        JOIN taxonomy_category tc ON tt.category_id = tc.category_id
        GROUP BY tt.term_id ORDER BY n DESC LIMIT 15
    """).fetchall():
        print(f"  {row[1]:22s}  {row[0]:30s}  {row[2]} frames")


def top_frames(conn: sqlite3.Connection, n: int = 20, category: str = None):
    where = f"WHERE f.act_category = '{category}'" if category else ""
    print(f"\nTop {n} frames by camera_intimacy{'  [' + category + ']' if category else ''}:")
    print(f"{'Score':>6} {'CamI':>5} {'Act':>5} {'Category':20s} {'Filename'}")
    print("-"*80)
    for row in conn.execute(f"""
        SELECT fs.total_score, fs.camera_intimacy, fs.act_explicitness,
               f.act_category, f.filename, f.path, f.file_size_kb
        FROM frame_score fs
        JOIN ref_frame f ON f.frame_id = fs.frame_id
        {where}
        ORDER BY fs.camera_intimacy DESC, fs.total_score DESC
        LIMIT {n}
    """).fetchall():
        print(f"  {row[0]:5.1f} {row[1]:5.1f} {row[2]:5.1f}  {(row[3] or ''):18s}  {row[4][:50]}  ({row[6]}KB)")


def print_taxonomy(conn: sqlite3.Connection):
    print("\n=== TAXONOMY REFERENCE ===")
    for cat_name, cat_data in TAXONOMY.items():
        print(f"\n[{cat_name}] — {cat_data['description']}")
        for term, desc, priority in cat_data["terms"]:
            print(f"  {term:30s}  p={priority:2d}  {desc}")


def cmd_recompute_tagged(conn: sqlite3.Connection, dry_run: bool = False):
    """Restore tag-derived scores for all frames with frame_tag rows.

    Use this to recover after score_by_act.py --force overwrote tagged frames.
    Iterates every frame_id in frame_tag, calls recompute_score(), then stamps
    score_source='tag_derived' — enforcing the data hierarchy tag_derived > act_baseline.
    """
    tagged_ids = [r[0] for r in conn.execute(
        "SELECT DISTINCT frame_id FROM frame_tag"
    ).fetchall()]

    print(f"\nRecomputing tag-derived scores for {len(tagged_ids)} tagged frames...")
    if dry_run:
        print("  DRY RUN — no changes written.")
        return

    for frame_id in tagged_ids:
        recompute_score(conn, frame_id)

    conn.execute("""
        UPDATE frame_score SET score_source='tag_derived', scored_at=datetime('now')
        WHERE frame_id IN (SELECT DISTINCT frame_id FROM frame_tag)
    """)
    conn.commit()
    print(f"  Done. {len(tagged_ids)} frames restored to tag-derived scores (score_source='tag_derived').")
    print("  Verify: python score_by_act.py --stats")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build",    action="store_true", help="Build/rebuild index")
    parser.add_argument("--stats",    action="store_true", help="Show stats")
    parser.add_argument("--top",      type=int, metavar="N", help="Top N frames by score")
    parser.add_argument("--cat",      metavar="CATEGORY",    help="Filter by category")
    parser.add_argument("--tag",      nargs="+",             help="<path_fragment> <term> [<term>...]")
    parser.add_argument("--score",    metavar="PATH",        help="Path fragment to score")
    parser.add_argument("--camera",   type=float)
    parser.add_argument("--act",      type=float)
    parser.add_argument("--quality",  type=float)
    parser.add_argument("--taxonomy",          action="store_true", help="Print full taxonomy")
    parser.add_argument("--recompute-tagged", action="store_true",
                        help="Restore tag-derived scores for all tagged frames (reverses act_baseline overwrite)")
    parser.add_argument("--dry-run",          action="store_true", help="Preview counts only, no DB writes")
    args = parser.parse_args()

    conn = connect()
    seed_taxonomy(conn)

    if args.recompute_tagged:
        cmd_recompute_tagged(conn, dry_run=args.dry_run)
        conn.close()
        return

    if args.build or not any([args.stats, args.top, args.tag, args.taxonomy, args.score]):
        print("Building frame index...")
        index_frames(conn)
        print_stats(conn)

    if args.stats:
        print_stats(conn)

    if args.top:
        top_frames(conn, args.top, args.cat)

    if args.taxonomy:
        print_taxonomy(conn)

    if args.tag and len(args.tag) >= 2:
        tag_frame(conn, args.tag[0], args.tag[1:])

    if args.score and any([args.camera, args.act, args.quality]):
        cur = conn.cursor()
        frames = cur.execute(
            "SELECT frame_id FROM ref_frame WHERE path LIKE ?",
            (f"%{args.score}%",)
        ).fetchall()
        for f in frames:
            fid = f[0]
            updates = {}
            if args.camera  is not None: updates["camera_intimacy"]  = args.camera
            if args.act     is not None: updates["act_explicitness"]  = args.act
            if args.quality is not None: updates["image_quality"]     = args.quality
            if updates:
                sets = ", ".join(f"{k}=?" for k in updates)
                vals = list(updates.values()) + [fid]
                cur.execute(f"UPDATE frame_score SET {sets} WHERE frame_id=?", vals)
                # Recompute total
                row = cur.execute(
                    "SELECT camera_intimacy, act_explicitness, expression_score, image_quality FROM frame_score WHERE frame_id=?",
                    (fid,)
                ).fetchone()
                total = (row[0]*0.45 + row[1]*0.25 + row[2]*0.20 + row[3]*0.10)
                cur.execute("UPDATE frame_score SET total_score=? WHERE frame_id=?", (round(total,2), fid))
        conn.commit()
        print(f"Scored {len(frames)} frames")

    conn.close()


if __name__ == "__main__":
    main()
