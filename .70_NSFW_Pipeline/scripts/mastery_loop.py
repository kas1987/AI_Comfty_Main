"""
mastery_loop.py — Golden Seed Mastery Loop.

Systematically tests act × ethnicity prompt candidates (5 prompts × 2 seeds = 10 images
per batch), scores them, promotes consistently good pairs to Gold, and retires
persistent failures after configurable attempt limits.

Usage:
    python mastery_loop.py status               # dashboard
    python mastery_loop.py next-batch           # preview next 5 candidates
    python mastery_loop.py run [--act ACT] [--ethnicity ETH] [--dry-run]
    python mastery_loop.py gold [--act ACT] [--ethnicity ETH]
    python mastery_loop.py failures [--act ACT]
    python mastery_loop.py seed                 # seed candidates from top intelligence findings
    python mastery_loop.py add --act ACT --ethnicity ETH --key KEY --pos "..." [--seed1 N] [--seed2 N]
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    import yaml
except ImportError:
    raise SystemExit("pip install pyyaml")

CONFIG_PATH = Path(__file__).resolve().parent / "pipeline_config.yaml"
from db_paths import MASTERY_DB as MASTERY_DB_PATH

# ── Thresholds ────────────────────────────────────────────────────────────────
GOLD_AVG_THRESHOLD = 8.0  # both seeds avg >= this to consider gold
GOLD_MIN_SEED = 7.5  # neither seed can score below this for gold
RETIRE_ATTEMPTS = 5  # retire after this many attempts with no gold score
RETIRE_MAX_SCORE = 6.5  # retire if best avg never clears this across attempts
BATCH_SIZE = 5  # candidates per batch (generates BATCH_SIZE × 2 images)

# ── ComfyUI ───────────────────────────────────────────────────────────────────
COMFY_URL = "http://127.0.0.1:8188"

# ── Ethnicity character profiles ─────────────────────────────────────────────
ETHNICITY_PROFILES = {
    "latina": {
        "char": "1girl, latina, 25, hispanic, (large natural breasts:1.3), (heavy breasts:1.1), wide hips, (curvy body:1.1), tattoogirls",
        "neg_add": "",
    },
    "asian": {
        "char": "1girl, east asian, 25, black hair, almond eyes, (large natural breasts:1.2), wide hips, (curvy body:1.0)",
        "neg_add": "(latina:1.3), (hispanic:1.2)",
    },
    "black": {
        "char": "1girl, black woman, 25, dark skin, dark brown skin, (large natural breasts:1.3), wide hips, (curvy body:1.1)",
        "neg_add": "(latina:1.2), (asian:1.2), (light skin:1.3), (pale skin:1.3)",
    },
    "white": {
        "char": "1girl, caucasian, 25, fair skin, (large natural breasts:1.3), wide hips, (curvy body:1.1)",
        "neg_add": "(latina:1.2), (dark skin:1.2), (tan skin:1.1)",
    },
    "indian": {
        "char": "1girl, south asian, 25, indian, tan skin, dark hair, (large natural breasts:1.2), wide hips, (curvy body:1.1)",
        "neg_add": "(latina:1.2), (caucasian:1.2)",
    },
    "middle_eastern": {
        "char": "1girl, middle eastern, 25, olive skin, dark hair, (large natural breasts:1.2), wide hips, (curvy body:1.1)",
        "neg_add": "(latina:1.2), (caucasian:1.2)",
    },
}

# ── Shared prompt constants ───────────────────────────────────────────────────
QUALITY = "score_9, score_8_up, source_real, rating:explicit, nsfw"
CAMERA = "(white seamless studio background:1.3), studio backdrop, studio lighting, photorealistic, raw photo, 50mm lens, amateur aesthetic"
NEG_BASE = (
    "score_1-6, worst quality, low quality, bad anatomy, extra limbs, "
    "bad hands, extra fingers, (anime:1.3), (cartoon:1.3), "
    "(watermark:1.5), (logo:1.4), (text overlay:1.4), (site url:1.4), (url:1.3), "
    "(perky breasts:1.2), (implants:1.2), (lifted breasts:1.1), "
    "(blurred background:0.9), (bedroom:1.1), (couch:1.1), "
    "(apartment:1.1), (curtains:1.1), belly button piercing, navel piercing"
)

CKPT = ".01_Best\\PMP6_PR23_merge35.safetensors"
SIZE = (832, 1216)
STEPS = 25
CFG = 5.0
SAMPLER = "dpmpp_2m"
SCHEDULER = "karras"

# Base LoRAs always applied
LORAS_ALWAYS = [
    ("TigOlBitties_PONY.safetensors", 0.80, 0.80),
    ("tattoogirls-PN.safetensors", 0.55, 0.55),
    ("skin_texture_photorealistic_v4.5.safetensors", 0.35, 0.35),
]


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _cfg() -> dict:
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)


def open_db() -> sqlite3.Connection:
    from mastery_db import init_db

    path = init_db(MASTERY_DB_PATH)
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    return conn


# ── Workflow builder ─────────────────────────────────────────────────────────
def build_workflow(
    act: str,
    seed: int,
    ethnicity: str,
    positive_fragment: str,
    negative_fragment: str,
    extra_loras: list[tuple[str, float, float]] | None = None,
) -> dict:
    """Build a ComfyUI workflow for a specific act/ethnicity/seed combination."""
    eth = ETHNICITY_PROFILES.get(ethnicity, ETHNICITY_PROFILES["latina"])
    character = eth["char"]
    eth_neg = eth["neg_add"]

    loras = LORAS_ALWAYS + (extra_loras or [])
    nodes: dict = {}
    nid = 1

    nodes[str(nid)] = {
        "class_type": "CheckpointLoaderSimple",
        "inputs": {"ckpt_name": CKPT},
    }
    prev_model = [str(nid), 0]
    prev_clip = [str(nid), 1]
    vae_src = [str(nid), 2]
    nid += 1

    for lname, sm, sc in loras:
        nodes[str(nid)] = {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": lname,
                "strength_model": sm,
                "strength_clip": sc,
                "model": prev_model,
                "clip": prev_clip,
            },
        }
        prev_model = [str(nid), 0]
        prev_clip = [str(nid), 1]
        nid += 1

    pos_text = f"{QUALITY}, {character}, {positive_fragment}, {CAMERA}"
    neg_parts = [NEG_BASE, negative_fragment]
    if eth_neg:
        neg_parts.append(eth_neg)
    neg_text = ", ".join(p for p in neg_parts if p)

    pos_id = str(nid)
    nodes[pos_id] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": pos_text, "clip": prev_clip},
    }
    nid += 1

    neg_id = str(nid)
    nodes[neg_id] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": neg_text, "clip": prev_clip},
    }
    nid += 1

    latent_id = str(nid)
    nodes[latent_id] = {
        "class_type": "EmptyLatentImage",
        "inputs": {"width": SIZE[0], "height": SIZE[1], "batch_size": 1},
    }
    nid += 1

    sampler_id = str(nid)
    nodes[sampler_id] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": seed,
            "control_after_generate": "fixed",
            "steps": STEPS,
            "cfg": CFG,
            "sampler_name": SAMPLER,
            "scheduler": SCHEDULER,
            "denoise": 1.0,
            "model": prev_model,
            "positive": [pos_id, 0],
            "negative": [neg_id, 0],
            "latent_image": [latent_id, 0],
        },
    }
    nid += 1

    decode_id = str(nid)
    nodes[decode_id] = {
        "class_type": "VAEDecode",
        "inputs": {"samples": [sampler_id, 0], "vae": vae_src},
    }
    nid += 1

    prefix = f"mastery/{act}_{ethnicity}_s{seed}"
    nodes[str(nid)] = {
        "class_type": "SaveImage",
        "inputs": {"filename_prefix": prefix, "images": [decode_id, 0]},
    }

    return nodes


# ── ComfyUI helpers ───────────────────────────────────────────────────────────
def _queue_prompt(workflow: dict) -> str | None:
    payload = json.dumps({"prompt": workflow}).encode()
    req = urllib.request.Request(
        f"{COMFY_URL}/prompt",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())["prompt_id"]
    except Exception as e:
        print(f"  queue error: {e}")
        return None


def _wait_for_prompt(prompt_id: str, timeout=600, poll=3) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(
                f"{COMFY_URL}/history/{prompt_id}", timeout=10
            ) as r:
                history = json.loads(r.read())
            entry = history.get(prompt_id)
            if entry:
                if entry.get("status", {}).get("status_str") == "error":
                    return False
                if any(n.get("images") for n in entry.get("outputs", {}).values()):
                    return True
        except Exception:
            pass
        time.sleep(poll)
    return False


def _fetch_output_path(prompt_id: str) -> str | None:
    try:
        with urllib.request.urlopen(
            f"{COMFY_URL}/history/{prompt_id}", timeout=10
        ) as r:
            history = json.loads(r.read())
        entry = history.get(prompt_id, {})
        for node_out in entry.get("outputs", {}).values():
            for img in node_out.get("images", []):
                cfg = _cfg()
                return str(
                    Path(cfg["out_dir"]) / img.get("subfolder", "") / img["filename"]
                )
    except Exception:
        pass
    return None


# ── Candidate management ──────────────────────────────────────────────────────
def add_candidate(
    conn: sqlite3.Connection,
    act: str,
    ethnicity: str,
    prompt_key: str,
    positive_fragment: str,
    negative_fragment: str = "",
    seed1: int = 6000,
    seed2: int = 6001,
) -> int:
    """Insert a candidate; returns its id (or existing id on conflict)."""
    ts = _now()
    try:
        cur = conn.execute(
            """INSERT INTO candidates
               (act, ethnicity, prompt_key, positive_fragment, negative_fragment,
                seed1, seed2, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                act,
                ethnicity,
                prompt_key,
                positive_fragment,
                negative_fragment,
                seed1,
                seed2,
                ts,
                ts,
            ),
        )
        conn.commit()
        return cur.lastrowid  # type: ignore[return-value]
    except sqlite3.IntegrityError:
        row = conn.execute(
            "SELECT id FROM candidates WHERE act=? AND ethnicity=? AND prompt_key=?",
            (act, ethnicity, prompt_key),
        ).fetchone()
        return row["id"]


