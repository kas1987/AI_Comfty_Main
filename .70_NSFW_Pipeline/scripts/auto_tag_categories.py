"""
auto_tag_categories.py — Apply default category taxonomy tags to untagged frames.

For each training category, finds all ref_frame records with zero frame_tag entries
and inserts the default taxonomy terms defined in eporner_ingest.py::ACT_DATA[category].

Usage:
    python auto_tag_categories.py            # tag all untagged frames in all categories
    python auto_tag_categories.py --cat goon # tag only goon frames
    python auto_tag_categories.py --dry-run  # preview counts, no writes
    python auto_tag_categories.py --stats    # show tagged vs untagged per category
"""

import argparse
import sqlite3
import sys
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB


# ─── Paths ────────────────────────────────────────────────────────────────────
DB_PATH = SCENE_TAXONOMY_DB

# ─── Category default tags (mirrors ACT_DATA taxonomy in eporner_ingest.py) ──
# Any updates to ACT_DATA should be reflected here too.
CATEGORY_TAGS: dict[str, dict[str, list[str]]] = {
    "doggy": {
        "act_type":           ["doggy_style"],
        "camera_interaction": ["looking_away", "pov_implied"],
        "expression":         ["moaning_pleasure", "orgasm_face"],
        "framing":            ["side_angle", "full_body", "overhead_angle"],
        "scene_context":      ["one_on_one", "studio_pornshoot"],
        "image_quality":      ["sharp_in_focus"],
    },
    "blowbang_bukkake": {
        "act_type":           ["blowbang", "facial_incoming", "blowjob"],
        "camera_interaction": ["direct_eye_contact", "cum_face_camera_look", "looking_at_camera"],
        "expression":         ["laughing_joyful", "moaning_pleasure", "orgasm_face"],
        "framing":            ["close_up_face", "medium_shot_waist_up", "pov_angle"],
        "scene_context":      ["blowbang_multi", "gangbang_3plus"],
        "cum_geometry":       ["cum_in_air", "cum_on_face", "cum_on_tongue", "multi_load_simultaneous"],
        "image_quality":      ["sharp_in_focus"],
    },
    "cumshot_facial": {
        "act_type":           ["facial_cumshot"],
        "camera_interaction": ["direct_eye_contact", "cum_face_camera_look", "looking_at_camera"],
        "expression":         ["orgasm_face", "satisfied_blissful", "laughing_joyful"],
        "framing":            ["close_up_face", "medium_shot_waist_up"],
        "scene_context":      ["one_on_one", "studio_pornshoot"],
        "cum_geometry":       ["cum_on_face", "cum_drip", "cum_smeared"],
        "image_quality":      ["sharp_in_focus"],
    },
    "cumwalk": {
        "act_type":           ["facial_cumshot"],
        "camera_interaction": ["looking_at_camera", "laughing_at_camera", "direct_eye_contact"],
        "expression":         ["laughing_joyful", "smiling_happy"],
        "framing":            ["full_body", "medium_shot_waist_up"],
        "scene_context":      ["cum_walk", "public_bukakke", "natural_lighting"],
        "cum_geometry":       ["covered_heavy", "cum_on_face", "cum_drip", "cum_smeared"],
        "image_quality":      ["sharp_in_focus"],
    },
    "onlyfans": {
        "act_type":           ["nude_posed", "masturbation", "blowjob"],
        "camera_interaction": ["direct_eye_contact", "looking_at_camera"],
        "expression":         ["sultry_seductive", "smiling_happy", "moaning_pleasure"],
        "framing":            ["close_up_face", "medium_shot_waist_up", "full_body"],
        "scene_context":      ["solo_woman", "natural_lighting", "hotel_room"],
        "image_quality":      ["sharp_in_focus"],
    },
    "goon": {
        "act_type":           ["nude_posed", "cowgirl_riding", "blowjob"],
        "camera_interaction": ["pov_implied", "looking_at_camera"],
        "expression":         ["sultry_seductive", "moaning_pleasure"],
        "framing":            ["close_up_face", "medium_shot_waist_up", "full_body"],
        "scene_context":      ["solo_woman", "studio_pornshoot"],
        "image_quality":      ["sharp_in_focus"],
    },
    "blonde_natural": {
        "act_type":           ["cowgirl_riding", "doggy_style", "nude_posed"],
        "camera_interaction": ["looking_at_camera", "direct_eye_contact", "pov_implied"],
        "expression":         ["moaning_pleasure", "smiling_happy", "sultry_seductive"],
        "framing":            ["medium_shot_waist_up", "full_body", "close_up_face"],
        "scene_context":      ["one_on_one", "studio_pornshoot", "natural_lighting"],
        "image_quality":      ["sharp_in_focus", "high_resolution"],
    },
    "pov": {
        "act_type":           ["blowjob", "cowgirl_riding", "vaginal_sex"],
        "camera_interaction": ["direct_eye_contact", "pov_implied", "looking_at_camera"],
        "expression":         ["sultry_seductive", "moaning_pleasure"],
        "framing":            ["pov_angle", "close_up_face", "medium_shot_waist_up"],
        "scene_context":      ["one_on_one", "pov_perspective", "studio_pornshoot"],
        "image_quality":      ["sharp_in_focus"],
    },
    "cowgirl": {
        "act_type":           ["cowgirl_riding"],
        "camera_interaction": ["looking_at_camera", "direct_eye_contact"],
        "expression":         ["moaning_pleasure", "orgasm_face"],
        "framing":            ["medium_shot_waist_up", "full_body"],
        "scene_context":      ["one_on_one", "studio_pornshoot"],
        "image_quality":      ["sharp_in_focus"],
    },
    "anal": {
        "act_type":           ["anal_sex"],
        "camera_interaction": ["looking_away", "pov_implied"],
        "expression":         ["moaning_pleasure", "orgasm_face"],
        "framing":            ["side_angle", "full_body", "overhead_angle"],
        "scene_context":      ["one_on_one", "studio_pornshoot"],
        "image_quality":      ["sharp_in_focus"],
    },
    "step_scenario": {
        "act_type":           ["vaginal_sex", "blowjob", "doggy_style"],
        "camera_interaction": ["looking_at_camera", "direct_eye_contact", "pov_implied"],
        "expression":         ["moaning_pleasure", "sultry_seductive"],
        "framing":            ["medium_shot_waist_up", "full_body"],
        "scene_context":      ["one_on_one", "studio_pornshoot", "taboo_roleplay"],
        "image_quality":      ["sharp_in_focus"],
    },
    "misc": {
        "image_quality":      ["sharp_in_focus"],
    },
}


