"""Checkpoint calibration ledger for Comfy stills.

Writes cui_realism_calibration.db only. Persona gallery image_file stays
untouched: lusty_q4 is a checkpoint cohort, not a persona slug, and
observation_run there is the VLM-wave ledger.

medical_anthropometric_prior is created empty. A slope mean of 41.5 degrees
and a drop of 0.285 are not transcribed from Westreich or Mallucci. Mallucci
and Branford report a 20 degree nipple angle and a straight or slightly
concave upper pole, which is not this scorer's upper_slope_deg.
"""
from __future__ import annotations

import ast
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = Path(__file__).with_suffix(".sql")
DB_PATH = Path(r"D:\.101_Persona_Metadata_Atlas\.80_DBs\cui_realism_calibration.db")
CELL = Path(
    r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot\NSFW\.15_Model_Lab"
    r"\krea2_xy\.01_Hang_analysis\.03_v3\.01_stand_side-tight"
)
STUDIO = Path(r"D:\.000_AI_Studio_Lib")
CHECKPOINT = Path(
    r"D:\.000_AI\Models\diffusion_models\Krea-2\NSFW\GGUF\Lusty_Krea-2_NSFW-Q4_K_M.gguf"
)
QUEUE = Path(
    r"D:\.000_AI\.70_NSFW_Pipeline\manual_analysis\cookbooks\checkpoints"
    r"\krea2_turbo\Director Notes\queue_v3_cell1.py"
)
SEEDS = {1: 42042, 2: 42043, 3: 42044, 4: 42045}
PAIRS = (
    ("upper_slope_deg", "drop"),
    ("lower_curve", "drop"),
    ("texture", "upper_slope_deg"),
)
MIN_PAIRS = 4


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prompt_text() -> str:
    tree = ast.parse(QUEUE.read_text(encoding="utf-8"))
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(target, ast.Name) and target.id == "POSITIVE" for target in node.targets):
            continue
        value = ast.literal_eval(node.value)
        if not isinstance(value, str):
            raise ValueError("POSITIVE is not a string")
        return value
    raise ValueError("POSITIVE prompt was not found")


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def resolved_view(row: dict) -> str:
    reason = str(row.get("view", {}).get("reason") or "")
    if reason in {"one_breast", "two_breast"}:
        return reason
    return "abstained"


def ingest(conn: sqlite3.Connection, job: dict, checkpoint_sha: str) -> str:
    folder = job["folder"]
    contract = json.loads((folder / "eval_contract.json").read_text(encoding="utf-8"))
    prompt = job["prompt"]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    run_id = job["run_id"]
    notes = job["notes"]
    conn.execute(
        """
        INSERT OR REPLACE INTO cui_execution_run (
            run_id, executed_at, cohort_slug, checkpoint_name, checkpoint_sha256,
            lora_stack_json, sampler_name, scheduler, steps, cfg_scale, width, height,
            workflow_hash, notes
        ) VALUES (?, ?, ?, ?, ?, '[]', 'euler', 'simple', 8, 1.0, ?, ?, ?, ?)
        """,
        (
            run_id,
            now,
            "lusty_q4",
            CHECKPOINT.name,
            checkpoint_sha,
            job["width"],
            job["height"],
            hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            notes,
        ),
    )
    for row in contract["rows"]:
        path = folder / row["file"]
        still_id = sha256_file(path)
        frame_idx = int(row["frame_idx"])
        nipples = row.get("nipples_found", {}).get("value")
        conn.execute(
            """
            INSERT OR REPLACE INTO cui_generated_still (
                still_id, run_id, relative_path, filename, comfy_save_idx, sampler_seed,
                pose, camera, framing, cell_key, resolved_view, nipples_found,
                skin_box_json, review_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '{}', ?)
            """,
            (
                still_id,
                run_id,
                path.resolve().relative_to(STUDIO.resolve()).as_posix(),
                row["file"],
                frame_idx,
                SEEDS.get(frame_idx),
                row["pose"],
                row["camera"],
                row["framing"],
                row["cell_key"],
                resolved_view(row),
                int(nipples or 0),
                row["status"],
            ),
        )
        for name, metric in row.items():
            if name in {"file", "cohort", "pose", "camera", "framing", "frame_idx", "cell_key", "anterior", "status", "vlm_requested", "view"}:
                continue
            if not isinstance(metric, dict) or "confidence" not in metric:
                continue
            value = metric.get("value")
            confidence = metric.get("confidence")
            reliable = 1 if metric.get("reliable") and value is not None else 0
            if confidence == "abstained":
                value = None
                reliable = 0
            conn.execute(
                """
                INSERT OR REPLACE INTO still_calibration_metric (
                    still_id, metric_name, metric_value, confidence, reliable,
                    extractor_source, abstain_reason, clinical_z_score
                ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL)
                """,
                (
                    still_id,
                    name,
                    value,
                    confidence,
                    reliable,
                    metric.get("source") or "abstained",
                    metric.get("reason") or "",
                ),
            )
    conn.commit()
    return run_id