def get_next_candidates(
    conn: sqlite3.Connection,
    n: int = BATCH_SIZE,
    act: str | None = None,
    ethnicity: str | None = None,
) -> list[dict]:
    """Return up to n active candidates, prioritizing fewest attempts."""
    q = "SELECT * FROM candidates WHERE status='active'"
    params: list = []
    if act:
        q += " AND act=?"
        params.append(act)
    if ethnicity:
        q += " AND ethnicity=?"
        params.append(ethnicity)
    q += " ORDER BY total_attempts ASC, id ASC LIMIT ?"
    params.append(n)
    return [dict(r) for r in conn.execute(q, params).fetchall()]


def record_batch_scores(
    conn: sqlite3.Connection,
    batch_id: str,
    scores: list[dict],
) -> dict:
    """
    Process a completed batch. scores is a list of:
        {candidate_id, seed, score, img_path}
    Returns summary: {promoted: [...], retired: [...], updated: [...]}
    """
    ts = _now()
    conn.execute(
        "UPDATE batches SET status='scored', scored_at=? WHERE batch_id=?",
        (ts, batch_id),
    )

    # Group scores by candidate
    by_candidate: dict[int, list[float]] = {}
    for item in scores:
        cid = item["candidate_id"]
        by_candidate.setdefault(cid, []).append(item["score"])
        conn.execute(
            "UPDATE attempts SET score=?, img_path=?, status=? WHERE batch_id=? AND candidate_id=? AND seed=?",
            (
                item["score"],
                item.get("img_path", ""),
                "scored",
                batch_id,
                cid,
                item["seed"],
            ),
        )

    promoted = []
    retired = []
    updated = []

    for cid, candidate_scores in by_candidate.items():
        row = conn.execute("SELECT * FROM candidates WHERE id=?", (cid,)).fetchone()
        if not row:
            continue
        avg = sum(candidate_scores) / len(candidate_scores)
        min_s = min(candidate_scores)
        new_attempts = row["total_attempts"] + 1
        best_avg = max(row["best_avg_score"] or 0.0, avg)

        # Gold check: avg meets threshold AND neither seed bombed
        is_gold = avg >= GOLD_AVG_THRESHOLD and min_s >= GOLD_MIN_SEED

        if is_gold:
            _promote_gold(conn, dict(row), avg, scores)
            promoted.append(
                {
                    "id": cid,
                    "act": row["act"],
                    "ethnicity": row["ethnicity"],
                    "key": row["prompt_key"],
                    "avg": avg,
                }
            )
        else:
            # Failure tracking
            cons_fail = (row["consecutive_failures"] + 1) if avg < 7.0 else 0
            should_retire = (
                new_attempts >= RETIRE_ATTEMPTS and best_avg < RETIRE_MAX_SCORE
            ) or cons_fail >= 3

            if should_retire:
                reason = (
                    f"avg {avg:.1f} after {new_attempts} attempts (best {best_avg:.1f})"
                    if best_avg < RETIRE_MAX_SCORE
                    else f"{cons_fail} consecutive low-score batches"
                )
                _retire_candidate(conn, dict(row), new_attempts, best_avg, reason)
                retired.append(
                    {
                        "id": cid,
                        "act": row["act"],
                        "ethnicity": row["ethnicity"],
                        "key": row["prompt_key"],
                        "reason": reason,
                    }
                )
            else:
                conn.execute(
                    "UPDATE candidates SET total_attempts=?, consecutive_failures=?, best_avg_score=?, updated_at=? WHERE id=?",
                    (new_attempts, cons_fail, best_avg, ts, cid),
                )
                updated.append({"id": cid, "avg": avg, "attempts": new_attempts})

    conn.commit()
    return {"promoted": promoted, "retired": retired, "updated": updated}


