"""
tag_governance.py — Tag completeness audit, adherence measurement, and injection.

Sits between VLM tagging (ollama_tagger.py) and caption assembly.
Three jobs:

  1. AUDIT  — per-frame completeness (which categories are filled vs missing)
              + adherence (are all VLM terms in the master taxonomy?)
              Written to frame_tag_audit; tagging run metadata to tagging_session.

  2. INJECT — fill gaps on frames with missing categories using two strategies:
              a) act_injection  — deterministic defaults per act (e.g. blowjob → act_type: blowjob)
              b) majority_injection — most common VLM term for that act+category

  3. REPORT — governance dashboard: completeness by act/model, OOV rate, injection rate

Usage:
    python tag_governance.py --audit                        # assess all tagged frames
    python tag_governance.py --audit --act cumshot_facial   # assess specific act
    python tag_governance.py --inject --dry-run             # show what would be injected
    python tag_governance.py --inject                       # fill missing categories
    python tag_governance.py --report                       # governance dashboard
    python tag_governance.py --report --act blowjob         # per-act detail
"""

import argparse
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

PIPELINE_ROOT = Path(__file__).resolve().parents[1] / ".70_NSFW_Pipeline"
DB_PATH = PIPELINE_ROOT / "agents" / "results" / "scene_taxonomy.db"

# Required categories for a "complete" frame tag set
REQUIRED_CATS = ["act_type", "camera_interaction", "expression", "framing",
                 "scene_context", "image_quality"]

# In-vocabulary terms per category (mirrors TAXONOMY_VOCAB in ollama_tagger.py)
TAXONOMY_VOCAB = {
    "act_type": [
        "cowgirl_riding", "reverse_cowgirl", "blowjob", "facial_cumshot",
        "facial_incoming", "blowbang", "doggy_style", "missionary", "anal_penetration",
        "double_penetration", "double_anal", "piledriver", "nude_posed", "clothed",
    ],
    "camera_interaction": [
        "direct_eye_contact", "looking_at_camera", "cum_face_camera_look",
        "laughing_at_camera", "pov_implied", "looking_away", "eyes_closed",
        "face_not_visible",
    ],
    "expression": [
        "laughing_joyful", "smiling_happy", "moaning_pleasure", "orgasm_face",
        "surprised_shocked", "neutral", "sultry_seductive",
    ],
    "framing": [
        "close_up_face", "medium_shot_waist_up", "full_body",
        "pov_angle", "overhead_angle", "side_angle",
    ],
    "scene_context": [
        "solo_woman", "one_on_one", "gangbang_3plus", "blowbang_multi",
        "studio_pornshoot", "natural_lighting", "hotel_room", "pov_perspective",
        "cum_walk", "public_bukakke", "taboo_roleplay",
    ],
    "cum_geometry": [
        "cum_on_face", "cum_drip", "cum_smeared", "covered_heavy",
        "cum_in_air", "cum_on_tongue", "cum_in_mouth", "multi_load_simultaneous",
    ],
    "image_quality": [
        "sharp_in_focus", "high_resolution", "blurry", "low_resolution",
        "motion_blur", "compression_artifact",
    ],
}

