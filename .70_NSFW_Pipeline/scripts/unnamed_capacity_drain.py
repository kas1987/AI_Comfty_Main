"""Queue unnamed iXL capacity boards; stop after each pack so GRADES.md can be written from the PNGs."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

PIPE = Path(__file__).resolve().parents[1]
RUN = PIPE / "scripts" / "run_focus_matrix.py"
BOARDS = [
    "unnamed_capacity_t1",
    "unnamed_capacity_types",
    "unnamed_capacity_eth",
    "unnamed_capacity_process",
    "unnamed_capacity_acts_oral",
    "unnamed_capacity_acts_sex",
]


def matrix_path(name: str) -> Path:
    return PIPE / "manual_analysis" / "matrices" / name / "MATRIX.json"


def index_outputs(name: str) -> Path:
    last = matrix_path(name).parent / "LAST_RUN.json"
    rows = []
    if last.is_file():
        summaries = json.loads(last.read_text(encoding="utf-8"))
        if isinstance(summaries, dict):
            summaries = [summaries]
        for block in summaries:
            for run in block.get("queued") or block.get("runs") or []:
                rows.append(
                    {
                        "run_name": run.get("run_name"),
                        "output_path": run.get("output_path"),
                        "ckpt_id": block.get("ckpt_id") or run.get("ckpt_id"),
                        "phase": block.get("phase") or run.get("phase"),
                    }
                )
    out = matrix_path(name).parent / "GRADE_INDEX.json"
    out.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(f"grade-index {len(rows)} cells -> {out}", flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-board", default=BOARDS[0], choices=BOARDS)
    ap.add_argument("--one", action="store_true", help="Queue+drain one board then exit for grading")
    args = ap.parse_args()
    py = sys.executable
    start = BOARDS.index(args.from_board)
    for name in BOARDS[start:]:
        print(f"=== unnamed capacity: {name} ===", flush=True)
        cmd = [
            py,
            str(RUN),
            "--matrix",
            str(matrix_path(name)),
            "--ckpts",
            "unnamed_il",
            "--queue",
            "--wait-ckpt",
        ]
        rc = subprocess.call(cmd, cwd=str(PIPE))
        if rc != 0:
            print(f"FAIL {name} rc={rc}", flush=True)
            return rc
        index_outputs(name)
        print(f"GRADE now: {matrix_path(name).parent / 'GRADES.md'}", flush=True)
        if args.one:
            return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
