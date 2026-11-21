"""
pipeline.py — Post-generation image processing pipeline.

Usage:
    python pipeline.py                        # process all unscored images
    python pipeline.py --session may24-round2 # session-scoped run
    python pipeline.py --dry-run              # preview stages, no writes
    python pipeline.py --stage scan           # run single stage only
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    raise SystemExit("Missing PyYAML. Run: pip install pyyaml")

CONFIG_PATH = Path(__file__).resolve().parent / "pipeline_config.yaml"


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Load pipeline_config.yaml. Returns dict with all keys."""
    with open(path) as f:
        return yaml.safe_load(f)


def idle_check(comfyui_url: str) -> bool:
    """Return True if ComfyUI queue is empty (safe to score)."""
    import urllib.request

    try:
        with urllib.request.urlopen(f"{comfyui_url}/queue", timeout=5) as r:
            q = json.loads(r.read())
        return (
            len(q.get("queue_running", [])) == 0
            and len(q.get("queue_pending", [])) == 0
        )
    except Exception:
        return True  # if ComfyUI unreachable, treat as idle (offline session)


def scan_unscored(out_dir: Path, already_scored: set[str]) -> list[Path]:
    """Return PNGs not in already_scored, newest first (LIFO)."""
    pngs = [
        p
        for p in out_dir.rglob("*.png")
        if p.name not in already_scored and "archive" not in p.parts
    ]
    return sorted(pngs, key=lambda p: p.stat().st_mtime, reverse=True)


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def db_write_review_hub(hub_db: Path, img_path: Path, result) -> str:
    """Insert asset + score into AI_REVIEW_HUB. Returns asset_id."""
    conn = sqlite3.connect(str(hub_db))
    conn.execute("PRAGMA journal_mode=WAL")
    ts = _now_iso()
    asset_id = f"pipeline_{img_path.stem}_{ts[:10].replace('-', '')}"
    run_id = f"run_pipeline_{img_path.stem}"

    conn.execute(
        "INSERT OR IGNORE INTO runs (run_id, source_system, workflow_name, created_at, metadata_json) VALUES (?,?,?,?,?)",
        (run_id, "act_sweep", "pipeline", ts, "{}"),
    )
    conn.execute(
        "INSERT OR IGNORE INTO assets (asset_id, run_id, file_path, created_at, metadata_json) VALUES (?,?,?,?,?)",
        (asset_id, run_id, str(img_path), ts, "{}"),
    )
    conn.execute(
        """INSERT INTO scores
           (asset_id, scorer_id, scorer_type, score_value, score_scale,
            confidence, rationale, labels_json, created_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (
            asset_id,
            f"pipeline:{result.scorer_type}",
            result.scorer_type,
            result.score_value,
            "0-10",
            result.confidence,
            result.rationale,
            json.dumps(result.dimensions),
            ts,
        ),
    )
    conn.commit()
    conn.close()
    return asset_id


def db_write_miga(miga_db: Path, img_path: Path, result) -> None:
    """Write score to miga.db run_scores, matching by output_path filename."""
    conn = sqlite3.connect(str(miga_db))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT id FROM generation_runs WHERE output_path LIKE ? AND status='completed'",
        (f"%{img_path.name}%",),
    ).fetchone()
    if not row:
        conn.close()
        return
    conn.execute(
        """INSERT OR IGNORE INTO run_scores
           (run_id, scorer, model_used, letter_grade, numeric_score,
            dimensions, notes, scored_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (
            row["id"],
            result.scorer_type,
            result.model_used,
            result.letter_grade,
            result.score_value,
            json.dumps(result.dimensions),
            result.rationale,
            _now_iso(),
        ),
    )
    conn.commit()
    conn.close()


def lifecycle_update(hub_db: Path, asset_id: str, new_state: str) -> None:
    """Set review_queue.queue_state for asset_id. Upserts if missing."""
    conn = sqlite3.connect(str(hub_db))
    conn.execute("PRAGMA journal_mode=WAL")
    existing = conn.execute(
        "SELECT queue_id FROM review_queue WHERE asset_id=?", (asset_id,)
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE review_queue SET queue_state=?, updated_at=? WHERE asset_id=?",
            (new_state, _now_iso(), asset_id),
        )
    else:
        conn.execute(
            "INSERT INTO review_queue (asset_id, queue_state, priority, updated_at) VALUES (?,?,?,?)",
            (asset_id, new_state, 0, _now_iso()),
        )
    conn.commit()
    conn.close()


def _disk_free_gb(path: Path) -> float:
    return shutil.disk_usage(str(path)).free / (1024**3)


def archive_check(out_dir: Path, after_days: int, threshold_gb: float) -> list[Path]:
    """Move qualifying images to archive/YYYY-MM/. Returns list of moved paths."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=after_days)
    low_disk = _disk_free_gb(out_dir) < threshold_gb
    moved = []
    for png in out_dir.rglob("*.png"):
        if "archive" in png.parts:
            continue
        mtime = datetime.fromtimestamp(png.stat().st_mtime, tz=timezone.utc)
        if mtime < cutoff or low_disk:
            month_dir = out_dir / "archive" / mtime.strftime("%Y-%m")
            month_dir.mkdir(parents=True, exist_ok=True)
            dest = month_dir / png.name
            shutil.move(str(png), str(dest))
            moved.append(dest)
    return moved


def git_commit(repo_path: Path, files: list[Path], message: str) -> bool:
    """Stage files and commit. Returns True on success."""
    try:
        for f in files:
            subprocess.run(
                ["git", "-C", str(repo_path), "add", str(f)],
                check=True,
                capture_output=True,
            )
        result = subprocess.run(
            ["git", "-C", str(repo_path), "commit", "-m", message],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            print(f"  git commit: {message}")
            return True
        if "nothing to commit" in result.stdout:
            print("  git: nothing to commit")
            return True
        print(f"  git error: {result.stderr}")
        return False
    except Exception as e:
        print(f"  git_commit failed: {e}")
        return False


def _get_scored_filenames(hub_db: Path) -> set[str]:
    """Return set of image filenames already scored in review_hub."""
    try:
        conn = sqlite3.connect(str(hub_db))
        rows = conn.execute("SELECT file_path FROM assets").fetchall()
        conn.close()
        return {Path(r[0]).name for r in rows}
    except Exception:
        return set()


def run(
    session: str | None = None, dry_run: bool = False, stage: str | None = None
) -> dict:
    """Execute all 8 pipeline stages. Returns summary dict."""
    cfg = load_config()
    out_dir = Path(cfg["out_dir"])
    hub_db = Path(cfg["review_hub_db"])
    miga_db = Path(cfg["miga_db"])
    harness_repo = Path(cfg["harness_repo"])
    docs_path = Path(cfg["harness_docs_path"])
    summary: dict = {"scored": 0, "archived": 0, "errors": []}

    # Stage 1: idle_check
    if stage in (None, "idle_check"):
        if not idle_check(cfg["comfyui_url"]):
            print("[pipeline] ComfyUI queue not empty — aborting")
            return summary

    # Stage 2: scan
    already_scored = _get_scored_filenames(hub_db)
    images = scan_unscored(out_dir, already_scored)
    if session:
        try:
            conn = sqlite3.connect(str(miga_db))
            rows = conn.execute(
                "SELECT output_path FROM generation_runs WHERE session_name=? AND status='completed' AND output_path IS NOT NULL",
                (session,),
            ).fetchall()
            conn.close()
            session_names = {Path(r[0]).name for r in rows if r[0]}
            images = [p for p in images if p.name in session_names]
        except Exception:
            pass
    print(f"[pipeline] {len(images)} images to score (LIFO)")
    if not images:
        print("[pipeline] nothing to score — running wiki_regen only")

    # Stages 3–5: score + db_write + lifecycle
    if stage in (None, "score") and not dry_run:
        from scorer import pick_scorer, score_image

        scorer_name = pick_scorer(
            cfg["lmstudio_url"], cfg["ollama_url"], cfg["scorer_priority"]
        )
        print(f"[pipeline] scorer: {scorer_name}")
        for img in images:
            print(f"  scoring {img.name}...", end="", flush=True)
            try:
                result = score_image(
                    img, scorer_name, cfg["lmstudio_url"], cfg["ollama_url"]
                )
                asset_id = db_write_review_hub(hub_db, img, result)
                db_write_miga(miga_db, img, result)
                lifecycle_update(hub_db, asset_id, "scored")
                summary["scored"] += 1
                print(f" {result.letter_grade} ({result.score_value:.1f})")
            except Exception as e:
                summary["errors"].append(str(e))
                print(f" ERROR: {e}")

    # Stage 5b: intelligence ingest + correlate
    if stage in (None, "score") and not dry_run and summary["scored"] > 0:
        try:
            from insight_daemon import cmd_ingest, cmd_correlate

            ingested = cmd_ingest(session=session)
            if ingested > 0:
                cmd_correlate()
                print(
                    f"[pipeline] intelligence: {ingested} runs ingested, correlations updated"
                )
        except Exception as _ie:
            print(f"[pipeline] intelligence hook skipped: {_ie}")

    # Stage 6: archive_check
    if stage in (None, "archive") and not dry_run:
        moved = archive_check(
            out_dir, cfg["archive_after_days"], cfg["archive_disk_threshold_gb"]
        )
        summary["archived"] = len(moved)
        if moved:
            print(f"[pipeline] archived {len(moved)} images")

    # Stage 7: wiki_regen
    if stage in (None, "wiki"):
        from wiki_regen import regen

        wiki_files = list(regen(dry_run=dry_run).values())
    else:
        wiki_files = []

    # Stage 8: git_commit
    if stage in (None, "git") and not dry_run and wiki_files:
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
        git_commit(harness_repo, wiki_files, f"chore(wiki): auto-regen docs [{ts}]")

    print(
        f"[pipeline] done — scored:{summary['scored']} archived:{summary['archived']} errors:{len(summary['errors'])}"
    )
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--stage",
        default=None,
        choices=["idle_check", "scan", "score", "archive", "wiki", "git"],
    )
    args = parser.parse_args()
    run(session=args.session, dry_run=args.dry_run, stage=args.stage)
