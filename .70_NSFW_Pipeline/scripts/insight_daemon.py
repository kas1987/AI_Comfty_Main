"""
insight_daemon.py — CLI for the generation intelligence layer.

Usage:
    python insight_daemon.py ingest [--session X] [--dry-run]
    python insight_daemon.py correlate
    python insight_daemon.py findings [--act ACT] [--min-conf 0.5] [--limit 20]
    python insight_daemon.py log [--limit 20]
    python insight_daemon.py watch [--interval 60]
    python insight_daemon.py sample-folder FOLDER [--n 10] [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
sys.path.insert(0, str(_SCRIPTS))
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

try:
    import yaml
except ImportError:
    raise SystemExit("pip install pyyaml")

CONFIG_PATH = Path(__file__).resolve().parent / "pipeline_config.yaml"
EVENTS_LOG = Path(__file__).resolve().parent / "intelligence_events.jsonl"


def _cfg() -> dict:
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)


def _act_from_run_name(run_name: str) -> str | None:
    acts = [
        "dap_side",
        "dap",
        "anal",
        "doggy",
        "missionary",
        "cowgirl",
        "blowjob",
        "titjob",
        "creampie",
        "facial",
    ]
    for a in acts:
        if (run_name or "").startswith(a):
            return a
    return None


def _act_from_path(path: Path) -> str | None:
    return _act_from_run_name(path.stem)


def _extract_comfyui_meta(img_path: Path) -> dict:
    """Parse ComfyUI prompt JSON embedded in PNG metadata.

    Returns a dict with all generation parameters needed for correlation
    and regeneration: checkpoint, lora_stack, cfg_scale, steps, sampler,
    scheduler, seed, width, height, positive_prompt, negative_prompt.
    Falls back to empty/None values on any failure.
    """
    result: dict = {
        "checkpoint": "",
        "lora_stack": [],
        "cfg_scale": None,
        "steps": None,
        "sampler": None,
        "scheduler": None,
        "seed": None,
        "width": None,
        "height": None,
        "positive_prompt": "",
        "negative_prompt": "",
    }
    try:
        from PIL import Image as _Image

        img = _Image.open(str(img_path))
        raw = img.info.get("prompt") or img.info.get("workflow")
        if not raw:
            # Try to get image dimensions even without metadata
            result["width"], result["height"] = img.size
            return result
        result["width"], result["height"] = img.size
        import json as _json

        prompt = _json.loads(raw)
    except Exception:
        return result

    # Build node map by class_type
    nodes_by_type: dict[str, list[dict]] = {}
    for node in prompt.values():
        ct = node.get("class_type", "")
        nodes_by_type.setdefault(ct, []).append(node)

    # Checkpoint
    for node in nodes_by_type.get("CheckpointLoaderSimple", []):
        name = node.get("inputs", {}).get("ckpt_name", "")
        if name:
            result["checkpoint"] = Path(name).name
            break

    # LoRA stack
    loras = []
    for node in nodes_by_type.get("LoraLoader", []):
        inp = node.get("inputs", {})
        lname = inp.get("lora_name", "")
        if lname:
            loras.append(
                {
                    "name": Path(lname).name,
                    "weight_model": inp.get("strength_model", 1.0),
                    "weight_clip": inp.get("strength_clip", 1.0),
                }
            )
    result["lora_stack"] = loras

    # KSampler — seed, cfg, steps, sampler, scheduler, positive/negative prompts
    for node in nodes_by_type.get("KSampler", []) + nodes_by_type.get(
        "KSamplerAdvanced", []
    ):
        inp = node.get("inputs", {})
        result["cfg_scale"] = inp.get("cfg")
        result["steps"] = inp.get("steps")
        result["sampler"] = inp.get("sampler_name")
        result["scheduler"] = inp.get("scheduler")
        result["seed"] = inp.get("seed") or inp.get("noise_seed")
        pos_ref = inp.get("positive")
        neg_ref = inp.get("negative")
        if isinstance(pos_ref, list) and len(pos_ref) == 2:
            pos_node = prompt.get(str(pos_ref[0]), {})
            result["positive_prompt"] = pos_node.get("inputs", {}).get("text", "")
        if isinstance(neg_ref, list) and len(neg_ref) == 2:
            neg_node = prompt.get(str(neg_ref[0]), {})
            result["negative_prompt"] = neg_node.get("inputs", {}).get("text", "")
        break

    # EmptyLatentImage — width/height override (more reliable than PIL for cropped exports)
    for node in nodes_by_type.get("EmptyLatentImage", []):
        inp = node.get("inputs", {})
        if inp.get("width"):
            result["width"] = inp["width"]
        if inp.get("height"):
            result["height"] = inp["height"]
        break

    return result


def _store_run_metadata(
    db: Path,
    run_id: str,
    source: str,
    act: str | None,
    score: float,
    meta: dict,
    img_path: Path | None = None,
    folder: str = "",
) -> None:
    """Upsert full generation parameters into run_metadata for re-seeding."""
    import json as _json
    from datetime import datetime, timezone

    conn = sqlite3.connect(str(db))
    conn.execute("PRAGMA journal_mode=WAL")
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn.execute(
        """INSERT OR REPLACE INTO run_metadata
           (run_id, source, act, score, seed, checkpoint, lora_stack_json,
            cfg_scale, steps, sampler, scheduler, width, height,
            positive_prompt, negative_prompt, img_path, folder, recorded_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            run_id,
            source,
            act,
            score,
            meta.get("seed"),
            meta.get("checkpoint") or "",
            _json.dumps(meta.get("lora_stack") or []),
            meta.get("cfg_scale"),
            meta.get("steps"),
            meta.get("sampler") or "",
            meta.get("scheduler") or "",
            meta.get("width"),
            meta.get("height"),
            meta.get("positive_prompt") or "",
            meta.get("negative_prompt") or "",
            str(img_path) if img_path else "",
            folder,
            ts,
        ),
    )
    conn.commit()
    conn.close()