def _promote_gold(
    conn: sqlite3.Connection, candidate: dict, avg_score: float, all_scores: list[dict]
) -> None:
    ts = _now()
    # Find full prompts from the scores (use positive_fragment directly)
    cfg = _cfg()
    eth = ETHNICITY_PROFILES.get(candidate["ethnicity"], ETHNICITY_PROFILES["latina"])
    full_pos = f"{QUALITY}, {eth['char']}, {candidate['positive_fragment']}, {CAMERA}"
    full_neg_parts = [NEG_BASE, candidate["negative_fragment"], eth["neg_add"]]
    full_neg = ", ".join(p for p in full_neg_parts if p)

    conn.execute(
        """INSERT OR REPLACE INTO gold_library
           (candidate_id, act, ethnicity, prompt_key, seed1, seed2, avg_score,
            positive_fragment, negative_fragment, full_positive, full_negative,
            lora_stack_json, checkpoint, cfg_scale, steps, sampler, scheduler,
            promoted_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            candidate["id"],
            candidate["act"],
            candidate["ethnicity"],
            candidate["prompt_key"],
            candidate["seed1"],
            candidate["seed2"],
            avg_score,
            candidate["positive_fragment"],
            candidate["negative_fragment"],
            full_pos,
            full_neg,
            json.dumps(
                [
                    {"name": l[0], "weight_model": l[1], "weight_clip": l[2]}
                    for l in LORAS_ALWAYS
                ]
            ),
            CKPT,
            CFG,
            STEPS,
            SAMPLER,
            SCHEDULER,
            ts,
        ),
    )
    conn.execute(
        "UPDATE candidates SET status='gold', total_attempts=total_attempts+1, best_avg_score=?, updated_at=? WHERE id=?",
        (avg_score, ts, candidate["id"]),
    )


def _retire_candidate(
    conn: sqlite3.Connection,
    candidate: dict,
    attempts: int,
    max_score: float,
    reason: str,
) -> None:
    ts = _now()
    conn.execute(
        """INSERT OR REPLACE INTO failure_log
           (candidate_id, act, ethnicity, prompt_key, attempts, max_score, failure_reason, documented_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (
            candidate["id"],
            candidate["act"],
            candidate["ethnicity"],
            candidate["prompt_key"],
            attempts,
            max_score,
            reason,
            ts,
        ),
    )
    conn.execute(
        "UPDATE candidates SET status='retired', total_attempts=?, updated_at=? WHERE id=?",
        (attempts, ts, candidate["id"]),
    )


# ── Batch runner ──────────────────────────────────────────────────────────────
def run_batch(
    conn: sqlite3.Connection,
    act: str | None = None,
    ethnicity: str | None = None,
    dry_run: bool = False,
    scorer_name: str | None = None,
) -> dict:
    """Generate and score the next batch. Returns batch summary."""
    candidates = get_next_candidates(conn, BATCH_SIZE, act=act, ethnicity=ethnicity)
    if not candidates:
        print("[mastery] No active candidates found — add some with 'add' or 'seed'")
        return {}

    batch_id = f"mastery_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
    ts = _now()
    total_images = len(candidates) * 2

    print(
        f"\n[mastery] Batch {batch_id}: {len(candidates)} candidates × 2 seeds = {total_images} images"
    )
    if dry_run:
        for c in candidates:
            print(
                f"  would run: {c['act']}×{c['ethnicity']}×{c['prompt_key']} seeds={c['seed1']},{c['seed2']}"
            )
        return {"batch_id": batch_id, "dry_run": True}

    if not dry_run:
        # Check ComfyUI is up
        try:
            urllib.request.urlopen(f"{COMFY_URL}/system_stats", timeout=5)
        except Exception:
            print("[mastery] ComfyUI not reachable — is it running?")
            return {}

    # Set up scorer
    if scorer_name is None:
        cfg = _cfg()
        from scorer import pick_scorer

        scorer_name = pick_scorer(
            cfg["lmstudio_url"], cfg["ollama_url"], cfg["scorer_priority"]
        )
    print(f"[mastery] scorer: {scorer_name}")

    # Record batch
    conn.execute(
        "INSERT INTO batches (batch_id, loop_number, created_at) VALUES (?,?,?)",
        (batch_id, 1, ts),
    )

    # Record pending attempts
    for c in candidates:
        for seed in (c["seed1"], c["seed2"]):
            conn.execute(
                "INSERT INTO attempts (batch_id, candidate_id, seed, created_at) VALUES (?,?,?,?)",
                (batch_id, c["id"], seed, ts),
            )
    conn.commit()

    # Generate + score
    cfg = _cfg()
    from scorer import score_image
    from insight_daemon import _extract_comfyui_meta, _store_run_metadata
    from correlation_engine import ingest_run
    from feature_extractor import extract_features
    from gen_intelligence_db import init_db as init_intel_db

    intel_db = init_intel_db(Path(cfg["intelligence_db"]))
    scores_payload = []
    n_done = 0

    for c in candidates:
        for seed in (c["seed1"], c["seed2"]):
            n_done += 1
            label = f"{c['act']}_{c['ethnicity']}_{c['prompt_key']}_s{seed}"
            print(f"\n[{n_done}/{total_images}] {label}", end="", flush=True)

            wf = build_workflow(
                c["act"],
                seed,
                c["ethnicity"],
                c["positive_fragment"],
                c["negative_fragment"],
            )
            pid = _queue_prompt(wf)
            if not pid:
                print(" — queue failed, skipping")
                continue

            ok = _wait_for_prompt(pid)
            if not ok:
                print(" — timeout")
                continue

            img_path_str = _fetch_output_path(pid)
            img_path = Path(img_path_str) if img_path_str else None
            if not img_path or not img_path.exists():
                print(" — output not found")
                continue

            result = score_image(
                img_path, scorer_name, cfg["lmstudio_url"], cfg["ollama_url"]
            )
            print(f" → {result.letter_grade} ({result.score_value:.1f})")

            scores_payload.append(
                {
                    "candidate_id": c["id"],
                    "seed": seed,
                    "score": result.score_value,
                    "img_path": str(img_path),
                }
            )

            # Feed into intelligence DB
            meta = _extract_comfyui_meta(img_path)
            run_id = f"mastery:{c['act']}_{c['ethnicity']}_{seed}_{batch_id}"
            features = extract_features({**meta, "act": c["act"]})
            features.append(("ethnicity", c["ethnicity"]))
            ingest_run(
                intel_db, run_id, features, result.score_value, c["act"], "mastery"
            )
            _store_run_metadata(
                intel_db,
                run_id,
                "mastery",
                c["act"],
                result.score_value,
                meta,
                img_path,
                f"mastery/{c['act']}_{c['ethnicity']}",
            )

    if not scores_payload:
        print("[mastery] No images scored")
        return {"batch_id": batch_id, "scored": 0}

    summary = record_batch_scores(conn, batch_id, scores_payload)

    print(f"\n[mastery] Batch complete — scored={len(scores_payload)}")
    if summary["promoted"]:
        gold_strs = [
            p["act"] + "×" + p["ethnicity"] + "×" + p["key"] + f" avg={p['avg']:.1f}"
            for p in summary["promoted"]
        ]
        print("  GOLD:", gold_strs)
    if summary["retired"]:
        ret_strs = [
            r["act"] + "×" + r["ethnicity"] + "×" + r["key"] for r in summary["retired"]
        ]
        print("  RETIRED:", ret_strs)

    # Recompute intelligence correlations
    try:
        from correlation_engine import compute_correlations

        compute_correlations(intel_db)
    except Exception:
        pass

    return {"batch_id": batch_id, "scored": len(scores_payload), **summary}


# ── Seed candidates from intelligence findings ────────────────────────────────
def seed_from_intelligence(conn: sqlite3.Connection) -> int:
    """Populate candidates pool from top intelligence findings + act_sweep prompts."""
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))

    # Import act_sweep prompts as the starting point
    try:
        from act_sweep import ACT_PROMPTS, BASE_SEEDS
    except ImportError:
        print("[mastery] Could not import act_sweep — add candidates manually")
        return 0

    added = 0
    ethnicities = list(ETHNICITY_PROFILES.keys())
    # Seed with 3 acts × all ethnicities as starting candidates
    priority_acts = [
        "facial",
        "creampie",
        "titjob",
        "missionary",
        "doggy",
        "blowjob",
        "anal",
        "cowgirl",
        "dap",
    ]

    for act in priority_acts:
        if act not in ACT_PROMPTS:
            continue
        for eth in ethnicities:
            cid = add_candidate(
                conn,
                act=act,
                ethnicity=eth,
                prompt_key="baseline",
                positive_fragment=ACT_PROMPTS[act]["pos"],
                negative_fragment=ACT_PROMPTS[act].get("neg", ""),
                seed1=BASE_SEEDS[0],
                seed2=BASE_SEEDS[1],
            )
            if cid:
                added += 1

    print(
        f"[mastery] Seeded {added} candidates ({len(priority_acts)} acts × {len(ethnicities)} ethnicities)"
    )
    return added


