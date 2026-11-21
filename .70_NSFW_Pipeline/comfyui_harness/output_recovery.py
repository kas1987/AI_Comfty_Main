"""Safely reconnect retained Comfy PNGs to existing nonterminal Miga runs.

This records artifact identity only. It never changes a run's terminal status.
"""
from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from comfyui_harness.db import MIGA_DB
from comfyui_harness.paths import MATRIX_SEEDS_OUT


@dataclass(frozen=True)
class OutputCandidate:
    run_id: int
    output_path: str
    matrix_id: str | None
    graph_sha256: str


@dataclass
class OutputRecoveryPlan:
    candidates: list[OutputCandidate] = field(default_factory=list)
    skipped: dict[str, int] = field(default_factory=dict)

    def skip(self, reason: str) -> None:
        self.skipped[reason] = self.skipped.get(reason, 0) + 1

    def summary(self) -> dict[str, Any]:
        return {
            "candidate_count": len(self.candidates),
            "skipped": dict(sorted(self.skipped.items())),
            "candidates": [asdict(candidate) for candidate in self.candidates],
        }


def _graph_key(graph: dict[str, Any]) -> str:
    import hashlib

    payload = json.dumps(graph, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _load_graph(path: Path) -> dict[str, Any] | None:
    try:
        from PIL import Image

        with Image.open(path) as image:
            raw = (image.info or {}).get("prompt")
        graph = json.loads(raw) if isinstance(raw, str) else None
    except Exception:
        return None
    return graph if isinstance(graph, dict) else None


def _record_identity(row: sqlite3.Row) -> tuple[str, dict[str, Any]] | None:
    try:
        metadata = json.loads(row["metadata"] or "{}")
    except (TypeError, json.JSONDecodeError):
        return None
    if not isinstance(metadata, dict):
        return None
    spec = metadata.get("spec") or {}
    prefix = spec.get("output_prefix") if isinstance(spec, dict) else None
    graph = metadata.get("graph")
    if not isinstance(prefix, str) or not prefix or not isinstance(graph, dict):
        return None
    return prefix, graph


def _record_parts(row: sqlite3.Row, output_dir: Path) -> tuple[str, dict[str, Any], Path] | None:
    try:
        metadata = json.loads(row["metadata"] or "{}")
    except (TypeError, json.JSONDecodeError):
        return None
    identity = _record_identity(row)
    if not isinstance(metadata, dict) or identity is None:
        return None
    declared_root = metadata.get("output_dir")
    if not isinstance(declared_root, str):
        return None
    try:
        if Path(declared_root).resolve() != output_dir.resolve():
            return None
        prefix, graph = identity
        relative = Path(prefix.replace("\\", "/"))
        if relative.is_absolute() or relative.drive:
            return None
        root = output_dir.resolve()
        parent = (root / relative.parent).resolve()
        parent.relative_to(root)
    except (OSError, ValueError):
        return None
    return prefix, graph, parent


def _matching_files(prefix: str, parent: Path, graph: dict[str, Any]) -> list[Path]:
    base = Path(prefix.replace("\\", "/")).name
    name_pattern = re.compile(re.escape(base) + r"_\d+_\.png$")
    if not parent.is_dir():
        return []
    try:
        files = [path for path in parent.glob(base + "_*.png") if path.is_file()]
    except OSError:
        return []
    return [path for path in files if name_pattern.fullmatch(path.name) and _load_graph(path) == graph]


def discover_recoverable_outputs(
    *, db_path: Path = MIGA_DB, output_dir: Path = MATRIX_SEEDS_OUT
) -> OutputRecoveryPlan:
    """Find unique expected-prefix PNGs whose embedded Comfy graph exactly matches Miga."""
    plan = OutputRecoveryPlan()
    conn = sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT id, status, output_path, metadata FROM generation_runs ORDER BY id"
        ).fetchall()
    finally:
        conn.close()

    indexed: dict[tuple[str, str], list[int]] = {}
    parsed: dict[int, tuple[str, dict[str, Any], Path, str]] = {}
    for row in rows:
        identity = _record_identity(row)
        if identity is not None:
            indexed.setdefault((identity[0], _graph_key(identity[1])), []).append(int(row["id"]))
        parts = _record_parts(row, output_dir)
        if parts is None:
            continue
        prefix, graph, parent = parts
        graph_hash = _graph_key(graph)
        parsed[int(row["id"])] = (prefix, graph, parent, graph_hash)

    for row in rows:
        if row["status"] not in ("pending", "running") or row["output_path"]:
            continue
        run_id = int(row["id"])
        data = parsed.get(run_id)
        if data is None:
            plan.skip("missing_or_outside_output_metadata")
            continue
        prefix, graph, parent, graph_hash = data
        if len(indexed.get((prefix, graph_hash), [])) != 1:
            plan.skip("multiple_miga_rows_match_graph_and_prefix")
            continue
        files = _matching_files(prefix, parent, graph)
        if len(files) != 1:
            plan.skip("no_exact_png" if not files else "multiple_exact_pngs")
            continue
        try:
            relative_path = files[0].resolve().relative_to(output_dir.resolve()).as_posix()
        except (OSError, ValueError):
            plan.skip("output_path_outside_root")
            continue
        matrix_id = None
        try:
            metadata = json.loads(row["metadata"] or "{}")
            value = metadata.get("matrix_id")
            matrix_id = value if isinstance(value, str) else None
        except (TypeError, json.JSONDecodeError):
            pass
        plan.candidates.append(OutputCandidate(run_id, relative_path, matrix_id, graph_hash))
    return plan


