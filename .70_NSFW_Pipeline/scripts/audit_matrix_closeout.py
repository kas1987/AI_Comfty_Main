#!/usr/bin/env python3
"""Audit matrix closeout structure and optionally verify cited Miga run IDs.

Evidence verification confirms only that explicitly cited Miga IDs exist and,
when run metadata contains a matrix ID, that it matches the grade being audited.
It does not judge whether evidence supports a claim or whether images were graded.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

_PIPELINE = Path(__file__).resolve().parents[1]
_MATRIX_ROOT = _PIPELINE / "manual_analysis" / "matrices"
_MIGA_DB = _PIPELINE / "db" / "miga.db"
_SWEEP_ROOT = _PIPELINE / "manual_analysis" / "sweeps"
_FIELDS = (
    "Question / matrix or sweep ID",
    "Scope",
    "Evidence",
    "Evaluator and rubric/version",
    "Readout",
    "Claim and limits",
    "Confidence",
    "Status / disposition",
    "Consolidated into",
    "Next slice",
)
_PLACEHOLDER = re.compile(r"^(?:tbd|todo|fill\s+in|pending\s+review)\s*\.?$", re.I)


def _closeout_block(markdown: str) -> str | None:
    lines = markdown.splitlines()
    start = next(
        (i for i, line in enumerate(lines) if re.match(r"^#{1,6}\s+Batch closeout\s*$", line, re.I)),
        None,
    )
    if start is None:
        return None
    end = next(
        (i for i in range(start + 1, len(lines)) if re.match(r"^#{1,6}\s+", lines[i])),
        len(lines),
    )
    return "\n".join(lines[start + 1 : end])


def _closeout_values(markdown: str) -> dict[str, str]:
    block = _closeout_block(markdown)
    if block is None:
        return {}
    values: dict[str, str] = {}
    for line in block.splitlines():
        match = re.match(r"^\s*[-*]\s*([^:]+):\s*(.*?)\s*$", line)
        if match:
            values[match.group(1).strip().casefold()] = match.group(2).strip()
    return values


def _audit_grade(markdown: str) -> dict[str, list[str]]:
    block = _closeout_block(markdown)
    if block is None:
        return {"missing": list(_FIELDS), "placeholder": []}
    values = _closeout_values(markdown)
    missing: list[str] = []
    placeholder: list[str] = []
    for field in _FIELDS:
        value = values.get(field.casefold())
        if not value:
            missing.append(field)
        elif _PLACEHOLDER.fullmatch(value):
            placeholder.append(field)
    return {"missing": missing, "placeholder": placeholder}


def _miga_id_groups(value: str) -> tuple[list[tuple[list[int], bool]], list[str]]:
    """Read Miga ID citations and whether the local text declares them reused."""
    groups: list[tuple[list[int], bool]] = []
    errors: list[str] = []
    label = re.compile(r"\bMiga\s+(?:run\s+)?(?:IDs?|runs?)\b\s*:?[ \t]*", re.I)
    number = re.compile(r"`?(\d+)(?:\s*[-–—]\s*(\d+))?`?")
    for citation in label.finditer(value):
        context_start = max(
            value.rfind("\n", 0, citation.start()),
            value.rfind(";", 0, citation.start()),
            value.rfind(".", 0, citation.start()),
        ) + 1
        reused = bool(
            re.search(
                r"\b(?:reused|reuse|carried\s+over|parent)\b",
                value[context_start : citation.start()],
                re.I,
            )
        )
        ids: set[int] = set()
        cursor = citation.end()
        while cursor < len(value):
            while cursor < len(value) and (value[cursor].isspace() or value[cursor] == "`"):
                cursor += 1
            match = number.match(value, cursor)
            if not match:
                break
            first = int(match.group(1))
            last = int(match.group(2) or first)
            if last < first:
                errors.append(f"invalid run-ID range {first}-{last}")
            elif last - first > 5000:
                errors.append(f"run-ID range {first}-{last} exceeds 5000 IDs")
            else:
                ids.update(range(first, last + 1))
            cursor = match.end()
            while cursor < len(value) and (value[cursor].isspace() or value[cursor] == "`"):
                cursor += 1
            if cursor < len(value) and value[cursor] == ",":
                cursor += 1
                continue
            if value[cursor : cursor + 3].casefold() == "and":
                cursor += 3
                continue
            break
        if ids:
            groups.append((sorted(ids), reused))
    return groups, errors


def _miga_ids_from_evidence(value: str) -> tuple[list[int], list[str]]:
    """Read explicit `Miga run IDs` citations without interpreting other numbers."""
    groups, errors = _miga_id_groups(value)
    return sorted({run_id for ids, _ in groups for run_id in ids}), errors


def _declared_run_plan(scope: str) -> int | None:
    match = re.search(
        r"\b(\d+)\s+planned\s+(?:generation\s+)?runs?\b", scope, re.I
    )
    return int(match.group(1)) if match else None


def _verify_miga_evidence(
    evidence: str, matrix_id: str, miga_db: Path, *, scope: str = ""
) -> dict[str, Any]:
    groups, parse_errors = _miga_id_groups("\n".join((scope, evidence)))
    run_ids = sorted({run_id for ids, _ in groups for run_id in ids})
    reuse_declared = {
        run_id
        for ids, reused in groups
        if reused
        for run_id in ids
    }
    result: dict[str, Any] = {
        "status": "unverifiable" if not run_ids else "verified",
        "referenced_run_ids": run_ids,
        "missing_run_ids": [],
        "matrix_mismatches": {},
        "related_matrix_run_ids": {},
        "matrix_id_unknown_run_ids": [],
        "parse_errors": parse_errors,
        "matrix_run_row_count": None,
        "cited_matrix_run_row_count": None,
        "uncited_matrix_run_ids": [],
        "declared_planned_run_count": _declared_run_plan(scope),
        "coverage_status": "unverifiable",
    }
    if not run_ids and parse_errors:
        result["status"] = "invalid_reference"

    db = Path(miga_db).resolve()
    conn = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows: list[sqlite3.Row] = []
        for offset in range(0, len(run_ids), 900):
            chunk = run_ids[offset : offset + 900]
            placeholders = ",".join("?" for _ in chunk)
            rows.extend(
                conn.execute(
                    f"SELECT id, metadata FROM generation_runs WHERE id IN ({placeholders})",
                    chunk,
                ).fetchall()
            )
        matrix_run_ids: set[int] = set()
        for row in conn.execute("SELECT id, metadata FROM generation_runs"):
            try:
                metadata = json.loads(row["metadata"] or "{}")
            except (TypeError, json.JSONDecodeError):
                metadata = {}
            if isinstance(metadata, dict) and metadata.get("matrix_id") == matrix_id:
                matrix_run_ids.add(int(row["id"]))
    finally:
        conn.close()

    found = {int(row["id"]): row for row in rows}
    cited_matrix_run_ids = matrix_run_ids.intersection(run_ids)
    result["matrix_run_row_count"] = len(matrix_run_ids)
    result["cited_matrix_run_row_count"] = len(cited_matrix_run_ids)
    result["uncited_matrix_run_ids"] = sorted(matrix_run_ids.difference(run_ids))
    plan_count = result["declared_planned_run_count"]
    if plan_count is not None and len(matrix_run_ids) < plan_count:
        result["coverage_status"] = "partial_vs_declared_plan"
    elif plan_count is not None and len(matrix_run_ids) > plan_count:
        result["coverage_status"] = "more_miga_rows_than_declared_plan"
    elif result["uncited_matrix_run_ids"]:
        result["coverage_status"] = "uncited_matrix_rows"
    elif not run_ids:
        result["coverage_status"] = "no_explicit_run_ids"
    elif plan_count is not None:
        result["coverage_status"] = "matches_declared_plan"
    else:
        result["coverage_status"] = "all_recorded_matrix_runs_cited"
    result["missing_run_ids"] = [run_id for run_id in run_ids if run_id not in found]
    for run_id, row in found.items():
        try:
            metadata = json.loads(row["metadata"] or "{}")
        except (TypeError, json.JSONDecodeError):
            metadata = {}
        observed_matrix = metadata.get("matrix_id") if isinstance(metadata, dict) else None
        if not observed_matrix:
            result["matrix_id_unknown_run_ids"].append(run_id)
        elif observed_matrix != matrix_id:
            destination = (
                "related_matrix_run_ids" if run_id in reuse_declared else "matrix_mismatches"
            )
            result[destination][str(run_id)] = observed_matrix

    if result["missing_run_ids"] or result["matrix_mismatches"] or parse_errors:
        result["status"] = "mismatch" if not parse_errors else "invalid_reference"
    elif result["matrix_id_unknown_run_ids"]:
        result["status"] = "partially_verified"
    elif result["related_matrix_run_ids"]:
        result["status"] = "verified_with_related_runs"
    return result


def audit_matrix_closeout(
    matrix_root: Path = _MATRIX_ROOT,
    *,
    matrix_id: str | None = None,
    miga_db: Path | None = None,
) -> dict[str, Any]:
    """Audit closeout structure and optionally resolve its explicit Miga citations."""
    root = Path(matrix_root)
    dirs = [root / matrix_id] if matrix_id else sorted(p for p in root.iterdir() if p.is_dir())
    boards: list[dict[str, Any]] = []
    for directory in dirs:
        if not directory.is_dir():
            boards.append({"matrix_id": directory.name, "grade_file": False, "missing": ["GRADES.md"], "placeholder": []})
            continue
        grades = directory / "GRADES.md"
        if not grades.is_file():
            boards.append({"matrix_id": directory.name, "grade_file": False, "missing": ["GRADES.md"], "placeholder": []})
            continue
        markdown = grades.read_text(encoding="utf-8", errors="replace")
        fields = _audit_grade(markdown)
        board = {"matrix_id": directory.name, "grade_file": True, **fields}
        if miga_db is not None:
            if _closeout_block(markdown) is None:
                board["miga_evidence"] = {"status": "missing_closeout"}
            else:
                values = _closeout_values(markdown)
                board["miga_evidence"] = _verify_miga_evidence(
                    values.get("evidence", ""),
                    directory.name,
                    miga_db,
                    scope=values.get("scope", ""),
                )
        boards.append(board)

    missing_grade = sum(not board["grade_file"] for board in boards)
    no_closeout = sum(board["grade_file"] and "Confidence" in board["missing"] for board in boards)
    incomplete = sum(board["grade_file"] and bool(board["missing"]) for board in boards)
    result = {
        "matrix_count": len(boards),
        "with_grade_file": len(boards) - missing_grade,
        "missing_grade_file": missing_grade,
        "incomplete_closeout": incomplete,
        "without_closeout_section": no_closeout,
        "boards": boards,
    }
    if miga_db is not None:
        evidence_counts: dict[str, int] = {}
        coverage_counts: dict[str, int] = {}
        for board in boards:
            evidence = board.get("miga_evidence", {})
            status = evidence.get("status", "not_checked")
            evidence_counts[status] = evidence_counts.get(status, 0) + 1
            coverage = evidence.get("coverage_status", "not_checked")
            coverage_counts[coverage] = coverage_counts.get(coverage, 0) + 1
        result["miga_evidence_status_counts"] = dict(sorted(evidence_counts.items()))
        result["miga_coverage_status_counts"] = dict(sorted(coverage_counts.items()))
    return result


def _verify_sweep_batch(markdown: str, batch_path: Path, miga_db: Path) -> dict[str, Any]:
    """Verify explicit Miga IDs resolve to this exact sweep batch."""
    if _closeout_block(markdown) is None:
        return {"status": "missing_closeout", "referenced_run_ids": []}
    values = _closeout_values(markdown)
    evidence = values.get("evidence", "")
    scope = values.get("scope", "")
    groups, parse_errors = _miga_id_groups("\n".join((scope, evidence)))
    run_ids = sorted({run_id for ids, _ in groups for run_id in ids})
    result: dict[str, Any] = {
        "status": "unverifiable" if not run_ids else "verified",
        "referenced_run_ids": run_ids,
        "missing_run_ids": [],
        "batch_mismatches": {},
        "unscoped_run_ids": [],
        "uncited_batch_run_ids": [],
        "parse_errors": parse_errors,
        "declared_planned_run_count": _declared_run_plan(scope),
        "coverage_status": "unverifiable",
    }
    conn = sqlite3.connect(Path(miga_db).resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("SELECT id, metadata FROM generation_runs").fetchall()
    finally:
        conn.close()
    batch_id = batch_path.stem.removeprefix("BATCH_")
    batch_rows: set[int] = set()
    cited_rows: set[int] = set()
    found: dict[int, str | None] = {}
    for row in rows:
        try:
            metadata = json.loads(row["metadata"] or "{}")
        except (TypeError, json.JSONDecodeError):
            metadata = {}
        metadata = metadata if isinstance(metadata, dict) else {}
        row_id = int(row["id"])
        observed_batch = metadata.get("sweep_batch_id")
        if observed_batch == batch_id:
            batch_rows.add(row_id)
        if row_id in run_ids:
            found[row_id] = observed_batch
    result["missing_run_ids"] = [run_id for run_id in run_ids if run_id not in found]
    for run_id in run_ids:
        observed_batch = found.get(run_id)
        if observed_batch == batch_id:
            cited_rows.add(run_id)
        elif run_id in found and observed_batch is None:
            result["unscoped_run_ids"].append(run_id)
        elif run_id in found:
            result["batch_mismatches"][str(run_id)] = observed_batch
    result["uncited_batch_run_ids"] = sorted(batch_rows - cited_rows)
    plan = result["declared_planned_run_count"]
    if plan is not None and len(batch_rows) < plan:
        result["coverage_status"] = "partial_vs_declared_plan"
    elif plan is not None and len(batch_rows) > plan:
        result["coverage_status"] = "more_miga_rows_than_declared_plan"
    elif result["uncited_batch_run_ids"]:
        result["coverage_status"] = "uncited_batch_rows"
    elif not run_ids:
        result["coverage_status"] = "no_explicit_run_ids"
    elif plan is not None:
        result["coverage_status"] = "matches_declared_plan"
    else:
        result["coverage_status"] = "all_recorded_batch_runs_cited"
    if result["missing_run_ids"] or result["batch_mismatches"] or parse_errors:
        result["status"] = "mismatch" if not parse_errors else "invalid_reference"
    elif result["uncited_batch_run_ids"]:
        result["status"] = "incomplete_coverage"
    elif result["unscoped_run_ids"]:
        result["status"] = "legacy_ids_exist_unscoped"
        result["coverage_status"] = "legacy_cited_runs_no_batch_tag"
    return result


def audit_sweep_batches(sweep_root: Path = _SWEEP_ROOT, *, miga_db: Path | None = None) -> dict[str, Any]:
    """Audit durable sweep batch closeouts and optionally verify Miga linkage."""
    root = Path(sweep_root)
    paths = sorted(root.glob("**/BATCH_*.md")) if root.exists() else []
    batches = []
    for path in paths:
        markdown = path.read_text(encoding="utf-8", errors="replace")
        board = {"batch": str(path.relative_to(root)).replace("\\", "/"), **_audit_grade(markdown)}
        if miga_db is not None:
            board["miga_evidence"] = _verify_sweep_batch(markdown, path, miga_db)
        batches.append(board)
    result: dict[str, Any] = {
        "sweep_batch_count": len(batches),
        "incomplete_closeout": sum(bool(row["missing"] or row["placeholder"]) for row in batches),
        "batches": batches,
    }
    if miga_db is not None:
        result["miga_evidence_status_counts"] = dict(sorted(
            (status, sum(row.get("miga_evidence", {}).get("status") == status for row in batches))
            for status in {row.get("miga_evidence", {}).get("status", "not_checked") for row in batches}
        ))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix", help="Audit one matrix ID")
    parser.add_argument("--matrix-root", type=Path, default=_MATRIX_ROOT)
    parser.add_argument("--sweep-root", type=Path, default=_SWEEP_ROOT,
                        help="Also audit BATCH_*.md sweep closeouts under this directory")
    parser.add_argument(
        "--verify-evidence",
        action="store_true",
        help="Read-only verification of explicit Miga run-ID citations and matrix ownership",
    )
    parser.add_argument("--miga-db", type=Path, default=_MIGA_DB)
    parser.add_argument("--json", action="store_true", help="Print full per-board audit as JSON")
    args = parser.parse_args()
    result = audit_matrix_closeout(
        args.matrix_root,
        matrix_id=args.matrix,
        miga_db=args.miga_db if args.verify_evidence else None,
    )
    if args.json:
        result["sweeps"] = audit_sweep_batches(
            args.sweep_root, miga_db=args.miga_db if args.verify_evidence else None
        )
        print(json.dumps(result, indent=2))
    else:
        print(json.dumps({key: value for key, value in result.items() if key != "boards"}, indent=2))
        sweep_result = audit_sweep_batches(
            args.sweep_root, miga_db=args.miga_db if args.verify_evidence else None
        )
        print("sweep batches:", json.dumps({key: value for key, value in sweep_result.items() if key != "batches"}))
        no_grades = [b["matrix_id"] for b in result["boards"] if not b["grade_file"]]
        no_section = [
            b["matrix_id"] for b in result["boards"]
            if b["grade_file"] and "Confidence" in b["missing"]
        ]
        partial = [
            f"{b['matrix_id']}({len(b['missing'])} missing, {len(b['placeholder'])} placeholder)"
            for b in result["boards"]
            if b["grade_file"] and "Confidence" not in b["missing"] and (b["missing"] or b["placeholder"])
        ]
        for label, values in (("no GRADES.md", no_grades), ("no structured closeout section", no_section), ("partial closeout", partial)):
            if values:
                print(f"{label}: {', '.join(values)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