def cmd_ingest(session: str | None = None, dry_run: bool = False) -> int:
    from correlation_engine import ingest_run
    from feature_extractor import extract_features
    from gen_intelligence_db import init_db

    cfg = _cfg()
    db = init_db(Path(cfg["intelligence_db"]))
    miga = sqlite3.connect(cfg["miga_db"])
    miga.row_factory = sqlite3.Row

    q = """
        SELECT gr.id, gr.run_name, gr.checkpoint_id, gr.lora_stack,
               gr.positive_prompt, gr.negative_prompt, gr.seed,
               gr.cfg_scale, gr.steps, gr.sampler, gr.output_path,
               gr.metadata, gr.session_name,
               rs.numeric_score
        FROM   generation_runs gr
        JOIN   run_scores rs ON rs.run_id = gr.id
        WHERE  gr.status = 'completed' AND rs.numeric_score IS NOT NULL
    """
    params: list = []
    if session:
        q += " AND gr.session_name = ?"
        params.append(session)

    rows = miga.execute(q, params).fetchall()

    try:
        ckpt_map = {
            r[0]: r[1]
            for r in miga.execute("SELECT id, filename FROM checkpoints").fetchall()
        }
    except Exception:
        ckpt_map = {}

    total = len(rows)
    ingested = 0
    for row in rows:
        act = _act_from_run_name(row["run_name"] or "")
        meta: dict = {}
        try:
            meta = json.loads(row["metadata"] or "{}")
        except Exception:
            pass

        lora_stack = []
        try:
            lora_stack = json.loads(row["lora_stack"] or "[]")
        except Exception:
            pass

        checkpoint = ckpt_map.get(row["checkpoint_id"]) or meta.get("checkpoint", "")
        scheduler = meta.get("scheduler", "")
        run_dict = {
            "checkpoint": checkpoint,
            "lora_stack": lora_stack,
            "cfg_scale": row["cfg_scale"],
            "steps": row["steps"],
            "sampler": row["sampler"],
            "positive_prompt": row["positive_prompt"] or "",
            "act": act,
        }
        features = extract_features(run_dict)
        run_id = f"miga:{row['id']}"
        if not dry_run:
            n = ingest_run(db, run_id, features, row["numeric_score"], act, "miga")
            if n > 0:
                ingested += 1
            # Try to get width/height from output image if available
            img_path = Path(row["output_path"]) if row["output_path"] else None
            width = height = None
            if img_path and img_path.exists():
                try:
                    from PIL import Image as _PilImg

                    with _PilImg.open(str(img_path)) as _im:
                        width, height = _im.size
                except Exception:
                    pass
            _store_run_metadata(
                db,
                run_id,
                "miga",
                act,
                row["numeric_score"],
                {
                    "checkpoint": checkpoint,
                    "lora_stack": lora_stack,
                    "cfg_scale": row["cfg_scale"],
                    "steps": row["steps"],
                    "sampler": row["sampler"],
                    "scheduler": scheduler,
                    "seed": row["seed"] if row["seed"] else None,
                    "width": width,
                    "height": height,
                    "positive_prompt": row["positive_prompt"] or "",
                    "negative_prompt": row["negative_prompt"] or "",
                    # prompt_parts live on the miga row metadata; not a run_metadata column
                    "prompt_parts": meta.get("prompt_parts"),
                },
                img_path,
                "",
            )

    miga.close()
    already = total - ingested
    print(f"[ingest] {ingested}/{total} runs ingested ({already} already done)")
    if not dry_run and ingested > 0:
        print("[ingest] run 'correlate' to refresh findings")
    return ingested