def apply_recovered_outputs(
    candidates: list[OutputCandidate],
    *,
    db_path: Path = MIGA_DB,
    output_dir: Path = MATRIX_SEEDS_OUT,
) -> dict[str, Any]:
    """Attach revalidated output paths; leave `status` and `completed_at` unchanged."""
    applied: list[int] = []
    skipped: dict[str, int] = {}
    db = Path(db_path)
    conn = sqlite3.connect(str(db), timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("BEGIN IMMEDIATE")
        all_rows = conn.execute(
            "SELECT id, status, output_path, metadata FROM generation_runs"
        ).fetchall()
        identities: dict[tuple[str, str], list[int]] = {}
        for other in all_rows:
            other_identity = _record_identity(other)
            if other_identity:
                identities.setdefault(
                    (other_identity[0], _graph_key(other_identity[1])), []
                ).append(int(other["id"]))
        by_id = {int(row["id"]): row for row in all_rows}
        for candidate in candidates:
            row = by_id.get(candidate.run_id)
            reason = None
            if row is None:
                reason = "run_missing"
            elif row["status"] not in ("pending", "running") or row["output_path"]:
                reason = "run_state_changed"
            else:
                parts = _record_parts(row, output_dir)
                if parts is None:
                    reason = "metadata_changed_or_invalid"
                else:
                    prefix, graph, parent = parts
                    graph_hash = _graph_key(graph)
                    if identities.get((prefix, graph_hash)) != [candidate.run_id]:
                        reason = "miga_identity_no_longer_unique"
                    else:
                        files = _matching_files(prefix, parent, graph)
                        try:
                            relative_path = (
                                files[0].resolve().relative_to(output_dir.resolve()).as_posix()
                                if len(files) == 1 else None
                            )
                        except (OSError, ValueError):
                            relative_path = None
                        if len(files) != 1 or relative_path != candidate.output_path:
                            reason = "png_identity_no_longer_unique"
                        elif graph_hash != candidate.graph_sha256:
                            reason = "graph_changed"
                        else:
                            metadata = json.loads(row["metadata"] or "{}")
                            metadata["output_path_recovery"] = {
                                "method": "exact_comfy_prompt_graph",
                                "graph_sha256": graph_hash,
                                "status_preserved": row["status"],
                                "recovered_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                            }
                            cursor = conn.execute(
                                """UPDATE generation_runs
                                   SET output_path=?, metadata=?
                                   WHERE id=? AND status IN ('pending','running') AND output_path IS NULL""",
                                (candidate.output_path, json.dumps(metadata), candidate.run_id),
                            )
                            if cursor.rowcount == 1:
                                applied.append(candidate.run_id)
                                row = dict(row)
                                row["output_path"] = candidate.output_path
                                row["metadata"] = json.dumps(metadata)
                                by_id[candidate.run_id] = row
                            else:
                                reason = "run_state_changed"
            if reason:
                skipped[reason] = skipped.get(reason, 0) + 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    if applied and db.resolve() == MIGA_DB.resolve():
        from comfyui_harness.hub_indexes import index_run_safe

        for run_id in applied:
            index_run_safe(run_id)
    return {"applied_count": len(applied), "applied_run_ids": applied, "skipped": skipped}
