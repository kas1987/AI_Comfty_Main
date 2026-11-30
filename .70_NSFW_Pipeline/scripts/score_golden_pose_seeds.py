#!/usr/bin/env python3
"""Auto-score golden pose seed sweep runs into miga via score_evidence.

Rubric (0-10): eth_readability, breast_hang, anatomy, pose_ok, overall.

Usage:
  python score_golden_pose_seeds.py --dry-run
  python score_golden_pose_seeds.py --limit 20
  python score_golden_pose_seeds.py --watch --poll-seconds 60
  python score_golden_pose_seeds.py --session-prefix ee_pose_bg_seeds
"""
from __future__ import annotations

import argparse
import base64
import json
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from comfyui_harness.generation_run import GenerationRuns, HttpComfyClient  # noqa: E402
from comfyui_harness.paths import MATRIX_SEEDS_OUT  # noqa: E402
from comfyui_harness.score_evidence import Evidence, record_evidence  # noqa: E402
from db_paths import MIGA_DB  # noqa: E402

OLLAMA = "http://127.0.0.1:11434"
LMSTUDIO = "http://127.0.0.1:1234"
MATRIX_DIR = _PIPELINE / "manual_analysis" / "matrices" / "ee_pose_bg_seeds"

RUBRIC_PROMPT = """You are grading an AI-generated photoreal adult image for a seed library.

Score ONLY these traits from 0-10 (integers or one decimal):
- eth_readability: ethnicity/face family matches the intended subject (skin/hair/features readable)
- breast_hang: natural soft hang — teardrop/pendulous/saggy look; penalize perky, implants, lifted, balloon
- anatomy: hands, limbs, torso coherence; no melts/extras
- pose_ok: pose and framing match a clear solo full/near-full body read
- overall: weighted judgment for keeping as a candidate golden seed

Return ONLY valid JSON, no markdown:
{"eth_readability":0-10,"breast_hang":0-10,"anatomy":0-10,"pose_ok":0-10,"overall":0-10,"notes":"one line"}
"""


def open_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(MIGA_DB))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def detect_lmstudio() -> str | None:
    try:
        with urllib.request.urlopen(f"{LMSTUDIO}/v1/models", timeout=3) as r:
            data = json.loads(r.read())
        models = [m["id"] for m in data.get("data", [])]
    except Exception:
        return None
    prefer = ("vlm-instruct", "qwen3-vl", "llava", "vision")
    for p in prefer:
        for m in models:
            if p in m.lower():
                return m
    return models[0] if models else None


def detect_ollama() -> str | None:
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=3) as r:
            data = json.loads(r.read())
    except Exception:
        return None
    names = [m.get("name", "") for m in data.get("models", [])]
    for pref in ("llava", "bakllava", "qwen2.5-vl", "qwen2-vl", "minicpm-v"):
        for n in names:
            if n.split(":")[0].lower() == pref or pref in n.lower():
                return n
    for n in names:
        low = n.lower()
        if "llava" in low or "vision" in low or "-vl" in low:
            return n
    return None


def resolve_image(output_path: str | None) -> Path | None:
    if not output_path:
        return None
    p = Path(output_path)
    if p.is_file():
        return p
    cand = MATRIX_SEEDS_OUT / output_path
    if cand.is_file():
        return cand
    # Comfy sometimes stores relative without extension variants
    if cand.with_suffix(".png").is_file():
        return cand.with_suffix(".png")
    return None


def reconcile_running(*, session_prefix: str | None = None, limit: int | None = 200) -> dict:
    """Mark finished Comfy prompts completed so scorers can see output_path.

    Throttle submits with wait=False, so rows stay 'running' until resume().
    """
    conn = open_db()
    q = """
        SELECT id FROM generation_runs
        WHERE status = 'running'
          AND (
                session_name LIKE 'ee_pose_bg_seeds%'
             OR session_name LIKE 'golden_pose%'
             OR json_extract(metadata, '$.matrix_id') = 'ee_pose_bg_seeds'
          )
    """
    params: list = []
    if session_prefix:
        q += " AND session_name LIKE ?"
        params.append(f"{session_prefix}%")
    q += " ORDER BY id ASC"
    if limit:
        q += " LIMIT ?"
        params.append(int(limit))
    ids = [int(r[0]) for r in conn.execute(q, params)]
    conn.close()

    done = pending = failed = 0
    from comfyui_harness.db import MIGA_DB

    with GenerationRuns(HttpComfyClient(), db_path=MIGA_DB, record_miga=True) as gr:
        for rid in ids:
            try:
                result = gr.resume(rid, wait=False)
            except Exception as e:
                print(f"  reconcile {rid} error: {e}", flush=True)
                failed += 1
                continue
            if result.ok:
                done += 1
            elif result.error == "pending":
                pending += 1
            else:
                failed += 1
    print(
        f"reconcile: checked={len(ids)} completed={done} still_pending={pending} failed={failed}",
        flush=True,
    )
    return {"checked": len(ids), "completed": done, "pending": pending, "failed": failed}