def cmd_correlate() -> int:
    from correlation_engine import compute_correlations
    from gen_intelligence_db import init_db

    cfg = _cfg()
    db = init_db(Path(cfg["intelligence_db"]))
    n = compute_correlations(db)
    print(f"[correlate] {n} correlation rows updated")
    return n


def cmd_findings(
    act: str | None = None, min_conf: float = 0.5, limit: int = 20
) -> None:
    from correlation_engine import ConfidenceLevel, get_findings
    from gen_intelligence_db import init_db

    cfg = _cfg()
    db = init_db(Path(cfg["intelligence_db"]))
    findings = get_findings(db, min_confidence=min_conf, act=act, limit=limit)
    if not findings:
        print("[findings] No findings yet — run: insight_daemon.py ingest && correlate")
        return
    header = f"{'TYPE':<14} {'VALUE':<42} {'ACT':<12} {'MEAN':>6} {'LIFT':>6} {'N':>5} {'CONF'}"
    print(f"\n{header}")
    print("-" * 98)
    for f in findings:
        conf_label = ConfidenceLevel.from_score(f["confidence"]).label
        lift_str = f"{f['lift']:+.2f}"
        val = f["feature_value"][:42]
        print(
            f"{f['feature_type']:<14} {val:<42} {(f['act'] or 'global'):<12} "
            f"{f['mean_score']:>6.2f} {lift_str:>6} {f['sample_count']:>5} {conf_label}"
        )


