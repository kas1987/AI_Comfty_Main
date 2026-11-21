"""
ollama_tagger.py — Vision-based NSFW frame tagger using Ollama (nsfw-tagger / qwen3-vl).

Three operating modes:

  --eval     Sample frames from known acts, run VLM, display structured output for review.
             Use this first to calibrate prompt quality before writing anything.

  --tag      Write VLM-derived taxonomy tags to frame_tag table (tagger='ollama_vlm').
             Only tags frames that have no existing frame_tag rows (unless --force).

  --caption  Generate LoRA training captions, stored in frame_caption table.
             frame_selector exports these as .txt sidecars when staging jobs.

Data hierarchy (same as score_by_act.py):
  tag_derived rows are never overwritten by ollama_vlm unless --force is set.

Usage:
    python ollama_tagger.py --eval --act cumshot_facial --n 5
    python ollama_tagger.py --eval --act blowjob,cumshot_facial --n 3
    python ollama_tagger.py --tag --act cumshot_facial --dry-run
    python ollama_tagger.py --tag --act cumshot_facial
    python ollama_tagger.py --caption --act cumshot_facial --n 20
    python ollama_tagger.py --caption --all
    python ollama_tagger.py --stats
"""

import argparse
import base64
import json
import sqlite3
import sys
import urllib.request
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB


DB_PATH    = SCENE_TAXONOMY_DB
OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "huihui_ai/qwen3-vl-abliterated:4b-instruct"

# ─── Taxonomy vocabulary the VLM must choose from ────────────────────────────
# Mirrors scene_taxonomy_db.py::TAXONOMY — keep in sync.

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

# ─── Prompt templates ─────────────────────────────────────────────────────────

def build_prompt(act_category: str | None = None) -> str:
    """Build tagging prompt. act_category provides context so model doesn't need to infer act_type."""
    # Put image quality/composition categories first — model is more reliable on these
    ordered_cats = ["image_quality", "framing", "camera_interaction", "expression", "scene_context", "act_type", "cum_geometry"]
    lines = ["Tag this explicit adult image. Select the most accurate term(s) from each group.\n"]
    if act_category:
        lines.append(f"Scene context: this is a {act_category.replace('_', ' ')} scene.\n")
    for cat in ordered_cats:
        terms = TAXONOMY_VOCAB.get(cat, [])
        note = " (omit line if no semen visible)" if cat == "cum_geometry" else ""
        lines.append(f"{cat}: {' / '.join(terms)}{note}")
    lines += [
        "\nRespond using exactly this format (comma-separate multiple terms if needed):",
        "image_quality: <term>",
        "framing: <term>",
        "camera_interaction: <term>",
        "expression: <term>",
        "scene_context: <term>",
        "act_type: <term>",
    ]
    return "\n".join(lines)

TAXONOMY_PROMPT = build_prompt()


# ─── Ollama API ───────────────────────────────────────────────────────────────

def _parse_kv_response(raw: str) -> dict:
    """Parse 'key: term1, term2' lines into dict-of-lists matching TAXONOMY_VOCAB keys."""
    result: dict[str, list[str]] = {}
    for line in raw.splitlines():
        line = line.strip()
        if ":" not in line:
            continue
        cat, _, rest = line.partition(":")
        cat = cat.strip().lower()
        if cat not in TAXONOMY_VOCAB:
            continue
        allowed = set(TAXONOMY_VOCAB[cat])
        terms = [t.strip() for t in rest.split(",") if t.strip()]
        valid = [t for t in terms if t in allowed]
        if valid:
            result[cat] = valid
    return result