# ─── DB helpers ───────────────────────────────────────────────────────────────

def get_or_create_category(conn: sqlite3.Connection, name: str) -> int:
    c = conn.cursor()
    c.execute("SELECT category_id FROM taxonomy_category WHERE name = ?", (name,))
    row = c.fetchone()
    if row:
        return row[0]
    c.execute(
        "INSERT INTO taxonomy_category (name, description) VALUES (?, ?)",
        (name, f"Auto-category for {name}"),
    )
    conn.commit()
    return c.lastrowid


def get_or_create_term(conn: sqlite3.Connection, cat_id: int, term: str) -> int:
    c = conn.cursor()
    c.execute(
        "SELECT term_id FROM taxonomy_term WHERE category_id = ? AND term = ?",
        (cat_id, term),
    )
    row = c.fetchone()
    if row:
        return row[0]
    c.execute(
        "INSERT INTO taxonomy_term (category_id, term, description, priority) VALUES (?, ?, ?, 0)",
        (cat_id, term, f"Auto-default for {term}"),
    )
    conn.commit()
    return c.lastrowid


def get_untagged_frames(conn: sqlite3.Connection, category: str) -> list[int]:
    """Return frame_ids with zero frame_tag entries in given category."""
    rows = conn.execute(
        """
        SELECT rf.frame_id FROM ref_frame rf
        WHERE rf.act_category = ?
          AND rf.frame_id NOT IN (SELECT DISTINCT frame_id FROM frame_tag)
        """,
        (category,),
    ).fetchall()
    return [r[0] for r in rows]


