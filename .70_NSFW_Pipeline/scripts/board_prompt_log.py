#!/usr/bin/env python3
"""Write a reviewable prompt log next to a Queued board's OUT folder."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


MATRIX_SEEDS_OUT = Path(r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot")


def board_dir(comfy_prefix_root: str, board: str) -> Path:
    """Map Comfy filename_prefix root + board name → local OUT folder."""
    return MATRIX_SEEDS_OUT / comfy_prefix_root.replace("\\", "/") / board


def write_board_log(
    out_dir: Path,
    *,
    title: str,
    meta: dict[str, Any],
    jobs: list[dict[str, Any]],
) -> Path:
    """Write PROMPTS.md + jobs.json for human review / notes."""
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs_path = out_dir / "jobs.json"
    prompts_path = out_dir / "PROMPTS.md"
    notes_path = out_dir / "NOTES.md"

    jobs_path.write_text(json.dumps({"meta": meta, "jobs": jobs}, indent=2), encoding="utf-8")

    lines = [
        f"# {title}",
        "",
        "Review this file while grading the contact sheet. Scratch notes → `NOTES.md`.",
        "",
        "## Meta",
        "",
    ]
    for k, v in meta.items():
        lines.append(f"- **{k}:** `{v}`")
    lines += ["", "## Jobs", ""]

    for i, job in enumerate(jobs, 1):
        lines.append(f"### {i}. `{job.get('id', f'job_{i}')}`")
        lines.append("")
        for k in ("ckpt", "lora", "strength", "seed", "sampler", "steps", "cfg", "prefix"):
            if k in job and job[k] is not None:
                lines.append(f"- **{k}:** `{job[k]}`")
        lines.append("")
        lines.append("**Positive**")
        lines.append("")
        lines.append("```")
        lines.append(str(job.get("positive", "")))
        lines.append("```")
        lines.append("")
        lines.append("**Negative**")
        lines.append("")
        lines.append("```")
        lines.append(str(job.get("negative", "")))
        lines.append("```")
        lines.append("")

    prompts_path.write_text("\n".join(lines), encoding="utf-8")

    if not notes_path.exists():
        notes_path.write_text(
            f"# Notes — {title}\n\n"
            "- Keepers:\n"
            "- Failures:\n"
            "- Prompt edits to try:\n",
            encoding="utf-8",
        )
    return prompts_path