def fetch_unscored(
    conn: sqlite3.Connection,
    *,
    session_prefix: str | None,
    limit: int | None,
) -> list[sqlite3.Row]:
    q = """
        SELECT r.id, r.run_name, r.session_name, r.output_path, r.metadata, r.status
        FROM generation_runs r
        WHERE r.status = 'completed'
          AND r.output_path IS NOT NULL
          AND (
                r.session_name LIKE 'ee_pose_bg_seeds%'
             OR r.session_name LIKE 'golden_pose%'
             OR json_extract(r.metadata, '$.matrix_id') = 'ee_pose_bg_seeds'
          )
          AND NOT EXISTS (SELECT 1 FROM run_scores s WHERE s.run_id = r.id)
    """
    params: list = []
    if session_prefix:
        q += " AND r.session_name LIKE ?"
        params.append(f"{session_prefix}%")
    q += " ORDER BY r.id ASC"
    if limit:
        q += " LIMIT ?"
        params.append(int(limit))
    return list(conn.execute(q, params))


def _http_post(url: str, payload: dict, timeout: int = 180) -> dict:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _extract_json(text: str) -> dict:
    text = text.strip()
    if "```" in text:
        parts = text.split("```")
        for part in parts:
            part = part.strip()
            if part.startswith("json"):
                part = part[4:].strip()
            if part.startswith("{"):
                text = part
                break
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError(f"no JSON object in: {text[:200]!r}")
    return json.loads(text[start : end + 1])


def score_lmstudio(model: str, image: Path) -> tuple[dict, str]:
    b64 = base64.b64encode(image.read_bytes()).decode("ascii")
    resp = _http_post(
        f"{LMSTUDIO}/v1/chat/completions",
        {
            "model": model,
            "temperature": 0.1,
            "max_tokens": 300,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": RUBRIC_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{b64}"},
                        },
                    ],
                }
            ],
        },
    )
    content = resp["choices"][0]["message"]["content"]
    return _extract_json(content), model


def score_ollama(model: str, image: Path) -> tuple[dict, str]:
    b64 = base64.b64encode(image.read_bytes()).decode("ascii")
    resp = _http_post(
        f"{OLLAMA}/api/generate",
        {
            "model": model,
            "prompt": RUBRIC_PROMPT,
            "images": [b64],
            "stream": False,
        },
    )
    return _extract_json(resp.get("response", "")), model


def normalize_dims(raw: dict) -> tuple[dict[str, float], float, str]:
    keys = ("eth_readability", "breast_hang", "anatomy", "pose_ok")
    dims = {k: float(raw[k]) for k in keys}
    overall = float(raw.get("overall") if raw.get("overall") is not None else sum(dims.values()) / 4.0)
    # Clamp
    for k, v in list(dims.items()):
        dims[k] = max(0.0, min(10.0, v))
    overall = max(0.0, min(10.0, overall))
    notes = str(raw.get("notes") or "")
    return dims, overall, notes


def score_one(backend: str, model: str, image: Path) -> tuple[dict[str, float], float, str, str]:
    if backend == "lmstudio":
        raw, used = score_lmstudio(model, image)
        source = "lmstudio"
    else:
        raw, used = score_ollama(model, image)
        source = "ollama"
    dims, overall, notes = normalize_dims(raw)
    return dims, overall, notes, source


