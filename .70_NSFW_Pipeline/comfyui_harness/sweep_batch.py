"""Durable Markdown closeouts for non-matrix Generation Run batches.

Run history remains authoritative in Miga. This module writes the batch-level
scope, categorical review, confidence, disposition, and next slice while
keeping each review linked to its exact Miga run ID.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re


@dataclass(frozen=True)
class SweepBatchRun:
    run_id: int
    label: str
    run_name: str
    seed: int
    status: str
    prompt_id: str | None = None
    output_path: str | None = None
    workflow_path: str | None = None
    review_label: str | None = None
    observation: str = ""
    proposed_action: str = ""


@dataclass(frozen=True)
class SweepBatchRecord:
    sweep_id: str
    batch_id: str
    question: str
    scope: str
    runs: tuple[SweepBatchRun, ...]
    evaluator: str
    rubric: str
    readout: str
    claim_and_limits: str
    confidence: str
    disposition: str
    consolidated_into: str
    next_slice: str


def _md(value: object) -> str:
    """Keep one record inside a Markdown table cell or line."""
    return re.sub(r"[\r\n]+", " ", str(value or "")).replace("|", "\\|").strip()


def _run_id_ranges(run_ids: list[int]) -> str:
    ids = sorted(set(run_ids))
    if not ids:
        return "none"
    ranges: list[str] = []
    start = previous = ids[0]
    for run_id in ids[1:]:
        if run_id == previous + 1:
            previous = run_id
            continue
        ranges.append(f"{start}–{previous}" if start != previous else str(start))
        start = previous = run_id
    ranges.append(f"{start}–{previous}" if start != previous else str(start))
    return ", ".join(f"`{item}`" for item in ranges)


def render_sweep_batch(record: SweepBatchRecord) -> str:
    """Render a complete closeout with per-run references and review labels."""
    run_ids = _run_id_ranges([run.run_id for run in record.runs])
    lines = [
        f"# {record.sweep_id} — batch {record.batch_id}",
        "",
        "### Batch closeout",
        f"- Question / matrix or sweep ID: `{_md(record.sweep_id)}` — {_md(record.question)}",
        f"- Scope: {_md(record.scope)}",
        f"- Evidence: Miga run IDs {run_ids}; see the per-run table below. Numeric or model-based Score Evidence, when present, remains attached to those Miga runs.",
        f"- Evaluator and rubric/version: {_md(record.evaluator)}; {_md(record.rubric)}",
        f"- Readout: {_md(record.readout)}",
        f"- Claim and limits: {_md(record.claim_and_limits)}",
        f"- Confidence: {_md(record.confidence)}",
        f"- Status / disposition: {_md(record.disposition)}",
        f"- Consolidated into: {_md(record.consolidated_into)}",
        f"- Next slice: {_md(record.next_slice)}",
        "",
        "## Per-run record",
        "",
        "| Miga ID | Item | Seed | Status | Comfy prompt ID | Output | Workflow | Review | Observation | Proposed action |",
        "|---:|---|---:|---|---|---|---|---|---|---|",
    ]
    for run in record.runs:
        lines.append(
            "| "
            + " | ".join(
                _md(value)
                for value in (
                    run.run_id,
                    run.label,
                    run.seed,
                    run.status,
                    run.prompt_id or "",
                    (run.output_path or "").replace("\\", "/"),
                    (run.workflow_path or "").replace("\\", "/"),
                    run.review_label or "not reviewed",
                    run.observation,
                    run.proposed_action,
                )
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def write_sweep_batch(path: Path, record: SweepBatchRecord) -> Path:
    """Atomically replace a batch record after generation or review updates."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(render_sweep_batch(record), encoding="utf-8", newline="\n")
    temporary.replace(target)
    return target