# ── CLI display helpers ───────────────────────────────────────────────────────
def cmd_status(conn: sqlite3.Connection) -> None:
    rows = conn.execute("""
        SELECT status, COUNT(*) as n FROM candidates GROUP BY status
    """).fetchall()
    total_attempts = conn.execute(
        "SELECT COUNT(*) FROM attempts WHERE status='scored'"
    ).fetchone()[0]
    gold_count = conn.execute("SELECT COUNT(*) FROM gold_library").fetchone()[0]

    print("\n── Mastery Loop Status ──────────────────────────────")
    for r in rows:
        print(f"  {r['status']:<10} {r['n']:>4} candidates")
    print(f"  {'attempts':<10} {total_attempts:>4} total scored")
    print(f"  {'gold lib':<10} {gold_count:>4} promoted entries")

    # Per-act breakdown
    print("\n── By Act ───────────────────────────────────────────")
    acts = conn.execute("""
        SELECT act, status, COUNT(*) as n FROM candidates GROUP BY act, status ORDER BY act
    """).fetchall()
    by_act: dict[str, dict] = {}
    for r in acts:
        by_act.setdefault(r["act"], {})[r["status"]] = r["n"]
    for act, states in sorted(by_act.items()):
        parts = " ".join(f"{s}={n}" for s, n in states.items())
        print(f"  {act:<15} {parts}")