# Act-level default tags — deterministic fallbacks when VLM misses a category
# Format: act_category → {category: [terms]}
ACT_DEFAULTS = {
    "cumshot_facial":   {"act_type": ["facial_cumshot"], "scene_context": ["one_on_one"]},
    "cumwalk":          {"act_type": ["facial_incoming"], "scene_context": ["cum_walk"]},
    "blowjob":          {"act_type": ["blowjob"], "scene_context": ["one_on_one"]},
    "blowbang_bukkake": {"act_type": ["blowbang"], "scene_context": ["public_bukakke"]},
    "gangbang":         {"act_type": ["blowbang"], "scene_context": ["gangbang_3plus"]},
    "anal":             {"act_type": ["anal_penetration"], "scene_context": ["one_on_one"]},
    "double_anal":      {"act_type": ["double_anal"], "scene_context": ["one_on_one"]},
    "double_penetration": {"act_type": ["double_penetration"], "scene_context": ["one_on_one"]},
    "doggy":            {"act_type": ["doggy_style"], "scene_context": ["one_on_one"]},
    "cowgirl":          {"act_type": ["cowgirl_riding"], "scene_context": ["one_on_one"]},
    "reverse_cowgirl":  {"act_type": ["reverse_cowgirl"], "scene_context": ["one_on_one"]},
    "missionary":       {"act_type": ["missionary"], "scene_context": ["one_on_one"]},
    "piledriver":       {"act_type": ["piledriver"], "scene_context": ["one_on_one"]},
    "deepthroat":       {"act_type": ["blowjob"], "scene_context": ["one_on_one"]},
    "onlyfans":         {"scene_context": ["studio_pornshoot"]},
    "step_scenario":    {"scene_context": ["taboo_roleplay"]},
    "goon":             {"scene_context": ["solo_woman"]},
    "blonde_natural":   {"scene_context": ["solo_woman"]},
}


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    return conn


