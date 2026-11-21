"""
frame_selector.py — Query scene_taxonomy.db and stage top frames into a training job folder.

Given a target act + optional performer + model type, selects the highest-scoring frames
and copies them into a structured job directory ready for kohya_ss / WAN I2V / manual review.

Output structure:
  data/training/jobs/<job_name>/
    images/
      <repeat>_<concept>/      # kohya_ss LORA convention
        frame_001.jpg
        frame_002.jpg
        ...
        frame_002.txt          # per-image caption (optional, --captions)
    wan_reference/             # top-1 frame for WAN I2V seed (--type i2v)
      reference.jpg
    _JOB_SUMMARY.txt           # prompts, LoRA recs, DB query, model metadata

Usage:
    python frame_selector.py --act cumwalk --n 40 --type lora
    python frame_selector.py --act blowbang_bukkake --performer "Ashley Adams" --n 30 --type lora
    python frame_selector.py --act cumwalk --type i2v          # stage WAN I2V reference image
    python frame_selector.py --act cumshot_facial --n 60 --type checkpoint --repeat 15
    python frame_selector.py --list                            # list available acts + performer counts
    python frame_selector.py --act onlyfans --dry-run         # preview selection, no copy
"""

import argparse
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB, TRAINING_ROOT

# ─── Paths ────────────────────────────────────────────────────────────────────
DB_PATH  = SCENE_TAXONOMY_DB

JOBS_DIR = TRAINING_ROOT / "jobs"

# ─── Model type configs ───────────────────────────────────────────────────────
MODEL_CONFIGS = {
    "lora": {
        "repeat":      10,     # kohya_ss default repeat count
        "min_frames":  20,     # warn if fewer
        "ideal_frames": 50,
        "resolution":  1024,   # output images should be this size (informational)
        "caption_ext": ".txt", # per-image caption files
    },
    "checkpoint": {
        "repeat":      5,
        "min_frames":  100,
        "ideal_frames": 300,
        "resolution":  768,
        "caption_ext": ".txt",
    },
    "i2v": {
        "repeat":      1,
        "min_frames":  1,
        "ideal_frames": 1,     # single reference image for WAN I2V seed
        "resolution":  1024,
        "caption_ext": None,
    },
}

# ─── Prompt templates (per model type, from ACT_DATA in eporner_ingest.py) ───
# Loaded dynamically from DB summary file — fallback if not found.
_FALLBACK_PROMPT = "photorealistic, explicit sexual content, high quality photography"


def open_db() -> sqlite3.Connection:
    if not DB_PATH.exists():
        print(f"ERROR: DB not found at {DB_PATH}", file=sys.stderr)
        sys.exit(1)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


# ─── Query helpers ────────────────────────────────────────────────────────────

def query_top_frames(
    conn: sqlite3.Connection,
    act: str,
    performer: str | None,
    n: int,
    min_size_kb: int = 30,
    mode: str = "character",
) -> list[sqlite3.Row]:
    """
    Return top-N rows ordered by the appropriate score column.
      character mode: camera_intimacy DESC, total_score DESC   (Character LoRA)
      act mode:       act_lora_score DESC, act_explicitness DESC (Sex Act LoRA)
    """
    params: list = [act, min_size_kb]

    performer_join = ""
    performer_clause = ""
    if performer:
        performer_join = "JOIN frame_model fm ON rf.frame_id = fm.frame_id"
        performer_clause = "AND lower(fm.model_name) LIKE lower(?)"
        params.append(f"%{performer}%")

    params.append(n)

    if mode == "act":
        score_filter = "fs.act_lora_score > 0"
        order_by     = "fs.act_lora_score DESC, fs.act_explicitness DESC"
    else:
        score_filter = "fs.total_score > 0"
        order_by     = "fs.camera_intimacy DESC, fs.total_score DESC"

    sql = f"""
        SELECT rf.frame_id, rf.path, rf.filename, rf.act_category,
               rf.timestamp_s, rf.file_size_kb,
               fs.camera_intimacy, fs.act_explicitness,
               fs.expression_score, fs.total_score,
               fs.act_lora_score
        FROM ref_frame rf
        {performer_join}
        LEFT JOIN frame_score fs ON rf.frame_id = fs.frame_id
        WHERE rf.act_category = ?
          AND rf.file_size_kb >= ?
          AND {score_filter}
          {performer_clause}
        ORDER BY {order_by}
        LIMIT ?
    """
    return conn.execute(sql, params).fetchall()