def tag_frames(conn: sqlite3.Connection, frame_ids: list[int], term_ids: list[int], dry_run: bool) -> int:
    """Insert frame_tag rows for all (frame_id, term_id) pairs. Returns insert count."""
    if dry_run or not frame_ids or not term_ids:
        return len(frame_ids) * len(term_ids)
    pairs = [(fid, tid, 1.0, "auto_category") for fid in frame_ids for tid in term_ids]
    conn.executemany(
        "INSERT OR IGNORE INTO frame_tag (frame_id, term_id, confidence, tagger) VALUES (?, ?, ?, ?)",
        pairs,
    )
    conn.commit()
    return len(pairs)


# ─── Commands ─────────────────────────────────────────────────────────────────

def cmd_stats(conn: sqlite3.Connection):
    print("\nTagging coverage per category:\n")
    print(f"  {'Category':25}  {'Total':>6}  {'Tagged':>6}  {'Untagged':>8}  {'Coverage':>8}")
    print(f"  {'-'*25}  {'-'*6}  {'-'*6}  {'-'*8}  {'-'*8}")
    for row in conn.execute(
        "SELECT act_category, COUNT(*) FROM ref_frame GROUP BY act_category ORDER BY act_category"
    ):
        cat, total = row
        tagged = conn.execute(
            "SELECT COUNT(DISTINCT frame_id) FROM frame_tag ft "
            "JOIN ref_frame rf USING (frame_id) WHERE rf.act_category = ?",
            (cat,),
        ).fetchone()[0]
        pct = f"{tagged/total*100:.0f}%" if total else "N/A"
        print(f"  {cat:25}  {total:6d}  {tagged:6d}  {total-tagged:8d}  {pct:>8}")


def cmd_tag(conn: sqlite3.Connection, categories: list[str], dry_run: bool):
    total_tagged = 0
    for cat in categories:
        tag_map = CATEGORY_TAGS.get(cat)
        if tag_map is None:
            print(f"  [{cat}] No default tags defined — skipping")
            continue

        frame_ids = get_untagged_frames(conn, cat)
        if not frame_ids:
            print(f"  [{cat}] All frames already tagged")
            continue

        # Build term_id list for all default tags in this category
        term_ids = []
        for tax_cat_name, terms in tag_map.items():
            cat_id = get_or_create_category(conn, tax_cat_name)
            for term in terms:
                term_ids.append(get_or_create_term(conn, cat_id, term))

        inserted = tag_frames(conn, frame_ids, term_ids, dry_run)
        mode = "DRY RUN" if dry_run else "tagged"
        print(f"  [{cat}] {len(frame_ids)} frames × {len(term_ids)} terms = {inserted} tags {mode}")
        total_tagged += inserted

    print(f"\n  Total tags {'would be' if dry_run else ''} written: {total_tagged}")


# ─── Entry point ──────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="Auto-apply category default tags to untagged frames")
    p.add_argument("--cat", metavar="CATEGORY", help="Restrict to one category")
    p.add_argument("--dry-run", action="store_true", help="Preview only, no DB writes")
    p.add_argument("--stats", action="store_true", help="Show tagging coverage stats")
    args = p.parse_args()

    if not DB_PATH.exists():
        print(f"ERROR: DB not found at {DB_PATH}", file=sys.stderr)
        sys.exit(1)

    conn = sqlite3.connect(str(DB_PATH))

    if args.stats:
        cmd_stats(conn)
        conn.close()
        return

    if args.cat:
        categories = [args.cat]
    else:
        # All categories that appear in ref_frame
        categories = [
            r[0] for r in conn.execute(
                "SELECT DISTINCT act_category FROM ref_frame ORDER BY act_category"
            )
        ]

    print(f"{'DRY RUN — ' if args.dry_run else ''}Auto-tagging {len(categories)} categories\n")
    cmd_tag(conn, categories, args.dry_run)
    conn.close()


if __name__ == "__main__":
    main()
