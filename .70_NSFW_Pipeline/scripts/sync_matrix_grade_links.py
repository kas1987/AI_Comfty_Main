#!/usr/bin/env python3
"""Link indexed matrix runs to their existing matrix-level GRADES.md files.

Dry-run by default. `--apply` adds missing Run Index grade_links; it does not
write grade content or change any run status, score, or matrix disposition.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_PIPELINE = Path(__file__).resolve().parents[1]
_SCRIPTS = _PIPELINE / "scripts"
for _path in (_PIPELINE, _SCRIPTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from comfyui_harness.run_index import RUN_INDEX_DB  # noqa: E402


def _grade_ref(matrix_id: str, matrix_root: Path) -> str | None:
    if not matrix_id or Path(matrix_id).name != matrix_id or matrix_id in {".", ".."}:
        return None
    root = matrix_root.resolve()
    grades = (root / matrix_id / "GRADES.md").resolve()
    try:
        grades.relative_to(root)
    except ValueError:
        return None
    if not grades.is_file():
        return None
    return f"manual_analysis/matrices/{matrix_id}/GRADES.md"


def sync_matrix_grade_links(
    *, index_db: Path = RUN_INDEX_DB, matrix_root: Path = _PIPELINE / "manual_analysis" / "matrices",
    apply: bool = False,
) -> dict[str, Any]:
    """Report or add one canonical GRADES.md pointer per indexed matrix run."""
    index_db = Path(index_db).resolve()
    if apply:
        conn = sqlite3.connect(str(index_db), timeout=30)
    else:
        conn = sqlite3.connect(index_db.as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        if apply:
            conn.execute("BEGIN IMMEDIATE")
        rows = conn.execute(
            """SELECT r.miga_run_id, r.matrix_id,
                      EXISTS(SELECT 1 FROM grade_links g
                             WHERE g.miga_run_id=r.miga_run_id
                               AND g.source='grades_md'
                               AND g.ref='manual_analysis/matrices/' || r.matrix_id || '/GRADES.md') AS linked
               FROM run_index r WHERE r.matrix_id IS NOT NULL AND r.matrix_id!=''
               ORDER BY r.matrix_id, r.miga_run_id"""
        ).fetchall()
        plan: list[tuple[int, str, bool]] = []
        skipped: dict[str, int] = {}
        for row in rows:
            ref = _grade_ref(str(row["matrix_id"]), Path(matrix_root))
            if ref is None:
                reason = "invalid_matrix_id" if Path(str(row["matrix_id"])).name != str(row["matrix_id"]) else "missing_grade_file"
                skipped[reason] = skipped.get(reason, 0) + 1
                continue
            plan.append((int(row["miga_run_id"]), ref, bool(row["linked"])))

        missing = [(run_id, ref) for run_id, ref, linked in plan if not linked]
        inserted = 0
        if apply:
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            for run_id, ref in missing:
                cursor = conn.execute(
                    """INSERT INTO grade_links
                         (miga_run_id, source, ref, letter_grade, numeric_score, note, linked_at)
                       VALUES(?, 'grades_md', ?, NULL, NULL, '', ?)
                       ON CONFLICT(miga_run_id, source, ref) DO NOTHING""",
                    (run_id, ref, now),
                )
                inserted += cursor.rowcount
            conn.commit()
    except Exception:
        if apply:
            conn.rollback()
        raise
    finally:
        conn.close()

    matrix_ids = {ref.split("/")[2] for _, ref, _ in plan}
    return {
        "mode": "apply" if apply else "dry_run",
        "indexed_matrix_runs": len(rows),
        "matrices_with_grade_files": len(matrix_ids),
        "eligible_runs": len(plan),
        "already_linked": len(plan) - len(missing),
        "would_add": len(missing),
        "added": inserted,
        "skipped": dict(sorted(skipped.items())),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Add missing Run Index grade pointers")
    parser.add_argument("--index-db", type=Path, default=RUN_INDEX_DB)
    parser.add_argument("--matrix-root", type=Path, default=_PIPELINE / "manual_analysis" / "matrices")
    args = parser.parse_args()
    print(json.dumps(sync_matrix_grade_links(
        index_db=args.index_db, matrix_root=args.matrix_root, apply=args.apply
    ), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