def query_available(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("""
        SELECT rf.act_category,
               COUNT(DISTINCT rf.frame_id)  total_frames,
               COUNT(DISTINCT fm.model_id)  performer_count,
               ROUND(AVG(fs.total_score),1) avg_score,
               ROUND(MAX(fs.camera_intimacy),1) top_cam
        FROM ref_frame rf
        LEFT JOIN frame_score fs ON rf.frame_id = fs.frame_id
        LEFT JOIN frame_model fm ON rf.frame_id = fm.frame_id
        WHERE fs.total_score > 0
        GROUP BY rf.act_category
        ORDER BY AVG(fs.camera_intimacy) DESC
    """).fetchall()


def query_performers_for_act(conn: sqlite3.Connection, act: str) -> list[tuple]:
    return conn.execute("""
        SELECT fm.model_name, COUNT(*) cnt
        FROM frame_model fm
        JOIN ref_frame rf ON fm.frame_id = rf.frame_id
        WHERE rf.act_category = ?
        GROUP BY fm.model_name
        ORDER BY cnt DESC
    """, (act,)).fetchall()


# ─── Job folder builder ───────────────────────────────────────────────────────

def make_job_name(act: str, performer: str | None, model_type: str) -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    perf_slug = performer.replace(" ", "_").lower() if performer else "all"
    return f"{ts}__{act}__{perf_slug}__{model_type}"


def build_caption(row: sqlite3.Row, act: str, performer: str | None) -> str:
    """Generate a simple training caption for a frame."""
    parts = []
    if performer:
        parts.append(f"({performer}:1.2)")
    # Base description from act category
    act_descs = {
        "cumwalk":          "woman walking covered in cum, laughing at camera, cum walk",
        "blowbang_bukkake": "woman receiving blowbang, multiple men, cum on face, direct eye contact",
        "cumshot_facial":   "woman receiving facial cumshot, cum on face, direct eye contact",
        "onlyfans":         "woman looking directly at camera, sultry seductive expression, intimate shot",
        "goon":             "explicit sexual content, PMV compilation style",
        "doggy":            "doggy style sex, penetration from behind, woman moaning",
        "blonde_natural":   "blonde woman with natural big tits, explicit sex",
        "blowjob":          "woman giving blowjob, oral sex, eye contact",
        "cowgirl":          "woman riding cowgirl position, explicit sex",
        "cumshot_facial":   "facial cumshot, cum on face, orgasm expression",
        "step_scenario":    "taboo roleplay sex scene, explicit content",
    }
    parts.append(act_descs.get(act, "explicit sexual content"))
    parts.append("photorealistic, high quality photography, sharp focus")
    return ", ".join(parts)


def load_prompts_from_summary(cat_dir: Path, model_type: str) -> dict:
    """Read WAN/SDXL/PONY prompts from _ACT_SUMMARY.txt if available."""
    summary = cat_dir / "_ACT_SUMMARY.txt"
    if not summary.exists():
        return {}
    text = summary.read_text(encoding="utf-8", errors="replace")
    prompts = {}
    # Extract WAN section
    if "## WAN PROMPT" in text:
        start = text.index("## WAN PROMPT") + len("## WAN PROMPT")
        end = text.index("##", start) if "##" in text[start:] else len(text)
        prompts["wan"] = text[start:end].strip().strip("=").strip()
    # Extract SDXL section
    if "## SDXL PROMPT" in text:
        start = text.index("## SDXL PROMPT") + len("## SDXL PROMPT")
        end = text.index("##", start) if "##" in text[start:] else len(text)
        prompts["sdxl"] = text[start:end].strip().strip("=").strip()
    # Extract PONY section
    if "## PONY PROMPT" in text:
        start = text.index("## PONY PROMPT") + len("## PONY PROMPT")
        end = text.index("##", start) if "##" in text[start:] else len(text)
        prompts["pony"] = text[start:end].strip().strip("=").strip()
    return prompts


def write_job_summary(
    job_dir: Path,
    act: str,
    performer: str | None,
    model_type: str,
    frames: list[sqlite3.Row],
    cfg: dict,
    prompts: dict,
    repeat: int,
    mode: str = "character",
):
    perf_str = performer or "all performers"
    concept_dir = f"{repeat}_{act}" + (f"_{performer.replace(' ','_').lower()}" if performer else "")
    mode_label = "Sex Act LoRA" if mode == "act" else "Character LoRA"

    if mode == "act":
        score_col = "act_lora_score"
        top_score = max(r["act_lora_score"] or 0 for r in frames)
        avg_score = sum(r["act_lora_score"] or 0 for r in frames) / len(frames)
        score_header = [
            f"  Top act_lora_score  : {top_score:.1f}",
            f"  Avg act_lora_score  : {avg_score:.1f}",
            f"  Avg act_explicitness: {sum(r['act_explicitness'] or 0 for r in frames)/len(frames):.1f}",
        ]
        frame_fmt = lambda r: f"cam={r['camera_intimacy']:.1f} act_lora={r['act_lora_score']:.1f}"
    else:
        score_col = "total_score"
        top_score = max(r["camera_intimacy"] or 0 for r in frames)
        avg_score = sum(r["camera_intimacy"] or 0 for r in frames) / len(frames)
        score_header = [
            f"  Top camera_intimacy : {top_score:.1f}",
            f"  Avg camera_intimacy : {avg_score:.1f}",
            f"  Top total_score     : {max(r['total_score'] or 0 for r in frames):.1f}",
            f"  Avg total_score     : {sum(r['total_score'] or 0 for r in frames)/len(frames):.1f}",
        ]
        frame_fmt = lambda r: f"cam={r['camera_intimacy']:.1f} tot={r['total_score']:.1f}"

    lines = [
        "=" * 70,
        f"TRAINING JOB SUMMARY",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "=" * 70,
        "",
        f"Act Category  : {act}",
        f"Performer     : {perf_str}",
        f"Model type    : {model_type}",
        f"LoRA mode     : {mode_label}",
        f"Frames staged : {len(frames)}",
        f"Ideal count   : {cfg['ideal_frames']}",
        f"Concept dir   : images/{concept_dir}/",
        "",
        "## FRAME SCORE SUMMARY",
        *score_header,
        "",
    ]

    if prompts:
        if "wan" in prompts:
            lines += ["## WAN 2.2 I2V PROMPT", "=" * 70, prompts["wan"], ""]
        if "sdxl" in prompts:
            lines += ["## SDXL PROMPT", "=" * 70, prompts["sdxl"], ""]
        if "pony" in prompts:
            lines += ["## PONY PROMPT", "=" * 70, prompts["pony"], ""]
    else:
        lines += [
            "## PROMPTS",
            "  (Run eporner_ingest.py to generate per-category _ACT_SUMMARY.txt with full prompts)",
        ]

    lines += [
        "",
        "## KOHYA_SS TRAINING CONFIG (LORA)",
        f"  pretrained_model     : <your base model>",
        f"  train_data_dir       : {job_dir}/images/",
        f"  output_dir           : <your output dir>",
        f"  resolution           : {cfg['resolution']},{cfg['resolution']}",
        f"  network_dim          : 32",
        f"  network_alpha        : 16",
        f"  learning_rate        : 1e-4",
        f"  max_train_epochs     : 10",
        f"  save_every_n_epochs  : 2",
        "",
        "## STAGED FRAMES",
    ]
    for i, r in enumerate(frames):
        lines.append(f"  [{i+1:03d}] {frame_fmt(r)}  {r['filename'][:55]}")

    (job_dir / "_JOB_SUMMARY.txt").write_text("\n".join(lines), encoding="utf-8")


# ─── Commands ─────────────────────────────────────────────────────────────────

def cmd_list(conn: sqlite3.Connection):
    rows = query_available(conn)
    print(f"\n{'Act Category':25}  {'Frames':>7}  {'Perfs':>5}  {'AvgScore':>9}  {'TopCam':>7}")
    print("-" * 65)
    for r in rows:
        print(f"  {r['act_category']:25}  {r['total_frames']:7d}  {r['performer_count']:5d}  "
              f"{r['avg_score']:9.1f}  {r['top_cam']:7.1f}")

    print(f"\nPerformer breakdown (training categories):\n")
    for act in ("cumwalk", "blowbang_bukkake", "cumshot_facial", "onlyfans"):
        perfs = conn.execute("""
            SELECT fm.model_name, COUNT(*) cnt FROM frame_model fm
            JOIN ref_frame rf ON fm.frame_id = rf.frame_id
            WHERE rf.act_category = ? GROUP BY fm.model_name ORDER BY cnt DESC
        """, (act,)).fetchall()
        if perfs:
            print(f"  {act}:")
            for p in perfs:
                print(f"    {p[0]:30}  {p[1]} frames")


def cmd_list_jobs(conn: sqlite3.Connection):
    rows = conn.execute("""
        SELECT tj.job_id, tj.job_name, tj.act, tj.performer, tj.model_type, tj.lora_mode,
               tj.frame_count, tj.created_at,
               ROUND(AVG(fs.total_score), 2) avg_char,
               ROUND(AVG(fs.act_lora_score), 2) avg_act
        FROM training_job tj
        LEFT JOIN job_frame jf ON tj.job_id = jf.job_id
        LEFT JOIN frame_score fs ON jf.frame_id = fs.frame_id
        GROUP BY tj.job_id
        ORDER BY tj.created_at DESC
    """).fetchall()
    if not rows:
        print("No training jobs recorded yet.")
        return
    print(f"\n{'Job':35}  {'Act':20}  {'Performer':20}  {'Type':6}  {'Mode':9}  "
          f"{'Frames':>6}  {'AvgChar':>7}  {'AvgAct':>6}  {'Created'}")
    print("-" * 135)
    for r in rows:
        perf = (r[3] or "all")[:20]
        print(f"  {r[1][:33]:35}  {(r[2] or ''):20}  {perf:20}  {(r[4] or ''):6}  "
              f"{(r[5] or ''):9}  {r[6] or 0:6d}  {r[8] or 0:7.2f}  {r[9] or 0:6.2f}  {r[7][:16]}")


def cmd_select(
    conn: sqlite3.Connection,
    act: str,
    performer: str | None,
    model_type: str,
    n: int,
    repeat: int,
    captions: bool,
    dry_run: bool,
    min_size_kb: int,
    mode: str = "character",
):
    cfg = MODEL_CONFIGS[model_type]
    effective_repeat = repeat or cfg["repeat"]

    # Special case: i2v always gets 1 frame
    if model_type == "i2v":
        n = 1

    frames = query_top_frames(conn, act, performer, n, min_size_kb, mode=mode)
    if not frames:
        if performer:
            print(f"ERROR: No frames found for act={act!r} performer={performer!r}")
            print("  Possible causes: performer not in frame_model, or no frames for this act.")
            hints = conn.execute("""
                SELECT DISTINCT fm.model_name
                FROM frame_model fm
                JOIN ref_frame rf ON fm.frame_id = rf.frame_id
                WHERE rf.act_category = ?
                ORDER BY fm.model_name
                LIMIT 10
            """, (act,)).fetchall()
            if hints:
                print(f"  Known performers for act={act!r}: {', '.join(r[0] for r in hints)}")
            else:
                print(f"  No performers linked for act={act!r} — run model_frame_linker.py --run")
        else:
            print(f"ERROR: No scored frames found for act={act!r}")
        sys.exit(1)

    print(f"\nSelected {len(frames)} frames  (requested {n})  mode={mode}")
    if mode == "act":
        print(f"  Top act_lora_score  : {frames[0]['act_lora_score']:.1f}")
        print(f"  Avg act_lora_score  : {sum(r['act_lora_score'] or 0 for r in frames)/len(frames):.1f}")
        print(f"  Avg act_explicitness: {sum(r['act_explicitness'] or 0 for r in frames)/len(frames):.1f}")
    else:
        print(f"  Top camera_intimacy : {frames[0]['camera_intimacy']:.1f}")
        print(f"  Avg camera_intimacy : {sum(r['camera_intimacy'] or 0 for r in frames)/len(frames):.1f}")

    if len(frames) < cfg["min_frames"]:
        print(f"  WARNING: {len(frames)} frames < minimum {cfg['min_frames']} for {model_type}")
    if len(frames) < cfg["ideal_frames"]:
        print(f"  NOTE: {len(frames)} frames < ideal {cfg['ideal_frames']} for {model_type} — consider --n {cfg['ideal_frames']}")

    if dry_run:
        print("\n  DRY RUN — no files copied")
        for i, r in enumerate(frames[:10]):
            if mode == "act":
                print(f"    [{i+1:02d}] act_lora={r['act_lora_score']:.1f} act_ex={r['act_explicitness']:.1f} {r['filename'][:50]}")
            else:
                print(f"    [{i+1:02d}] cam={r['camera_intimacy']:.1f} tot={r['total_score']:.1f} {r['filename'][:50]}")
        if len(frames) > 10:
            print(f"    ... ({len(frames)-10} more)")
        return

    # Build job directory
    job_name = make_job_name(act, performer, model_type)
    job_dir = JOBS_DIR / job_name
    perf_slug = performer.replace(" ", "_").lower() if performer else ""
    concept = f"{effective_repeat}_{act}" + (f"_{perf_slug}" if perf_slug else "")

    if model_type == "i2v":
        ref_dir = job_dir / "wan_reference"
        ref_dir.mkdir(parents=True, exist_ok=True)
        src = Path(frames[0]["path"])
        dst = ref_dir / "reference.jpg"
        shutil.copy2(str(src), str(dst))
        print(f"\n  WAN I2V reference staged: {dst}")
    else:
        images_dir = job_dir / "images" / concept
        images_dir.mkdir(parents=True, exist_ok=True)
        for i, row in enumerate(frames):
            src = Path(row["path"])
            if not src.exists():
                print(f"  WARN: source not found: {src}")
                continue
            dst = images_dir / f"frame_{i+1:03d}.jpg"
            shutil.copy2(str(src), str(dst))
            if captions and cfg["caption_ext"]:
                cap = build_caption(row, act, performer)
                (images_dir / f"frame_{i+1:03d}{cfg['caption_ext']}").write_text(cap, encoding="utf-8")

        print(f"\n  Staged {len(frames)} frames → {images_dir}")

    # Load prompts from _ACT_SUMMARY.txt
    training_cat_dir = TRAINING_ROOT / act
    prompts = load_prompts_from_summary(training_cat_dir, model_type)

    write_job_summary(job_dir, act, performer, model_type, frames, cfg, prompts, effective_repeat, mode=mode)
    print(f"  Job summary → {job_dir / '_JOB_SUMMARY.txt'}")
    print(f"  Job dir     → {job_dir}")

    # Write audit trail: training_job + job_frame rows
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT OR IGNORE INTO training_job
            (job_name, act, performer, model_type, lora_mode, frame_count, job_dir)
            VALUES (?,?,?,?,?,?,?)
        """, (job_name, act, performer, model_type, mode, len(frames), str(job_dir)))
        job_id = cur.execute(
            "SELECT job_id FROM training_job WHERE job_name=?", (job_name,)
        ).fetchone()[0]
        cur.executemany(
            "INSERT OR IGNORE INTO job_frame (job_id, frame_id) VALUES (?,?)",
            [(job_id, r["frame_id"]) for r in frames]
        )
        conn.commit()
        print(f"  Audit rows  → training_job.job_id={job_id}  job_frame={len(frames)} rows")
    except Exception as e:
        print(f"  WARN: audit insert failed: {e}")


# ─── Entry point ──────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="Select top frames and stage a training job")
    sub = p.add_subparsers(dest="cmd")

    # list
    sub.add_parser("--list", help="List available acts and performer counts")

    p.add_argument("--list",       action="store_true", help="List available acts")
    p.add_argument("--act",        metavar="CATEGORY",  help="Act category to select from")
    p.add_argument("--performer",  metavar="NAME",      help="Filter to a specific performer (partial match)")
    p.add_argument("--type",       choices=["lora", "checkpoint", "i2v"], default="lora",
                   help="Training job type (default: lora)")
    p.add_argument("--n",          type=int, default=None, help="Number of frames to select")
    p.add_argument("--repeat",     type=int, default=None, help="Kohya_ss repeat count (overrides default)")
    p.add_argument("--captions",   action="store_true",    help="Write per-image .txt caption files")
    p.add_argument("--dry-run",    action="store_true",    help="Preview only, no files copied")
    p.add_argument("--min-size-kb", type=int, default=30,  help="Minimum frame file size in KB (default 30)")
    p.add_argument("--mode",        choices=["character", "act"], default="character",
                   help="character=face/identity primary (Character LoRA); act=act geometry primary (Sex Act LoRA)")
    p.add_argument("--list-jobs",   action="store_true", help="List all training jobs with score summaries")
    args = p.parse_args()

    conn = open_db()

    if args.list_jobs:
        cmd_list_jobs(conn)
        conn.close()
        return

    if args.list:
        cmd_list(conn)
        conn.close()
        return

    if not args.act:
        p.print_help()
        sys.exit(1)

    # Default n by model type
    cfg = MODEL_CONFIGS.get(args.type, MODEL_CONFIGS["lora"])
    n = args.n or cfg["ideal_frames"]

    cmd_select(
        conn=conn,
        act=args.act,
        performer=args.performer,
        model_type=args.type,
        n=n,
        repeat=args.repeat,
        captions=args.captions,
        dry_run=args.dry_run,
        min_size_kb=args.min_size_kb,
        mode=args.mode,
    )
    conn.close()


if __name__ == "__main__":
    main()