def summarize(conn: sqlite3.Connection, out_path: Path) -> dict:
    rows = conn.execute(
        """
        SELECT r.id, r.session_name, r.run_name, r.metadata,
               s.numeric_score, s.letter_grade, s.dimensions, s.notes, s.model_used
        FROM generation_runs r
        JOIN run_scores s ON s.run_id = r.id
        WHERE r.session_name LIKE 'ee_pose_bg_seeds%'
           OR r.session_name LIKE 'golden_pose%'
           OR json_extract(r.metadata, '$.matrix_id') = 'ee_pose_bg_seeds'
        ORDER BY s.numeric_score DESC, r.id ASC
        """
    ).fetchall()
    by_ckpt: dict[str, list[float]] = defaultdict(list)
    by_block: dict[str, list[float]] = defaultdict(list)
    top: list[dict] = []
    for r in rows:
        meta = {}
        try:
            meta = json.loads(r["metadata"] or "{}")
        except json.JSONDecodeError:
            pass
        ckpt = meta.get("ckpt_id") or "?"
        block = meta.get("recipe_block") or (
            "east_euro"
            if str(r["session_name"]).startswith("ee_pose_bg_seeds")
            else "?"
        )
        score = float(r["numeric_score"])
        by_ckpt[ckpt].append(score)
        by_block[block].append(score)
        if len(top) < 40:
            top.append(
                {
                    "run_id": r["id"],
                    "score": score,
                    "letter": r["letter_grade"],
                    "ckpt": ckpt,
                    "block": block,
                    "session": r["session_name"],
                    "run_name": r["run_name"],
                    "notes": r["notes"],
                }
            )

    def avg(xs: list[float]) -> float | None:
        return round(sum(xs) / len(xs), 2) if xs else None

    summary = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_scored": len(rows),
        "mean_by_ckpt": {k: avg(v) for k, v in sorted(by_ckpt.items())},
        "mean_by_block": {k: avg(v) for k, v in sorted(by_block.items())},
        "top": top,
    }
    out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def run_batch(
    *,
    backend: str,
    model: str,
    session_prefix: str | None,
    limit: int | None,
    dry_run: bool,
    reconcile: bool,
) -> dict:
    if reconcile and not dry_run:
        reconcile_running(session_prefix=session_prefix)
    conn = open_db()
    rows = fetch_unscored(conn, session_prefix=session_prefix, limit=limit)
    print(f"unscored={len(rows)} backend={backend} model={model}", flush=True)
    if dry_run:
        for r in rows[:50]:
            print(f"  [DRY] {r['id']} {r['session_name']} {r['run_name']} {r['output_path']}")
        if len(rows) > 50:
            print(f"  ... +{len(rows) - 50} more")
        return {"unscored": len(rows), "scored": 0, "skipped": 0}

    scored = skipped = 0
    for r in rows:
        img = resolve_image(r["output_path"])
        print(f"score run {r['id']} {r['run_name']} -> {img}", flush=True)
        if img is None:
            print("  SKIP missing image", flush=True)
            skipped += 1
            continue
        try:
            dims, overall, notes, source = score_one(backend, model, img)
        except Exception as e:
            print(f"  SKIP score error: {e}", flush=True)
            skipped += 1
            continue
        ev = Evidence(
            run_id=int(r["id"]),
            source=source,
            traits=dims,
            overall=overall,
            notes=notes,
            raw={"model_used": model, "matrix_id": "ee_pose_bg_seeds"},
        )
        sid = record_evidence(MIGA_DB, ev)
        print(f"  -> {overall:.1f} hang={dims['breast_hang']} eth={dims['eth_readability']} evidence_id={sid}", flush=True)
        scored += 1

    summary = summarize(conn, MATRIX_DIR / "AUTO_SCORES.json")
    print(
        json.dumps(
            {
                "scored": scored,
                "skipped": skipped,
                "n_scored_total": summary["n_scored"],
                "mean_by_ckpt": summary["mean_by_ckpt"],
                "mean_by_block": summary["mean_by_block"],
            },
            indent=2,
        ),
        flush=True,
    )
    return {"scored": scored, "skipped": skipped, **summary}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--session-prefix", default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--watch", action="store_true", help="Loop: score new completed runs as they appear")
    ap.add_argument("--poll-seconds", type=float, default=90.0)
    ap.add_argument("--until-hours", type=float, default=8.0)
    ap.add_argument("--prefer", choices=("auto", "lmstudio", "ollama"), default="auto")
    ap.add_argument(
        "--reconcile-only",
        action="store_true",
        help="Only mark finished Comfy jobs completed in miga (no VLM)",
    )
    ap.add_argument(
        "--no-reconcile",
        action="store_true",
        help="Skip Comfy history reconcile before scoring",
    )
    args = ap.parse_args()

    if args.reconcile_only:
        reconcile_running(session_prefix=args.session_prefix, limit=args.limit or 500)
        return 0

    lms = detect_lmstudio()
    ola = detect_ollama()
    if args.prefer == "lmstudio":
        backend, model = "lmstudio", lms
    elif args.prefer == "ollama":
        backend, model = "ollama", ola
    else:
        if lms:
            backend, model = "lmstudio", lms
        else:
            backend, model = "ollama", ola
    if not model:
        print(
            "[ERROR] No vision backend. Start LM Studio (vlm-instruct) on :1234 "
            "or Ollama with llava/qwen2.5-vl on :11434.",
            file=sys.stderr,
        )
        print(
            "Tip: you can still run --reconcile-only to attach output paths as Comfy finishes.",
            file=sys.stderr,
        )
        return 1
    print(f"using {backend}:{model}", flush=True)

    if not args.watch:
        run_batch(
            backend=backend,
            model=model,
            session_prefix=args.session_prefix,
            limit=args.limit,
            dry_run=args.dry_run,
            reconcile=not args.no_reconcile,
        )
        return 0

    t0 = time.time()
    while True:
        if (time.time() - t0) / 3600.0 >= args.until_hours:
            print("stop: until-hours", flush=True)
            break
        run_batch(
            backend=backend,
            model=model,
            session_prefix=args.session_prefix,
            limit=args.limit,
            dry_run=args.dry_run,
            reconcile=not args.no_reconcile,
        )
        print(f"watch sleep {args.poll_seconds}s", flush=True)
        time.sleep(args.poll_seconds)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