def correlate(
    conn: sqlite3.Connection,
    checkpoint_name: str,
    cell_key: str,
    pairs: tuple[tuple[str, str], ...] = PAIRS,
) -> list[dict]:
    computed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    results = []
    for var_x, var_y in pairs:
        rows = conn.execute(
            """
            SELECT mx.metric_value AS x_val, my.metric_value AS y_val
            FROM cui_generated_still s
            JOIN cui_execution_run r ON s.run_id = r.run_id
            JOIN still_calibration_metric mx ON s.still_id = mx.still_id AND mx.metric_name = ?
            JOIN still_calibration_metric my ON s.still_id = my.still_id AND my.metric_name = ?
            WHERE r.checkpoint_name = ?
              AND s.cell_key = ?
              AND mx.reliable = 1 AND mx.metric_value IS NOT NULL
              AND my.reliable = 1 AND my.metric_value IS NOT NULL
            """,
            (var_x, var_y, checkpoint_name, cell_key),
        ).fetchall()
        n = len(rows)
        corr_id = f"{checkpoint_name}|{cell_key}|{var_x}|{var_y}"
        pearson = spearman = slope = p_value = None
        verdict = "insufficient_n"
        if n >= MIN_PAIRS:
            xs = np.array([row["x_val"] for row in rows], dtype=np.float64)
            ys = np.array([row["y_val"] for row in rows], dtype=np.float64)
            if float(np.std(xs)) > 0 and float(np.std(ys)) > 0:
                pearson, p_value = stats.pearsonr(xs, ys)
                spearman = stats.spearmanr(xs, ys).statistic
                slope = stats.linregress(xs, ys).slope
                pearson = round(float(pearson), 3)
                spearman = round(float(spearman), 3)
                slope = round(float(slope), 4)
                p_value = round(float(p_value), 4)
                if p_value <= 0.05 and abs(pearson) >= 0.55:
                    verdict = "sample_association"
                elif p_value <= 0.05 and abs(pearson) < 0.55:
                    verdict = "weak_sample_association"
        conn.execute(
            """
            INSERT OR REPLACE INTO cell_correlation_matrix (
                corr_id, computed_at, checkpoint_name, cell_key, var_x, var_y,
                n_reliable_pairs, pearson_r, spearman_rho, regression_slope,
                p_value, realism_alignment_verdict
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                corr_id,
                computed_at,
                checkpoint_name,
                cell_key,
                var_x,
                var_y,
                n,
                pearson,
                spearman,
                slope,
                p_value,
                verdict,
            ),
        )
        results.append(
            {
                "pair": f"{var_x} vs {var_y}",
                "n": n,
                "pearson_r": pearson,
                "spearman_rho": spearman,
                "slope": slope,
                "p_value": p_value,
                "verdict": verdict,
            }
        )
    conn.commit()
    return results


def load_cells_234() -> list[dict]:
    notes = QUEUE.parent
    if str(notes) not in sys.path:
        sys.path.insert(0, str(notes))
    import queue_v3_cells_234 as cells

    return list(cells.CELLS)


def jobs() -> list[dict]:
    v3 = CELL.parent
    side_notes = (
        "Seeds 42042-42045 in file order. No character profile, so cup and body type abstain. "
        "Medical priors were not seeded. Gallery image_file was not written."
    )
    cells = load_cells_234()
    front_pairs = (
        ("drop", "asymmetry"),
        ("lower_curve", "drop"),
        ("texture", "drop"),
    )
    return [
        {
            "folder": CELL,
            "run_id": "cui_lusty_q4_cell1_stand_side-tight",
            "width": 1024,
            "height": 1024,
            "cell_key": "stand:side:side-tight",
            "pairs": PAIRS,
            "prompt": prompt_text(),
            "notes": "Cell 1. " + side_notes,
        },
        {
            "folder": v3 / ".02_stand_front-cal",
            "run_id": "cui_lusty_q4_cell2_stand_front-cal",
            "width": 1024,
            "height": 1536,
            "cell_key": "stand:front:front-cal",
            "pairs": front_pairs,
            "prompt": cells[0]["positive"],
            "notes": "Cell 2. " + side_notes,
        },
        {
            "folder": v3 / ".03_lean_front-cal",
            "run_id": "cui_lusty_q4_cell3_lean_front-cal",
            "width": 1024,
            "height": 1536,
            "cell_key": "lean:front:front-cal",
            "pairs": front_pairs,
            "prompt": cells[1]["positive"],
            "notes": "Cell 3. " + side_notes,
        },
        {
            "folder": v3 / ".04_all-fours_side-tight",
            "run_id": "cui_lusty_q4_cell4_all-fours_side-tight",
            "width": 1024,
            "height": 1024,
            "cell_key": "all-fours:side:side-tight",
            "pairs": PAIRS,
            "prompt": cells[2]["positive"],
            "notes": "Cell 4. " + side_notes,
        },
    ]


def main() -> int:
    conn = connect()
    checkpoint_sha = sha256_file(CHECKPOINT)
    run_ids = []
    results = []
    for job in jobs():
        if not (job["folder"] / "eval_contract.json").is_file():
            continue
        run_ids.append(ingest(conn, job, checkpoint_sha))
        for item in correlate(conn, CHECKPOINT.name, job["cell_key"], job["pairs"]):
            item["cell_key"] = job["cell_key"]
            results.append(item)
    conn.execute(
        """
        DELETE FROM cui_execution_run
        WHERE run_id NOT IN (SELECT DISTINCT run_id FROM cui_generated_still)
        """
    )
    conn.commit()
    counts = conn.execute(
        """
        SELECT
          (SELECT COUNT(*) FROM cui_generated_still) AS stills,
          (SELECT COUNT(*) FROM still_calibration_metric) AS metrics,
          (SELECT COUNT(*) FROM medical_anthropometric_prior) AS priors
        """
    ).fetchone()
    print("runs", run_ids, flush=True)
    print("db", DB_PATH, flush=True)
    print("stills", counts["stills"], "metrics", counts["metrics"], "priors", counts["priors"], flush=True)
    for item in results:
        print(item, flush=True)
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
