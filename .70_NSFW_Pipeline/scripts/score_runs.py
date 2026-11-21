"""
score_runs.py — miga-native ollama vision scorer.

Usage:
    python score_runs.py                          # all unscored completed runs
    python score_runs.py --session may24-round2   # session filter
    python score_runs.py --dry-run                # preview only, no writes
"""

import argparse
import base64
import json
import sqlite3
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from db_paths import MIGA_DB
OUT_ROOT = Path(r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot")
OLLAMA_BASE = "http://127.0.0.1:11434"
PREFERRED_MODELS = ("llava", "bakllava")

SCORING_PROMPT = (
    "Rate this AI-generated image. Respond ONLY with JSON:\n"
    '{"act_clarity": 0-10, "anatomy": 0-10, "prompt_adherence": 0-10, '
    '"overall": 0-10, "notes": "one line"}'
)


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------


def open_db(path: Path = MIGA_DB) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    return conn


def fetch_unscored(conn: sqlite3.Connection, session: str | None) -> list[sqlite3.Row]:
    """Return completed runs that have no entry in run_scores."""
    q = """
        SELECT r.id, r.run_name, r.session_name, r.output_path, r.metadata
        FROM   generation_runs r
        WHERE  r.status = 'completed'
          AND  r.output_path IS NOT NULL
          AND  NOT EXISTS (
                   SELECT 1 FROM run_scores s WHERE s.run_id = r.id
               )
    """
    params: tuple = ()
    if session:
        q += " AND r.session_name = ?"
        params = (session,)
    return conn.execute(q, params).fetchall()


def write_score(
    conn: sqlite3.Connection,
    run_id: int,
    model_used: str,
    dimensions: dict,
    notes: str,
    overall: float,
) -> None:
    letter = _letter(overall)
    conn.execute(
        """INSERT INTO run_scores
               (run_id, scorer, model_used, letter_grade, numeric_score,
                dimensions, notes, scored_at)
           VALUES (?, 'ollama', ?, ?, ?, ?, ?, ?)""",
        (
            run_id,
            model_used,
            letter,
            overall,
            json.dumps(dimensions),
            notes,
            datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        ),
    )
    conn.commit()


def _letter(score: float) -> str:
    if score >= 9:
        return "S+"
    if score >= 8:
        return "S"
    if score >= 7:
        return "B+"
    if score >= 6:
        return "B"
    return "F"


# ---------------------------------------------------------------------------
# Ollama helpers
# ---------------------------------------------------------------------------


def pick_model() -> str | None:
    """Return the best available vision model or None if ollama is unreachable."""
    try:
        with urllib.request.urlopen(f"{OLLAMA_BASE}/api/tags", timeout=5) as r:
            data = json.loads(r.read())
        names = {m["name"].split(":")[0].lower() for m in data.get("models", [])}
        for preferred in PREFERRED_MODELS:
            if preferred in names:
                # Return the full tag from the list so we use the exact model name
                for m in data["models"]:
                    if m["name"].split(":")[0].lower() == preferred:
                        return m["name"]
        # Fall back to first available model that has "llava" or "vision" in the name
        for m in data.get("models", []):
            n = m["name"].lower()
            if "llava" in n or "vision" in n or "bakllava" in n:
                return m["name"]
    except Exception as exc:
        print(f"[WARN] Cannot reach ollama at {OLLAMA_BASE}: {exc}", file=sys.stderr)
    return None


def score_image(model: str, image_path: Path) -> dict | None:
    """
    Call ollama /api/generate with the image encoded as base64.
    Returns parsed JSON dict from the model or None on failure.
    """
    raw = image_path.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")

    payload = json.dumps(
        {"model": model, "prompt": SCORING_PROMPT, "images": [b64], "stream": False}
    ).encode()

    req = urllib.request.Request(
        f"{OLLAMA_BASE}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            resp = json.loads(r.read())
    except urllib.error.URLError as exc:
        print(f"  [WARN] ollama request failed: {exc}", file=sys.stderr)
        return None

    raw_text: str = resp.get("response", "")

    # Extract JSON from the model response (may be wrapped in markdown fences)
    json_str = _extract_json(raw_text)
    if not json_str:
        print(
            f"  [WARN] Could not extract JSON from model response: {raw_text!r}",
            file=sys.stderr,
        )
        return None

    try:
        return json.loads(json_str)
    except json.JSONDecodeError as exc:
        print(f"  [WARN] JSON parse error: {exc} — raw: {json_str!r}", file=sys.stderr)
        return None


def _extract_json(text: str) -> str | None:
    """Pull the first {...} block out of a potentially markdown-wrapped response."""
    text = text.strip()
    # Strip markdown code fences
    for fence in ("```json", "```"):
        if fence in text:
            parts = text.split(fence)
            for part in parts:
                stripped = part.strip().rstrip("`").strip()
                if stripped.startswith("{"):
                    text = stripped
                    break
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        return None
    return text[start : end + 1]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Score miga generation runs with ollama vision."
    )
    parser.add_argument("--session", metavar="NAME", help="Filter by session_name")
    parser.add_argument(
        "--dry-run", action="store_true", help="Preview runs, do not write scores"
    )
    args = parser.parse_args()

    conn = open_db()
    rows = fetch_unscored(conn, args.session)

    if not rows:
        print("No unscored completed runs found.")
        return

    print(f"Found {len(rows)} unscored run(s).")

    if args.dry_run:
        for row in rows:
            print(
                f"  [DRY] id={row['id']}  run={row['run_name']}  path={row['output_path']}"
            )
        return

    model = pick_model()
    if not model:
        print("[ERROR] No ollama vision model available. Aborting.", file=sys.stderr)
        sys.exit(1)

    print(f"Using model: {model}\n")

    scored = 0
    skipped = 0

    for row in rows:
        run_id: int = row["id"]
        run_name: str = row["run_name"]
        output_path: str = row["output_path"]
        image_file = OUT_ROOT / output_path

        print(f"Scoring run {run_id} ({run_name}) -> {image_file}")

        if not image_file.exists():
            print(f"  [SKIP] Image not found: {image_file}")
            skipped += 1
            continue

        result = score_image(model, image_file)
        if result is None:
            print(f"  [SKIP] Scoring failed for run {run_id}.")
            skipped += 1
            continue

        # Validate expected keys exist
        required = {"act_clarity", "anatomy", "prompt_adherence", "overall"}
        missing = required - result.keys()
        if missing:
            print(
                f"  [SKIP] Model response missing keys {missing}: {result}",
                file=sys.stderr,
            )
            skipped += 1
            continue

        overall = float(result["overall"])
        notes = str(result.get("notes", ""))
        dimensions = {
            "act_clarity": result.get("act_clarity"),
            "anatomy": result.get("anatomy"),
            "prompt_adherence": result.get("prompt_adherence"),
        }

        write_score(conn, run_id, model, dimensions, notes, overall)

        letter = _letter(overall)
        print(
            f"  -> {letter} ({overall:.1f})  |  "
            f"act_clarity={dimensions['act_clarity']}  "
            f"anatomy={dimensions['anatomy']}  "
            f"prompt_adherence={dimensions['prompt_adherence']}"
        )
        if notes:
            print(f"     notes: {notes}")
        scored += 1

    print(f"\nDone. scored={scored}  skipped={skipped}")


if __name__ == "__main__":
    main()
