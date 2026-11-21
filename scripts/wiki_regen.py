"""
wiki_regen.py — Regenerate Best_Practices.md and Chromatic_ComfyUI_Memory.md from DB data.

Usage:
    python wiki_regen.py                         # regen both docs
    python wiki_regen.py --doc best_practices    # single doc
    python wiki_regen.py --dry-run               # print to stdout, no write
"""

from __future__ import annotations

import argparse
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    raise SystemExit("Missing PyYAML. Run: pip install pyyaml")

CONFIG_PATH = Path(__file__).resolve().parent / "pipeline_config.yaml"


def _load_config() -> dict:
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)


def _open(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def build_best_practices(cfg: dict) -> str:
    """Generate 00_ComfyUI_Best_Practices.md from model_compatibility + miga DBs."""
    compat_path = str(Path(cfg["miga_db"]).parent / "Models" / "model_compatibility.db")
    compat = _open(compat_path)
    miga = _open(cfg["miga_db"])
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    ckpt_rows = compat.execute("""
        SELECT c.filename,
               COUNT(e.id)          AS evals,
               AVG(e.numeric_score) AS avg_score
        FROM   evaluations e
        JOIN   generation_runs gr ON gr.id = e.run_id
        JOIN   checkpoints c      ON c.id  = gr.checkpoint_id
        GROUP  BY c.filename
        ORDER  BY avg_score DESC
        LIMIT  10
    """).fetchall()

    act_rows = miga.execute("""
        SELECT gr.run_name,
               rs.numeric_score,
               rs.letter_grade,
               gr.seed
        FROM   run_scores rs
        JOIN   generation_runs gr ON gr.id = rs.run_id
        WHERE  rs.scorer IN ('lmstudio','ollama','metadata')
        ORDER  BY rs.numeric_score DESC
        LIMIT  50
    """).fetchall()

    lines = [
        "# ComfyUI Best Practices",
        f"_Auto-generated: {ts}_\n",
        "## Top Checkpoints\n",
        "| Checkpoint | Evals | Avg Score |",
        "|-----------|-------|-----------|",
    ]
    for r in ckpt_rows:
        avg = r["avg_score"] if r["avg_score"] is not None else 0.0
        lines.append(f"| `{r['filename']}` | {r['evals']} | {avg:.2f} |")

    lines += [
        "\n## Top Runs by Act\n",
        "| Run | Grade | Score |",
        "|-----|-------|-------|",
    ]
    for r in act_rows:
        lines.append(
            f"| `{r['run_name']}` | {r['letter_grade']} | {r['numeric_score']:.1f} |"
        )

    compat.close()
    miga.close()
    return "\n".join(lines) + "\n"


def build_chromatic_memory(cfg: dict) -> str:
    """Generate Chromatic_ComfyUI_Memory.md from AI_REVIEW_HUB + miga."""
    hub = _open(cfg["review_hub_db"])
    miga = _open(cfg["miga_db"])
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    sessions = miga.execute("""
        SELECT session_name,
               COUNT(*)                                          AS runs,
               SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS done,
               MAX(started_at)                                   AS latest
        FROM   generation_runs
        WHERE  session_name IS NOT NULL AND session_name != ''
        GROUP  BY session_name
        ORDER  BY latest DESC
        LIMIT  20
    """).fetchall()

    top_images = hub.execute("""
        SELECT a.file_path, s.score_value, s.scorer_type, s.rationale
        FROM   scores s
        JOIN   assets a ON a.asset_id = s.asset_id
        WHERE  s.score_value >= 8.0
        ORDER  BY s.score_value DESC
        LIMIT  20
    """).fetchall()

    lines = [
        "# Chromatic ComfyUI Memory",
        f"_Auto-generated: {ts}_\n",
        "## Recent Sessions\n",
        "| Session | Runs | Completed | Latest |",
        "|---------|------|-----------|--------|",
    ]
    for r in sessions:
        lines.append(
            f"| `{r['session_name']}` | {r['runs']} | {r['done']} | {r['latest'] or '-'} |"
        )

    lines += [
        "\n## Top Scored Images (≥8.0)\n",
        "| File | Score | Scorer |",
        "|------|-------|--------|",
    ]
    for r in top_images:
        fname = Path(r["file_path"]).name if r["file_path"] else "-"
        lines.append(f"| `{fname}` | {r['score_value']:.1f} | {r['scorer_type']} |")

    hub.close()
    miga.close()
    return "\n".join(lines) + "\n"


def regen(doc: str = "all", dry_run: bool = False) -> dict[str, Path]:
    cfg = _load_config()
    docs_path = Path(cfg["harness_docs_path"])
    written: dict[str, Path] = {}

    docs_map: dict[str, tuple[str, object]] = {
        "best_practices": ("00_ComfyUI_Best_Practices.md", build_best_practices),
        "chromatic_memory": ("Chromatic_ComfyUI_Memory.md", build_chromatic_memory),
    }
    targets = list(docs_map.items()) if doc == "all" else [(doc, docs_map[doc])]

    for key, (filename, builder) in targets:
        content = builder(cfg)  # type: ignore[operator]
        dest = docs_path / filename
        if dry_run:
            print(f"\n=== {filename} (dry-run) ===\n{content[:500]}...")
        else:
            dest.write_text(content, encoding="utf-8")
            print(f"Written: {dest}")
            written[key] = dest

    return written


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--doc",
        default="all",
        choices=["all", "best_practices", "chromatic_memory"],
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    regen(args.doc, args.dry_run)