def cmd_log(limit: int = 20) -> None:
    cfg = _cfg()
    db_path = Path(cfg["intelligence_db"])
    if not db_path.exists():
        print("[log] No intelligence DB yet — run ingest first")
        return
    conn = sqlite3.connect(str(db_path))
    rows = conn.execute(
        "SELECT run_id, source, ingested_at, features_extracted"
        " FROM ingest_log ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    if not rows:
        print("[log] No ingest history yet")
        return
    print(f"{'RUN_ID':<38} {'SOURCE':<10} {'INGESTED_AT':<22} {'FEATURES':>8}")
    print("-" * 82)
    for r in rows:
        print(f"{r[0]:<38} {r[1]:<10} {r[2]:<22} {r[3]:>8}")


def cmd_sample_folder(
    folder: str, n: int = 10, dry_run: bool = False, scorer_name: str | None = None
) -> None:
    """Score a sample of N images from a folder to bootstrap intelligence data.

    Selects up to N images spread across the folder (not just first N),
    scores them, and ingests into gen_intelligence.db.
    """
    from correlation_engine import compute_correlations, ingest_run
    from feature_extractor import extract_features
    from gen_intelligence_db import init_db
    from scorer import pick_scorer, score_image

    cfg = _cfg()
    hub_db = Path(cfg["review_hub_db"])

    folder_path = Path(folder)
    if not folder_path.exists():
        print(f"[sample] Folder not found: {folder_path}")
        return

    all_pngs = sorted(
        [p for p in folder_path.rglob("*.png") if "archive" not in p.parts],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not all_pngs:
        print(f"[sample] No PNGs found in {folder_path}")
        return

    # Spread sample evenly across the folder's date range
    if len(all_pngs) <= n:
        sample = all_pngs
    else:
        step = len(all_pngs) / n
        sample = [all_pngs[int(i * step)] for i in range(n)]

    print(
        f"[sample] {len(sample)}/{len(all_pngs)} images selected from {folder_path.name}"
    )

    if dry_run:
        for p in sample:
            print(f"  would score: {p.name}")
        return

    if scorer_name is None:
        scorer_name = pick_scorer(
            cfg["lmstudio_url"], cfg["ollama_url"], cfg["scorer_priority"]
        )
    print(f"[sample] scorer: {scorer_name}")

    db = init_db(Path(cfg["intelligence_db"]))
    scored = ingested = 0
    for img in sample:
        act = _act_from_path(img)
        result = score_image(img, scorer_name, cfg["lmstudio_url"], cfg["ollama_url"])
        scored += 1
        print(f"  {img.name}: {result.letter_grade} ({result.score_value})")

        # Prefer queue-time miga row; PNG recovery only when no row exists
        from comfyui_harness.run_record import record_for_insight

        rec = record_for_insight(img, db_path=Path(cfg["miga_db"]))
        meta = {
            "checkpoint": rec.get("checkpoint") or "",
            "lora_stack": rec.get("lora_stack") or [],
            "cfg_scale": rec.get("cfg_scale"),
            "steps": rec.get("steps"),
            "sampler": rec.get("sampler") or "",
            "scheduler": rec.get("scheduler") or "",
            "seed": rec.get("seed"),
            "width": rec.get("width"),
            "height": rec.get("height"),
            "positive_prompt": rec.get("positive_prompt") or "",
            "negative_prompt": rec.get("negative_prompt") or "",
            "prompt_parts": rec.get("prompt_parts"),
            "record_source": rec.get("source"),
        }
        if meta["width"] is None or meta["height"] is None:
            legacy = _extract_comfyui_meta(img)
            meta["width"] = meta["width"] or legacy.get("width")
            meta["height"] = meta["height"] or legacy.get("height")
            if not meta["checkpoint"]:
                meta["checkpoint"] = legacy.get("checkpoint") or ""
            if not meta["positive_prompt"]:
                meta["positive_prompt"] = legacy.get("positive_prompt") or ""
        run_dict = {**meta, "act": act}
        features = extract_features(run_dict)
        if act and ("act", act) not in features:
            features.append(("act", act))
        features.append(("folder", folder_path.name))

        run_id = f"sample:{img.stem}"
        n_ingested = ingest_run(
            db,
            run_id,
            features,
            result.score_value,
            act,
            f"sample:{folder_path.name}",
        )
        if n_ingested > 0:
            ingested += 1
        # Always upsert full metadata for re-generation reference
        _store_run_metadata(
            db,
            run_id,
            f"sample:{folder_path.name}",
            act,
            result.score_value,
            meta,
            img,
            folder_path.name,
        )

    compute_correlations(db)
    print(f"[sample] scored={scored} ingested={ingested} correlations updated")


def cmd_top_seeds(
    act: str | None = None, min_score: float = 8.0, limit: int = 20
) -> None:
    """Print highest-scoring runs with full params for re-generation."""
    import json

    cfg = _cfg()
    db_path = Path(cfg["intelligence_db"])
    if not db_path.exists():
        print("[top-seeds] No intelligence DB yet — run sample-folder first")
        return
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    q = "SELECT * FROM run_metadata WHERE score >= ?"
    params: list = [min_score]
    if act:
        q += " AND act = ?"
        params.append(act)
    q += " ORDER BY score DESC, seed LIMIT ?"
    params.append(limit)
    rows = conn.execute(q, params).fetchall()
    conn.close()
    if not rows:
        print(f"[top-seeds] No runs with score >= {min_score}")
        return
    print(
        f"\n{'SCORE':>5} {'ACT':<10} {'SEED':>8} {'CHECKPOINT':<35} {'CFG':>4} {'STEPS':>5} {'SAMPLER':<15} SIZE"
    )
    print("-" * 110)
    for r in rows:
        loras = json.loads(r["lora_stack_json"] or "[]")
        lora_names = [l["name"] for l in loras]
        size = f"{r['width']}x{r['height']}" if r["width"] else "?"
        print(
            f"{r['score']:>5.1f} {(r['act'] or 'global'):<10} {str(r['seed'] or '?'):>8} "
            f"{(r['checkpoint'] or '?')[:35]:<35} {str(r['cfg_scale'] or '?'):>4} "
            f"{str(r['steps'] or '?'):>5} {(r['sampler'] or '?'):<15} {size}"
        )
        if lora_names:
            print(f"       loras: {', '.join(lora_names)}")


def cmd_watch(interval: int = 60) -> None:
    print(f"[watch] polling every {interval}s — Ctrl+C to stop")
    while True:
        try:
            n = cmd_ingest()
            if n > 0:
                cmd_correlate()
        except Exception as e:
            print(f"[watch] error: {e}")
        time.sleep(interval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generation intelligence CLI")
    sub = parser.add_subparsers(dest="cmd")

    p_ingest = sub.add_parser("ingest", help="Ingest scored miga runs")
    p_ingest.add_argument("--session", default=None)
    p_ingest.add_argument("--dry-run", action="store_true")

    sub.add_parser("correlate", help="Recompute correlation table")

    p_findings = sub.add_parser("findings", help="Print current findings")
    p_findings.add_argument("--act", default=None)
    p_findings.add_argument("--min-conf", type=float, default=0.5)
    p_findings.add_argument("--limit", type=int, default=20)

    p_log = sub.add_parser("log", help="Show ingest history")
    p_log.add_argument("--limit", type=int, default=20)

    p_watch = sub.add_parser("watch", help="Continuous ingest loop")
    p_watch.add_argument("--interval", type=int, default=60)

    p_sample = sub.add_parser(
        "sample-folder", help="Score N sample images from a folder"
    )
    p_sample.add_argument("folder")
    p_sample.add_argument("--n", type=int, default=10)
    p_sample.add_argument("--dry-run", action="store_true")
    p_sample.add_argument("--scorer", default=None)

    p_top = sub.add_parser("top-seeds", help="Show highest-scoring runs for re-seeding")
    p_top.add_argument("--act", default=None)
    p_top.add_argument("--min-score", type=float, default=8.0)
    p_top.add_argument("--limit", type=int, default=20)

    args = parser.parse_args()

    if args.cmd == "ingest":
        cmd_ingest(args.session, args.dry_run)
    elif args.cmd == "correlate":
        cmd_correlate()
    elif args.cmd == "findings":
        cmd_findings(args.act, args.min_conf, args.limit)
    elif args.cmd == "log":
        cmd_log(args.limit)
    elif args.cmd == "watch":
        cmd_watch(args.interval)
    elif args.cmd == "sample-folder":
        cmd_sample_folder(args.folder, args.n, args.dry_run, args.scorer)
    elif args.cmd == "top-seeds":
        cmd_top_seeds(args.act, args.min_score, args.limit)
    else:
        parser.print_help()