def ensure_schema(conn: sqlite3.Connection):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS tagging_session (
        session_id          INTEGER PRIMARY KEY AUTOINCREMENT,
        model               TEXT NOT NULL,
        prompt_ver          TEXT NOT NULL,
        acts                TEXT,
        started_at          TEXT DEFAULT (datetime('now')),
        finished_at         TEXT,
        frames_attempted    INTEGER DEFAULT 0,
        frames_tagged       INTEGER DEFAULT 0,
        frames_failed       INTEGER DEFAULT 0,
        avg_cats_per_frame  REAL,
        avg_tags_per_frame  REAL
    );

    CREATE TABLE IF NOT EXISTS frame_tag_audit (
        audit_id         INTEGER PRIMARY KEY AUTOINCREMENT,
        frame_id         INTEGER NOT NULL REFERENCES ref_frame(frame_id),
        session_id       INTEGER REFERENCES tagging_session(session_id),
        model            TEXT,
        act_category     TEXT,
        audited_at       TEXT DEFAULT (datetime('now')),
        cats_expected    INTEGER NOT NULL,
        cats_filled      INTEGER NOT NULL,
        cats_missing     TEXT,
        completeness_pct REAL,
        oov_terms        TEXT,
        adherence_score  REAL,
        injected         INTEGER DEFAULT 0,
        UNIQUE(frame_id)
    );
    """)
    conn.commit()


# ─── Audit ─────────────────────────────────────────────────────────────────────

def get_vlm_tags_by_frame(conn: sqlite3.Connection, acts: list[str] | None) -> dict:
    """Returns {frame_id: {cat: [terms]}} for all ollama_vlm tagged frames."""
    params = []
    where = "WHERE ft.tagger = 'ollama_vlm'"
    if acts:
        where += f" AND f.act_category IN ({','.join('?'*len(acts))})"
        params = acts

    rows = conn.execute(f"""
        SELECT f.frame_id, f.act_category, tc.name as cat, tt.term
        FROM ref_frame f
        JOIN frame_tag ft ON f.frame_id = ft.frame_id
        JOIN taxonomy_term tt ON ft.term_id = tt.term_id
        JOIN taxonomy_category tc ON tt.category_id = tc.category_id
        {where}
        ORDER BY f.frame_id, tc.name
    """, params).fetchall()

    data: dict[int, dict] = {}
    for r in rows:
        fid = r["frame_id"]
        if fid not in data:
            data[fid] = {"act": r["act_category"], "cats": defaultdict(list)}
        data[fid]["cats"][r["cat"]].append(r["term"])
    return data


def cmd_audit(conn: sqlite3.Connection, acts: list[str] | None):
    ensure_schema(conn)
    tagged = get_vlm_tags_by_frame(conn, acts)

    if not tagged:
        print("No ollama_vlm tagged frames found. Run ollama_tagger.py --tag first.")
        return

    # Determine most recent model from tagging_session or default
    model_row = conn.execute(
        "SELECT model FROM tagging_session ORDER BY session_id DESC LIMIT 1"
    ).fetchone()
    model = model_row["model"] if model_row else "huihui_ai/qwen3-vl-abliterated:4b-instruct"

    total = len(tagged)
    all_vocab = {k: set(v) for k, v in TAXONOMY_VOCAB.items()}

    for frame_id, info in tagged.items():
        cats = info["cats"]
        act = info["act"]

        # Completeness
        filled = [c for c in REQUIRED_CATS if c in cats and cats[c]]
        missing = [c for c in REQUIRED_CATS if c not in cats or not cats[c]]
        completeness = len(filled) / len(REQUIRED_CATS) * 100

        # Adherence: fraction of VLM terms that are in-vocab
        all_terms = [(cat, term) for cat, terms in cats.items() for term in terms]
        oov = [(cat, term) for cat, term in all_terms if term not in all_vocab.get(cat, set())]
        adherence = (len(all_terms) - len(oov)) / len(all_terms) * 100 if all_terms else 0.0

        conn.execute("""
            INSERT INTO frame_tag_audit
                (frame_id, model, act_category, cats_expected, cats_filled, cats_missing,
                 completeness_pct, oov_terms, adherence_score)
            VALUES (?,?,?,?,?,?,?,?,?)
            ON CONFLICT(frame_id) DO UPDATE SET
                model=excluded.model, act_category=excluded.act_category,
                cats_expected=excluded.cats_expected, cats_filled=excluded.cats_filled,
                cats_missing=excluded.cats_missing, completeness_pct=excluded.completeness_pct,
                oov_terms=excluded.oov_terms, adherence_score=excluded.adherence_score,
                audited_at=datetime('now')
        """, (
            frame_id, model, act,
            len(REQUIRED_CATS), len(filled),
            json.dumps(missing),
            round(completeness, 1),
            json.dumps(oov) if oov else None,
            round(adherence, 1),
        ))

    conn.commit()

    # Summary
    from statistics import mean
    rows = conn.execute(
        "SELECT completeness_pct, adherence_score, cats_filled FROM frame_tag_audit"
    ).fetchall()
    avg_comp = mean(r["completeness_pct"] for r in rows)
    avg_adh = mean(r["adherence_score"] for r in rows)
    avg_cats = mean(r["cats_filled"] for r in rows)
    full = sum(1 for r in rows if r["cats_filled"] == len(REQUIRED_CATS))
    sparse = sum(1 for r in rows if r["cats_filled"] <= 2)

    print(f"\nAudit complete — {total} frames assessed")
    print(f"  Avg completeness : {avg_comp:.1f}%  ({avg_cats:.1f} cats/frame avg)")
    print(f"  Avg adherence    : {avg_adh:.1f}%")
    print(f"  Fully tagged     : {full} frames ({full/total*100:.0f}%)")
    print(f"  Sparse (<= 2 cats): {sparse} frames ({sparse/total*100:.0f}%)")
    print(f"\n  Run --inject to fill sparse frames, --report for full breakdown")


# ─── Inject ────────────────────────────────────────────────────────────────────

def get_or_create_term_id(conn: sqlite3.Connection, cat_name: str, term: str) -> int | None:
    cat = conn.execute("SELECT category_id FROM taxonomy_category WHERE name=?", (cat_name,)).fetchone()
    if not cat:
        return None
    cat_id = cat["category_id"]
    row = conn.execute("SELECT term_id FROM taxonomy_term WHERE category_id=? AND term=?", (cat_id, term)).fetchone()
    if row:
        return row["term_id"]
    if term not in TAXONOMY_VOCAB.get(cat_name, []):
        return None
    conn.execute(
        "INSERT INTO taxonomy_term (category_id, term, description, priority) VALUES (?,?,?,0)",
        (cat_id, term, f"injected: {term}"),
    )
    return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def compute_majority_terms(conn: sqlite3.Connection, act: str, cat_name: str) -> list[str]:
    """Most common VLM term(s) for this act+category — used as fallback injection."""
    rows = conn.execute("""
        SELECT tt.term, COUNT(*) as cnt
        FROM ref_frame f
        JOIN frame_tag ft ON f.frame_id = ft.frame_id AND ft.tagger = 'ollama_vlm'
        JOIN taxonomy_term tt ON ft.term_id = tt.term_id
        JOIN taxonomy_category tc ON tt.category_id = tc.category_id
        WHERE f.act_category=? AND tc.name=?
        GROUP BY tt.term ORDER BY cnt DESC LIMIT 1
    """, (act, cat_name)).fetchall()
    return [r["term"] for r in rows]


def cmd_inject(conn: sqlite3.Connection, acts: list[str] | None, dry_run: bool):
    ensure_schema(conn)

    # Get frames that have ollama_vlm tags but are missing required categories
    params = []
    where = "WHERE a.cats_missing IS NOT NULL AND a.cats_missing != '[]'"
    if acts:
        where += f" AND a.act_category IN ({','.join('?'*len(acts))})"
        params = acts

    sparse = conn.execute(f"""
        SELECT a.frame_id, a.act_category, a.cats_missing
        FROM frame_tag_audit a {where}
        ORDER BY a.completeness_pct ASC
    """, params).fetchall()

    if not sparse:
        print("No sparse frames found. Run --audit first.")
        return

    total_injected = 0
    total_frames = 0

    for row in sparse:
        frame_id = row["frame_id"]
        act = row["act_category"]
        missing = json.loads(row["cats_missing"])
        frame_injections = 0

        for cat in missing:
            # Strategy 1: act_injection (deterministic defaults)
            terms = ACT_DEFAULTS.get(act, {}).get(cat, [])
            src = "act_injection"

            # Strategy 2: majority_injection (if no default)
            if not terms:
                terms = compute_majority_terms(conn, act, cat)
                src = "majority_injection"

            if not terms:
                continue  # can't inject — no data

            for term in terms:
                term_id = get_or_create_term_id(conn, cat, term)
                if term_id is None:
                    continue
                if dry_run:
                    print(f"  WOULD inject [{frame_id}] {act}/{cat}: {term}  (src={src})")
                    frame_injections += 1
                else:
                    try:
                        conn.execute(
                            "INSERT OR IGNORE INTO frame_tag (frame_id, term_id, confidence, tagger) VALUES (?,?,?,?)",
                            (frame_id, term_id, 0.6, src),
                        )
                        frame_injections += 1
                    except sqlite3.IntegrityError:
                        pass

        if frame_injections > 0:
            total_injected += frame_injections
            total_frames += 1
            if not dry_run:
                conn.execute(
                    "UPDATE frame_tag_audit SET injected=1 WHERE frame_id=?", (frame_id,)
                )

    if not dry_run:
        conn.commit()

    label = "DRY RUN — would inject" if dry_run else "Injected"
    print(f"\n{label}: {total_injected} tags across {total_frames} frames")
    if not dry_run:
        print("  Re-run --audit to update completeness scores")
        print("  Run ollama_tagger.py --caption --all to assemble captions")


# ─── Report ────────────────────────────────────────────────────────────────────

def cmd_report(conn: sqlite3.Connection, acts: list[str] | None):
    ensure_schema(conn)

    params = []
    where = ""
    if acts:
        where = f"WHERE a.act_category IN ({','.join('?'*len(acts))})"
        params = acts

    rows = conn.execute(f"""
        SELECT a.act_category,
               COUNT(*) as frames,
               AVG(a.cats_filled) as avg_cats,
               AVG(a.completeness_pct) as avg_comp,
               AVG(a.adherence_score) as avg_adh,
               SUM(CASE WHEN a.cats_filled >= 5 THEN 1 ELSE 0 END) as full_count,
               SUM(CASE WHEN a.cats_filled <= 2 THEN 1 ELSE 0 END) as sparse_count,
               SUM(a.injected) as injected_count
        FROM frame_tag_audit a {where}
        GROUP BY a.act_category
        ORDER BY avg_comp ASC
    """, params).fetchall()

    if not rows:
        print("No audit data. Run --audit first.")
        return

    # OOV report
    oov_rows = conn.execute(f"""
        SELECT a.act_category, a.oov_terms
        FROM frame_tag_audit a {where}
        WHERE a.oov_terms IS NOT NULL AND a.oov_terms != 'null'
    """, params).fetchall()
    oov_counts: dict[str, int] = defaultdict(int)
    for r in oov_rows:
        try:
            oov_counts[r["act_category"]] += len(json.loads(r["oov_terms"]))
        except Exception:
            pass

    print(f"\nTag Governance Report — {sum(r['frames'] for r in rows)} frames audited")
    print(f"\n{'Act':24}  {'Frames':>6}  {'AvgCats':>7}  {'Complete%':>9}  {'Adherence':>9}  {'Full(≥5)':>8}  {'Sparse(≤2)':>10}  {'Injected':>8}  {'OOV':>4}")
    print("-" * 105)

    for r in rows:
        act = r["act_category"]
        oov = oov_counts.get(act, 0)
        print(f"  {act:22}  {r['frames']:6d}  {r['avg_cats']:7.1f}  {r['avg_comp']:8.1f}%  {r['avg_adh']:8.1f}%"
              f"  {r['full_count']:8d}  {r['sparse_count']:10d}  {r['injected_count']:8d}  {oov:4d}")

    # Missing category breakdown
    print(f"\nMissing category frequency (across all sparse frames):")
    all_missing: dict[str, int] = defaultdict(int)
    missing_rows = conn.execute(f"""
        SELECT cats_missing FROM frame_tag_audit a {where}
        WHERE cats_missing IS NOT NULL AND cats_missing != '[]'
    """, params).fetchall()
    for r in missing_rows:
        try:
            for cat in json.loads(r["cats_missing"]):
                all_missing[cat] += 1
        except Exception:
            pass
    for cat, cnt in sorted(all_missing.items(), key=lambda x: -x[1]):
        print(f"  {cat:24}: {cnt} frames missing this category")

    # Model/session summary if available
    sessions = conn.execute(
        "SELECT model, COUNT(*) as runs, MAX(started_at) as last_run FROM tagging_session GROUP BY model"
    ).fetchall()
    if sessions:
        print(f"\nTagging session history:")
        for s in sessions:
            print(f"  {s['model']:50}  {s['runs']} run(s)  last: {s['last_run']}")


# ─── Entry point ───────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="Tag completeness audit, adherence, and injection")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--audit",   action="store_true", help="Assess completeness + adherence for tagged frames")
    mode.add_argument("--inject",  action="store_true", help="Fill missing categories via act defaults + majority vote")
    mode.add_argument("--report",  action="store_true", help="Governance dashboard")

    p.add_argument("--act",      metavar="ACT[,ACT]", help="Filter to specific act(s)")
    p.add_argument("--dry-run",  action="store_true",  help="Show what --inject would do without writing")
    args = p.parse_args()

    if not DB_PATH.exists():
        print(f"ERROR: DB not found: {DB_PATH}", file=sys.stderr)
        sys.exit(1)

    conn = connect()
    ensure_schema(conn)
    acts = [a.strip() for a in args.act.split(",")] if args.act else None

    if args.audit:
        cmd_audit(conn, acts)
    elif args.inject:
        cmd_inject(conn, acts, args.dry_run)
    elif args.report:
        cmd_report(conn, acts)

    conn.close()


if __name__ == "__main__":
    main()