def ollama_vision(image_path: Path, model: str, prompt: str, timeout: int = 60, retries: int = 2) -> dict | None:
    """Send image to Ollama vision model, return parsed tag dict or None on failure."""
    try:
        img_b64 = base64.b64encode(image_path.read_bytes()).decode()
    except OSError as e:
        print(f"  [SKIP] Cannot read {image_path.name}: {e}")
        return None

    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "images": [img_b64],
        "stream": False,
        "options": {"temperature": 0.1, "top_k": 20, "num_predict": 200},
    }).encode()

    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    last_err = None
    for attempt in range(1 + retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = json.loads(resp.read())["response"].strip()
            result = _parse_kv_response(raw)
            if result:
                return result
            last_err = f"no valid terms parsed | raw: {raw[:120]}"
        except (urllib.error.URLError, TimeoutError) as e:
            last_err = str(e)
    print(f"  [WARN] {last_err} after {1+retries} attempts")
    return None


# ─── DB helpers ───────────────────────────────────────────────────────────────

def get_term_id(conn: sqlite3.Connection, cat_name: str, term: str) -> int | None:
    """Resolve taxonomy term to term_id, creating category/term if missing."""
    cur = conn.cursor()
    cur.execute("SELECT category_id FROM taxonomy_category WHERE name=?", (cat_name,))
    row = cur.fetchone()
    if row:
        cat_id = row[0]
    else:
        cur.execute(
            "INSERT INTO taxonomy_category (name, description) VALUES (?,?)",
            (cat_name, f"VLM-derived category: {cat_name}"),
        )
        cat_id = cur.lastrowid

    cur.execute("SELECT term_id FROM taxonomy_term WHERE category_id=? AND term=?", (cat_id, term))
    row = cur.fetchone()
    if row:
        return row[0]
    if term not in TAXONOMY_VOCAB.get(cat_name, []):
        return None  # Reject out-of-vocabulary terms silently
    cur.execute(
        "INSERT INTO taxonomy_term (category_id, term, description, priority) VALUES (?,?,?,0)",
        (cat_id, term, f"VLM-derived: {term}"),
    )
    return cur.lastrowid


def has_vlm_tags(conn: sqlite3.Connection, frame_id: int) -> bool:
    """True if this frame already has ollama_vlm tags specifically (not just any tags)."""
    return conn.execute(
        "SELECT 1 FROM frame_tag WHERE frame_id=? AND tagger='ollama_vlm' LIMIT 1", (frame_id,)
    ).fetchone() is not None


# Categories that VLM owns — auto_category rows in these are replaced by per-frame VLM tags
_VLM_OWNED_CATS = {"act_type", "camera_interaction", "expression", "framing",
                   "scene_context", "cum_geometry", "image_quality"}


def write_tags(conn: sqlite3.Connection, frame_id: int, vlm_out: dict, force: bool, dry_run: bool) -> int:
    """Write VLM taxonomy output to frame_tag. Returns number of tags actually inserted.
    For VLM-owned categories, clears auto_category rows first so per-frame VLM tags
    aren't silently dropped by the (frame_id, term_id) PRIMARY KEY.
    model_identity and other tagger rows are preserved.
    """
    if has_vlm_tags(conn, frame_id) and not force:
        return -1  # skipped
    if dry_run:
        count = sum(len(v) for k, v in vlm_out.items() if k != "caption" and isinstance(v, list))
        return count

    # Clear prior tags for VLM-owned categories (both auto_category coarse tags and any old vlm tags)
    # This lets VLM provide genuine per-frame overrides rather than being silently blocked by PK conflict
    vlm_cats_present = [c for c in vlm_out if c in _VLM_OWNED_CATS]
    if vlm_cats_present:
        cat_ids = conn.execute(
            f"SELECT category_id FROM taxonomy_category WHERE name IN ({','.join('?'*len(vlm_cats_present))})",
            vlm_cats_present
        ).fetchall()
        if cat_ids:
            cat_id_list = [r[0] for r in cat_ids]
            conn.execute(
                f"DELETE FROM frame_tag WHERE frame_id=? AND term_id IN "
                f"(SELECT term_id FROM taxonomy_term WHERE category_id IN ({','.join('?'*len(cat_id_list))}))",
                [frame_id] + cat_id_list
            )

    inserted = 0
    for cat_name, terms in vlm_out.items():
        if cat_name == "caption" or not isinstance(terms, list):
            continue
        for term in terms:
            if not isinstance(term, str):
                continue
            term = term.strip()
            if not term:
                continue
            term_id = get_term_id(conn, cat_name, term)
            if term_id is None:
                continue
            conn.execute(
                "INSERT OR IGNORE INTO frame_tag (frame_id, term_id, confidence, tagger) VALUES (?,?,?,?)",
                (frame_id, term_id, 0.85, "ollama_vlm"),
            )
            inserted += 1
    return inserted


def write_caption(conn: sqlite3.Connection, frame_id: int, caption: str, model: str, force: bool, dry_run: bool) -> bool:
    if dry_run:
        return True
    if not force:
        existing = conn.execute("SELECT 1 FROM frame_caption WHERE frame_id=?", (frame_id,)).fetchone()
        if existing:
            return False
    src = "tag_assembly" if model == "tag_assembly" else "ollama_vlm"
    conn.execute(
        "INSERT OR REPLACE INTO frame_caption (frame_id, caption, caption_src, model) VALUES (?,?,?,?)",
        (frame_id, caption, src, model),
    )
    return True


# ─── Frame selection ──────────────────────────────────────────────────────────

def get_frames(conn: sqlite3.Connection, acts: list[str] | None, n: int, require_uncaptioned: bool = False) -> list[dict]:
    params = []
    where = []

    if acts:
        placeholders = ",".join("?" * len(acts))
        where.append(f"f.act_category IN ({placeholders})")
        params.extend(acts)

    if require_uncaptioned:
        where.append("f.frame_id NOT IN (SELECT frame_id FROM frame_caption)")

    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    # Fetch a larger pool, then filter to files that exist on disk
    rows = conn.execute(f"""
        SELECT f.frame_id, f.path, f.filename, f.act_category, fs.total_score
        FROM ref_frame f
        JOIN frame_score fs ON f.frame_id = fs.frame_id
        {where_sql}
        ORDER BY fs.total_score DESC
        LIMIT {max(n * 5, 500) if n > 0 else 10000}
    """, params).fetchall()

    result = []
    for r in rows:
        if Path(r[1]).exists():
            result.append({"frame_id": r[0], "path": r[1], "filename": r[2],
                           "act": r[3], "score": r[4]})
        if n > 0 and len(result) >= n:
            break
    return result


# ─── Commands ─────────────────────────────────────────────────────────────────

def cmd_eval(conn: sqlite3.Connection, acts: list[str] | None, n: int, model: str):
    """Sample frames, run VLM, display results side-by-side with known act for calibration."""
    frames = get_frames(conn, acts, n)
    if not frames:
        print("No frames matched.")
        return

    print(f"\n[EVAL] model={model}  frames={len(frames)}")
    print("=" * 80)

    for fr in frames:
        img = Path(fr["path"])
        print(f"\nFrame {fr['frame_id']:6d} | act={fr['act']:20} | score={fr['score']:.2f}")
        print(f"  File: {fr['filename'][:70]}")

        if not img.exists():
            print("  [MISSING] image file not found")
            continue

        vlm = ollama_vision(img, model, build_prompt(fr["act"]))
        if vlm is None:
            print("  [FAILED] no response from model")
            continue

        caption = vlm.pop("caption", "")
        print(f"  Caption : {caption}")
        for cat, terms in vlm.items():
            if terms and isinstance(terms, list):
                print(f"  {cat:22}: {', '.join(str(t) for t in terms)}")

        # Flag out-of-vocab terms
        for cat, terms in vlm.items():
            if not isinstance(terms, list):
                continue
            oov = [t for t in terms if t not in TAXONOMY_VOCAB.get(cat, [])]
            if oov:
                print(f"  [OOV] {cat}: {oov}")
        print("-" * 80)


def cmd_tag(conn: sqlite3.Connection, acts: list[str] | None, n: int, model: str, force: bool, dry_run: bool):
    """Run VLM on frames and write taxonomy tags to frame_tag."""
    frames = get_frames(conn, acts, n)
    total = len(frames)
    written = skipped = failed = 0

    print(f"\n[TAG] model={model}  frames={total}  force={force}  dry_run={dry_run}")

    for i, fr in enumerate(frames, 1):
        img = Path(fr["path"])
        print(f"  [{i:4d}/{total}] {fr['act']:20} score={fr['score']:.2f}  {fr['filename'][:50]}", end=" ", flush=True)

        if not img.exists():
            print("[MISSING]")
            failed += 1
            continue

        vlm = ollama_vision(img, model, build_prompt(fr["act"]))
        if vlm is None:
            print("[FAILED]")
            failed += 1
            continue

        tags_written = write_tags(conn, fr["frame_id"], vlm, force, dry_run)
        if tags_written == -1:
            print("[SKIP already tagged]")
            skipped += 1
        else:
            print(f"[+{tags_written} tags]")
            written += 1
            if not dry_run and i % 50 == 0:
                conn.commit()

    if not dry_run:
        conn.commit()

    print(f"\n  Tagged={written}  Skipped={skipped}  Failed={failed}")
    if dry_run:
        print("  DRY RUN — no writes. Remove --dry-run to apply.")


def build_caption_from_tags(conn: sqlite3.Connection, frame_id: int, act: str) -> str:
    """
    Assemble a LoRA training caption deterministically from frame_tag rows.
    Order: quality → act → camera → expression → framing → scene → act_category
    """
    rows = conn.execute("""
        SELECT tc.name, tt.term
        FROM frame_tag ft
        JOIN taxonomy_term tt ON ft.term_id = tt.term_id
        JOIN taxonomy_category tc ON tt.category_id = tc.category_id
        WHERE ft.frame_id = ?
        ORDER BY tc.name, tt.priority DESC
    """, (frame_id,)).fetchall()

    buckets: dict[str, list[str]] = {}
    for cat, term in rows:
        buckets.setdefault(cat, []).append(term.replace("_", " "))

    parts = []
    # quality first
    for t in buckets.get("image_quality", [])[:1]:
        parts.append(t)
    parts.append("photorealistic")
    # act
    parts.extend(buckets.get("act_type", [])[:2])
    # camera
    parts.extend(buckets.get("camera_interaction", [])[:2])
    # expression
    parts.extend(buckets.get("expression", [])[:2])
    # framing
    parts.extend(buckets.get("framing", [])[:1])
    # scene
    parts.extend(buckets.get("scene_context", [])[:2])
    # cum detail if present
    parts.extend(buckets.get("cum_geometry", [])[:2])
    # act category as anchor tag
    parts.append(act.replace("_", " "))

    return ", ".join(dict.fromkeys(parts))  # dedupe, preserve order


def cmd_caption(conn: sqlite3.Connection, acts: list[str] | None, n: int, model: str, force: bool, dry_run: bool):
    """Generate LoRA training captions from frame_tag rows and store in frame_caption.
    Tags are the source of truth — captions are assembled from existing taxonomy tags,
    not a second VLM call. Run --tag first to populate frame_tag rows.
    """
    # Only caption frames that have tags
    params = []
    where = ["ft_count.cnt > 0"]
    if acts:
        placeholders = ",".join("?" * len(acts))
        where.append(f"f.act_category IN ({placeholders})")
        params.extend(acts)
    if not force:
        where.append("f.frame_id NOT IN (SELECT frame_id FROM frame_caption)")

    where_sql = "WHERE " + " AND ".join(where)
    limit_sql = f"LIMIT {n}" if n > 0 else ""

    rows = conn.execute(f"""
        SELECT f.frame_id, f.path, f.filename, f.act_category, fs.total_score
        FROM ref_frame f
        JOIN frame_score fs ON f.frame_id = fs.frame_id
        JOIN (SELECT frame_id, COUNT(*) cnt FROM frame_tag GROUP BY frame_id) ft_count
            ON f.frame_id = ft_count.frame_id
        {where_sql}
        ORDER BY fs.total_score DESC
        {limit_sql}
    """, params).fetchall()

    total = len(rows)
    written = skipped = no_tags = 0

    print(f"\n[CAPTION] source=frame_tags  frames={total}  force={force}  dry_run={dry_run}")
    if total == 0:
        print("  No tagged frames found. Run --tag first to populate taxonomy tags.")
        return

    for i, (frame_id, path, filename, act, score) in enumerate(rows, 1):
        caption = build_caption_from_tags(conn, frame_id, act)
        if not caption:
            no_tags += 1
            continue

        print(f"  [{i:4d}/{total}] {act:20} → {caption[:70]}")
        if not dry_run:
            write_caption(conn, frame_id, caption, "tag_assembly", force, dry_run=False)
            written += 1
            if i % 100 == 0:
                conn.commit()
        else:
            written += 1

    if not dry_run:
        conn.commit()

    print(f"\n  Captioned={written}  No-tags={no_tags}")
    if dry_run:
        print("  DRY RUN — no writes. Remove --dry-run to apply.")


def cmd_stats(conn: sqlite3.Connection):
    """Show tagging and caption coverage per act."""
    print(f"\n{'Act':28}  {'Frames':>7}  {'VLM Tagged':>10}  {'Captioned':>10}  {'Tag Cov%':>8}  {'Cap Cov%':>8}")
    print("-" * 82)
    for act, total in conn.execute(
        "SELECT act_category, COUNT(*) FROM ref_frame GROUP BY act_category ORDER BY act_category"
    ):
        vlm_tagged = conn.execute("""
            SELECT COUNT(DISTINCT ft.frame_id) FROM frame_tag ft
            JOIN ref_frame rf ON ft.frame_id=rf.frame_id
            WHERE rf.act_category=? AND ft.tagger='ollama_vlm'
        """, (act,)).fetchone()[0]
        captioned = conn.execute("""
            SELECT COUNT(*) FROM frame_caption fc
            JOIN ref_frame rf ON fc.frame_id=rf.frame_id
            WHERE rf.act_category=?
        """, (act,)).fetchone()[0]
        tag_pct = f"{vlm_tagged/total*100:.0f}%" if total else "-"
        cap_pct = f"{captioned/total*100:.0f}%" if total else "-"
        print(f"  {(act or 'NULL'):26}  {total:7d}  {vlm_tagged:10d}  {captioned:10d}  {tag_pct:>8}  {cap_pct:>8}")


def cmd_export_captions(conn: sqlite3.Connection, acts: list[str] | None):
    """Write .txt caption sidecar files next to each frame image (for training scripts)."""
    params = []
    where = ""
    if acts:
        placeholders = ",".join("?" * len(acts))
        where = f"AND rf.act_category IN ({placeholders})"
        params = acts

    rows = conn.execute(f"""
        SELECT rf.path, fc.caption
        FROM frame_caption fc
        JOIN ref_frame rf ON fc.frame_id=rf.frame_id
        WHERE 1=1 {where}
    """, params).fetchall()

    written = 0
    for path, caption in rows:
        img = Path(path)
        if img.exists():
            img.with_suffix(".txt").write_text(caption, encoding="utf-8")
            written += 1

    print(f"Exported {written} caption sidecar .txt files.")


# ─── Entry point ──────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="Ollama vision tagger for NSFW training frames")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--eval",    action="store_true", help="Sample and display VLM output for inspection")
    mode.add_argument("--tag",     action="store_true", help="Write taxonomy tags to frame_tag")
    mode.add_argument("--caption", action="store_true", help="Generate LoRA captions to frame_caption")
    mode.add_argument("--export",  action="store_true", help="Write .txt caption sidecars next to frame images")
    mode.add_argument("--stats",   action="store_true", help="Show tagging/caption coverage")

    p.add_argument("--act",     metavar="ACT[,ACT]", help="Filter to act category/categories")
    p.add_argument("--all",     action="store_true",  help="Process all acts (no act filter)")
    p.add_argument("--n",       type=int, default=0,  help="Max frames to process (0=all, default 10 for --eval)")
    p.add_argument("--model",   default=DEFAULT_MODEL, help=f"Ollama model (default: {DEFAULT_MODEL})")
    p.add_argument("--force",   action="store_true",  help="Re-tag/re-caption even if already done")
    p.add_argument("--dry-run", action="store_true",  help="Show what would be written, no DB changes")
    args = p.parse_args()

    if not DB_PATH.exists():
        print(f"ERROR: DB not found: {DB_PATH}", file=sys.stderr)
        sys.exit(1)

    conn = sqlite3.connect(str(DB_PATH))

    acts = [a.strip() for a in args.act.split(",")] if args.act else None
    n = args.n if args.n > 0 else (10 if args.eval else 0)

    if args.stats:
        cmd_stats(conn)
    elif args.eval:
        cmd_eval(conn, acts, n, args.model)
    elif args.tag:
        cmd_tag(conn, acts, n, args.model, args.force, args.dry_run)
    elif args.caption:
        cmd_caption(conn, acts, n, args.model, args.force, args.dry_run)
    elif args.export:
        cmd_export_captions(conn, acts)

    conn.close()


if __name__ == "__main__":
    main()