def cmd_gold(
    conn: sqlite3.Connection, act: str | None = None, ethnicity: str | None = None
) -> None:
    q = "SELECT * FROM gold_library"
    params: list = []
    filters = []
    if act:
        filters.append("act=?")
        params.append(act)
    if ethnicity:
        filters.append("ethnicity=?")
        params.append(ethnicity)
    if filters:
        q += " WHERE " + " AND ".join(filters)
    q += " ORDER BY avg_score DESC"
    rows = conn.execute(q, params).fetchall()
    if not rows:
        print("[gold] No gold seeds yet — keep running batches!")
        return
    print(f"\n{'ACT':<12} {'ETH':<14} {'KEY':<20} {'AVG':>5} {'S1':>8} {'S2':>8}")
    print("-" * 75)
    for r in rows:
        print(
            f"{r['act']:<12} {r['ethnicity']:<14} {r['prompt_key'][:20]:<20} {r['avg_score']:>5.1f} {r['seed1']:>8} {r['seed2']:>8}"
        )
        print(f"  pos: {r['positive_fragment'][:80]}")


def cmd_failures(conn: sqlite3.Connection, act: str | None = None) -> None:
    q = "SELECT * FROM failure_log"
    params: list = []
    if act:
        q += " WHERE act=?"
        params.append(act)
    q += " ORDER BY documented_at DESC"
    rows = conn.execute(q, params).fetchall()
    if not rows:
        print("[failures] No retired candidates yet")
        return
    print(f"\n{'ACT':<12} {'ETH':<14} {'KEY':<20} {'ATT':>4} {'MAX_S':>6}  REASON")
    print("-" * 80)
    for r in rows:
        print(
            f"{r['act']:<12} {r['ethnicity']:<14} {r['prompt_key'][:20]:<20} {r['attempts']:>4} {(r['max_score'] or 0):>6.1f}  {r['failure_reason'] or ''}"
        )


