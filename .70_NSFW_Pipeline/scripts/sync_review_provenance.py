#!/usr/bin/env python3
"""Add source-file reviewer metadata to matching Miga human score records.

Dry-run by default. Score values, dimensions, scorer, and run state are preserved.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any

_PIPELINE = Path(__file__).resolve().parents[1]
_SCORE_ROOT = _PIPELINE / "manual_analysis" / "matrices"
_MIGA_DB = _PIPELINE / "db" / "miga.db"


def _sources(matrix_root: Path) -> tuple[dict[int, tuple[dict[str, Any], str]], dict[str, int]]:
    records: dict[int, tuple[dict[str, Any], str]] = {}
    conflicting_ids: set[int] = set()
    skipped: dict[str, int] = {}
    for score_path in sorted(Path(matrix_root).glob("*/SCORES.json")):
        try:
            data = json.loads(score_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            skipped["invalid_score_file"] = skipped.get("invalid_score_file", 0) + 1
            continue
        if not isinstance(data, dict) or not data.get("reviewer") or not data.get("source"):
            skipped["missing_reviewer_or_source"] = skipped.get("missing_reviewer_or_source", 0) + 1
            continue
        try:
            source_ref = score_path.resolve().relative_to(_PIPELINE.resolve()).as_posix()
        except ValueError:
            source_ref = f"manual_analysis/matrices/{score_path.parent.name}/SCORES.json"
        for score in data.get("scores", []):
            try:
                run_id = int(score["run_id"])
            except (TypeError, KeyError, ValueError):
                skipped["invalid_score_entry"] = skipped.get("invalid_score_entry", 0) + 1
                continue
            provenance = {
                key: data[key]
                for key in ("reviewer", "source", "reviewed_at", "rubric", "rubric_version")
                if data.get(key) not in (None, "")
            }
            provenance["score_record"] = source_ref
            if run_id in conflicting_ids:
                continue
            if run_id in records and records[run_id] != (provenance, source_ref):
                records.pop(run_id, None)
                conflicting_ids.add(run_id)
                skipped["conflicting_source_files"] = skipped.get("conflicting_source_files", 0) + 1
                continue
            records[run_id] = (provenance, source_ref)
    return records, skipped


def plan_provenance_sync(
    *, miga_db: Path = _MIGA_DB, matrix_root: Path = _SCORE_ROOT
) -> dict[str, Any]:
    records, skipped = _sources(matrix_root)
    db = Path(miga_db).resolve()
    conn = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    candidates: list[dict[str, Any]] = []
    already = 0
    try:
        for run_id, (provenance, source_ref) in records.items():
            rows = conn.execute(
                "SELECT id, scorer, dimensions, artifacts FROM run_scores WHERE run_id=?",
                (run_id,),
            ).fetchall()
            if not rows:
                skipped["missing_miga_score"] = skipped.get("missing_miga_score", 0) + 1
                continue
            if len(rows) != 1:
                skipped["multiple_miga_scores"] = skipped.get("multiple_miga_scores", 0) + 1
                continue
            row = rows[0]
            try:
                dimensions = json.loads(row["dimensions"] or "{}")
                artifacts = json.loads(row["artifacts"] or "{}")
            except json.JSONDecodeError:
                skipped["invalid_miga_json"] = skipped.get("invalid_miga_json", 0) + 1
                continue
            if row["scorer"] != "user" or dimensions.get("_source") != provenance["source"]:
                skipped["score_source_mismatch"] = skipped.get("score_source_mismatch", 0) + 1
                continue
            if not isinstance(artifacts, dict):
                skipped["invalid_miga_artifacts"] = skipped.get("invalid_miga_artifacts", 0) + 1
                continue
            conflicts = [key for key, value in provenance.items() if key in artifacts and artifacts[key] != value]
            if conflicts:
                skipped["provenance_conflict"] = skipped.get("provenance_conflict", 0) + 1
                continue
            if all(artifacts.get(key) == value for key, value in provenance.items()):
                already += 1
                continue
            merged = {**artifacts, **provenance}
            candidates.append({
                "score_id": int(row["id"]),
                "run_id": run_id,
                "source_ref": source_ref,
                "artifacts": merged,
            })
    finally:
        conn.close()
    return {
        "source_score_rows": len(records),
        "already_linked": already,
        "would_update": len(candidates),
        "skipped": dict(sorted(skipped.items())),
        "candidates": candidates,
    }


def apply_provenance_sync(plan: dict[str, Any], *, miga_db: Path = _MIGA_DB) -> dict[str, Any]:
    conn = sqlite3.connect(str(Path(miga_db).resolve()), timeout=30)
    updated: list[int] = []
    skipped: dict[str, int] = {}
    try:
        conn.execute("BEGIN IMMEDIATE")
        for candidate in plan["candidates"]:
            row = conn.execute(
                "SELECT artifacts FROM run_scores WHERE id=? AND run_id=?",
                (candidate["score_id"], candidate["run_id"]),
            ).fetchone()
            if row is None:
                reason = "score_row_changed"
            else:
                try:
                    artifacts = json.loads(row[0] or "{}")
                except json.JSONDecodeError:
                    reason = "invalid_miga_json"
                else:
                    proposed = candidate["artifacts"]
                    if any(key in artifacts and artifacts[key] != value for key, value in proposed.items()):
                        reason = "provenance_changed"
                    else:
                        merged = {**artifacts, **proposed}
                        cursor = conn.execute(
                            "UPDATE run_scores SET artifacts=? WHERE id=? AND run_id=?",
                            (json.dumps(merged, sort_keys=True), candidate["score_id"], candidate["run_id"]),
                        )
                        if cursor.rowcount == 1:
                            updated.append(candidate["score_id"])
                            continue
                        reason = "score_row_changed"
            skipped[reason] = skipped.get(reason, 0) + 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return {"updated_count": len(updated), "updated_score_ids": updated, "skipped": skipped}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Write reviewer provenance into Miga artifacts")
    parser.add_argument("--miga-db", type=Path, default=_MIGA_DB)
    parser.add_argument("--matrix-root", type=Path, default=_SCORE_ROOT)
    parser.add_argument("--json", action="store_true", help="Include full candidate metadata")
    args = parser.parse_args()
    plan = plan_provenance_sync(miga_db=args.miga_db, matrix_root=args.matrix_root)
    result = {key: value for key, value in plan.items() if key != "candidates"}
    result["mode"] = "apply" if args.apply else "dry_run"
    if args.apply:
        applied = apply_provenance_sync(plan, miga_db=args.miga_db)
        if not args.json:
            applied.pop("updated_score_ids", None)
        result["apply"] = applied
    else:
        result["apply"] = {"updated_count": 0, "dry_run": True}
    if args.json:
        result["candidates"] = plan["candidates"]
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