def cmd_next(
    conn: sqlite3.Connection, act: str | None = None, ethnicity: str | None = None
) -> None:
    candidates = get_next_candidates(conn, BATCH_SIZE, act=act, ethnicity=ethnicity)
    if not candidates:
        print("[next] No active candidates")
        return
    print(
        f"\nNext batch ({len(candidates)} candidates × 2 seeds = {len(candidates) * 2} images):"
    )
    for c in candidates:
        print(
            f"  [{c['id']}] {c['act']}×{c['ethnicity']}×{c['prompt_key']}  seeds={c['seed1']},{c['seed2']}  attempts={c['total_attempts']}"
        )


# ── CLI entry point ───────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Golden Seed Mastery Loop")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("status")
    sub.add_parser("seed")

    p_next = sub.add_parser("next-batch")
    p_next.add_argument("--act", default=None)
    p_next.add_argument("--ethnicity", default=None)

    p_run = sub.add_parser("run")
    p_run.add_argument("--act", default=None)
    p_run.add_argument("--ethnicity", default=None)
    p_run.add_argument("--dry-run", action="store_true")

    p_gold = sub.add_parser("gold")
    p_gold.add_argument("--act", default=None)
    p_gold.add_argument("--ethnicity", default=None)

    p_fail = sub.add_parser("failures")
    p_fail.add_argument("--act", default=None)

    p_add = sub.add_parser("add")
    p_add.add_argument("--act", required=True)
    p_add.add_argument("--ethnicity", required=True)
    p_add.add_argument("--key", required=True)
    p_add.add_argument("--pos", required=True)
    p_add.add_argument("--neg", default="")
    p_add.add_argument("--seed1", type=int, default=6000)
    p_add.add_argument("--seed2", type=int, default=6001)

    args = parser.parse_args()
    conn = open_db()

    if args.cmd == "status":
        cmd_status(conn)
    elif args.cmd == "seed":
        seed_from_intelligence(conn)
        cmd_status(conn)
    elif args.cmd == "next-batch":
        cmd_next(conn, act=args.act, ethnicity=args.ethnicity)
    elif args.cmd == "run":
        run_batch(conn, act=args.act, ethnicity=args.ethnicity, dry_run=args.dry_run)
        cmd_status(conn)
    elif args.cmd == "gold":
        cmd_gold(conn, act=args.act, ethnicity=args.ethnicity)
    elif args.cmd == "failures":
        cmd_failures(conn, act=args.act)
    elif args.cmd == "add":
        cid = add_candidate(
            conn,
            args.act,
            args.ethnicity,
            args.key,
            args.pos,
            args.neg,
            args.seed1,
            args.seed2,
        )
        print(f"[add] candidate id={cid}")
    else:
        parser.print_help()

    conn.close()


if __name__ == "__main__":
    main()
